"""Official JLCEDA Pro (LCEDA Pro >= v4.1.70) CLI and MCP stdio adapter.

Follows `E:/lceda-pro/docs/cli-for-ai.md`:
- Always check the top-level `ok` field in JSON responses.
- Never guess undocumented APIs; discover via `--help` and `doc api`.
- Uses forward slashes for paths passed into EDA JS/CLI where applicable.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


class LCEDACLIError(RuntimeError):
    """Raised when an LCEDA Pro CLI or MCP call fails or returns ok=false."""


def resolve_lceda_executable() -> Path:
    env_exe = os.environ.get("LCEDA_PRO_EXE")
    if env_exe and Path(env_exe).exists():
        return Path(env_exe).resolve()
    found = shutil.which("lceda-pro")
    if found:
        return Path(found).resolve()
    fallback = Path(r"E:\lceda-pro\lceda-pro.exe")
    if fallback.exists():
        return fallback.resolve()
    raise FileNotFoundError("Could not locate lceda-pro executable.")


class LCEDAClient:
    """Thin wrapper around official `lceda-pro` CLI and `--mcp stdio` protocol."""

    def __init__(self, executable: Path | str | None = None) -> None:
        self.executable = Path(executable) if executable else resolve_lceda_executable()

    def run_raw(self, args: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(self.executable)] + args,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )

    def run_json(self, args: list[str], timeout: int = 60, check_ok: bool = True) -> dict[str, Any]:
        res = self.run_raw(args, timeout=timeout)
        raw_out = (res.stdout or "").strip()
        if not raw_out:
            raise LCEDACLIError(
                f"Empty stdout from lceda-pro {' '.join(args)} (rc={res.returncode}, stderr={res.stderr.strip()})"
            )
        # Extract last valid JSON line/document if leading blank lines exist
        try:
            payload = json.loads(raw_out)
        except json.JSONDecodeError:
            lines = [ln.strip() for ln in raw_out.splitlines() if ln.strip().startswith("{")]
            if not lines:
                raise LCEDACLIError(f"Non-JSON response: {raw_out[:400]}")
            payload = json.loads(lines[-1])
        if check_ok and not payload.get("ok", False):
            raise LCEDACLIError(f"lceda-pro {' '.join(args)} failed: {payload.get('error', payload)}")
        return payload

    def doctor(self) -> dict[str, Any]:
        return self.run_json(["doctor"])

    def mode_query(self) -> dict[str, Any]:
        return self.run_json(["mode", "query"])

    def session_list(self) -> dict[str, Any]:
        return self.run_json(["session", "list"])

    def open_project(self, path: str | Path | None = None, headless: bool = False, timeout: int = 90) -> dict[str, Any]:
        args = ["open"]
        if path is not None:
            args += ["--path", Path(path).resolve().as_posix()]
        if headless:
            args += ["--headless", "true"]
        return self.run_json(args, timeout=timeout)

    def close_session(self, session_id: str, destroy: bool = False) -> dict[str, Any]:
        args = ["session", "close", "--session", str(session_id)]
        if destroy:
            args.append("--destroy")
        return self.run_json(args)

    def invoke(
        self,
        session_id: str,
        code: str,
        args_obj: dict[str, Any] | None = None,
        timeout_ms: int = 60000,
        use_code_file: bool = True,
    ) -> dict[str, Any]:
        cmd = ["invoke", "--session", str(session_id), "--timeout", str(timeout_ms)]
        if args_obj is not None:
            cmd += ["--args", json.dumps(args_obj, ensure_ascii=False)]

        tmp_file = None
        try:
            if use_code_file or len(code) > 4000:
                fd, tmp_path = tempfile.mkstemp(prefix="cf_invoke_", suffix=".js")
                os.close(fd)
                tmp_file = Path(tmp_path)
                tmp_file.write_text(code, encoding="utf-8")
                cmd += ["--code-file", tmp_file.as_posix()]
            else:
                cmd += ["--code", code]
            return self.run_json(cmd, timeout=max(30, int(timeout_ms / 1000) + 15))
        finally:
            if tmp_file and tmp_file.exists():
                tmp_file.unlink(missing_ok=True)

    def doc_api(self, *args: str) -> dict[str, Any]:
        return self.run_json(["doc", "api", *args])

    def format_validate(self, file_path: str | Path) -> dict[str, Any]:
        return self.run_json(["format", "validate", Path(file_path).resolve().as_posix()], check_ok=False)

    def mcp_stdio_exchange(self, requests: list[dict[str, Any]], timeout: int = 20) -> list[dict[str, Any]]:
        """Send JSON-RPC messages to `lceda-pro --mcp stdio` and parse responses."""
        proc = subprocess.Popen(
            [str(self.executable), "--mcp", "stdio"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n"
        out, err = proc.communicate(input=payload, timeout=timeout)
        responses: list[dict[str, Any]] = []
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                responses.append(json.loads(line))
            except json.JSONDecodeError:
                pass
        if not responses and err.strip():
            raise LCEDACLIError(f"MCP stdio error: {err.strip()}")
        return responses
