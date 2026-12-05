#!/usr/bin/env python3
"""Idempotent backup & MCP configuration utility for CircuitForge AI.

Backs up target configs (with timestamp, original path, size, SHA-256 hash) before
the first modification and merges the `lceda` stdio MCP server entry into:
  1. Antigravity: ~/.gemini/config/mcp_config.json
  2. OpenCode (project-level): <repo>/opencode.json
  3. Codex (only if already installed locally): ~/.codex/config.toml via `codex mcp add`

Never reads, prints, or stores API keys/tokens.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = REPO_ROOT / "evidence" / "backups"
MANIFEST_PATH = BACKUP_DIR / "backup_manifest.json"
DEFAULT_LCEDA_EXE = Path(r"E:\lceda-pro\lceda-pro.exe")
DEFAULT_CODEX_CANDIDATES = [
    Path(os.path.expanduser(r"~\AppData\Local\OpenAI\Codex\bin\4e09a9cebd63f38b\codex.exe")),
]


def find_lceda_exe() -> Path:
    env_path = os.environ.get("LCEDA_PRO_EXE")
    if env_path and Path(env_path).exists():
        return Path(env_path).resolve()
    if DEFAULT_LCEDA_EXE.exists():
        return DEFAULT_LCEDA_EXE.resolve()
    which = shutil.which("lceda-pro")
    if which:
        return Path(which).resolve()
    raise FileNotFoundError("lceda-pro executable not found")


def find_codex_exe() -> Path | None:
    which = shutil.which("codex")
    if which:
        return Path(which)
    codex_root = Path(os.path.expanduser(r"~\AppData\Local\OpenAI\Codex\bin"))
    if codex_root.exists():
        matches = sorted(codex_root.rglob("codex.exe"))
        if matches:
            return matches[-1]
    for c in DEFAULT_CODEX_CANDIDATES:
        if c.exists():
            return c
    return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest() -> list[dict]:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return []


def save_manifest(entries: list[dict]) -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def backup_file(src: Path, tag: str, ts: str) -> dict:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    existed = src.exists()
    entry = {
        "tag": tag,
        "timestamp": ts,
        "original_path": str(src),
        "existed": existed,
        "size_bytes": src.stat().st_size if existed else 0,
        "sha256": sha256_file(src) if existed else None,
        "backup_path": None,
    }
    if existed:
        dst = BACKUP_DIR / f"{tag}_{ts}_{src.name}"
        shutil.copy2(src, dst)
        entry["backup_path"] = str(dst)
    manifest = load_manifest()
    manifest.append(entry)
    save_manifest(manifest)
    return entry


def configure_antigravity(lceda_exe: Path, ts: str) -> dict:
    cfg_path = Path(os.path.expanduser(r"~\.gemini\config\mcp_config.json"))
    desired = {
        "command": lceda_exe.as_posix(),
        "args": ["--mcp", "stdio"],
    }
    data: dict = {}
    if cfg_path.exists() and cfg_path.stat().st_size > 0:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    servers = data.setdefault("mcpServers", {})
    if servers.get("lceda") == desired:
        return {"client": "antigravity", "path": str(cfg_path), "status": "UNCHANGED"}
    backup = backup_file(cfg_path, "antigravity_mcp", ts)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    servers["lceda"] = desired
    cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"client": "antigravity", "path": str(cfg_path), "status": "UPDATED", "backup": backup["backup_path"]}


def configure_opencode_project(lceda_exe: Path, ts: str) -> dict:
    cfg_path = REPO_ROOT / "opencode.json"
    # OpenCode v2.2.5 native schema uses mcp.servers.<name> with `disabled: false`
    desired = {
        "type": "local",
        "command": [str(lceda_exe), "--mcp", "stdio"],
        "disabled": False,
    }
    data: dict = {"$schema": "https://opencode.ai/config.json"}
    if cfg_path.exists() and cfg_path.stat().st_size > 0:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    mcp = data.setdefault("mcp", {})
    servers = mcp.setdefault("servers", {})
    if servers.get("lceda") == desired and "lceda" not in mcp:
        return {"client": "opencode_project", "path": str(cfg_path), "status": "UNCHANGED"}
    backup = None
    if cfg_path.exists():
        backup = backup_file(cfg_path, "opencode_project", ts)["backup_path"]
    mcp.pop("lceda", None)
    servers["lceda"] = desired
    cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"client": "opencode_project", "path": str(cfg_path), "status": "UPDATED", "backup": backup}


def configure_codex(lceda_exe: Path, ts: str) -> dict:
    codex_exe = find_codex_exe()
    cfg_path = Path(os.path.expanduser(r"~\.codex\config.toml"))
    if not codex_exe:
        return {"client": "codex", "status": "NOT_INSTALLED"}

    # Check if already registered
    check = subprocess.run(
        [str(codex_exe), "mcp", "get", "lceda"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check.returncode == 0 and "lceda-pro.exe" in check.stdout and "--mcp" in check.stdout:
        return {"client": "codex", "path": str(cfg_path), "exe": str(codex_exe), "status": "UNCHANGED"}

    backup = backup_file(cfg_path, "codex_config", ts)
    res = subprocess.run(
        [str(codex_exe), "mcp", "add", "lceda", "--", str(lceda_exe), "--mcp", "stdio"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        return {
            "client": "codex",
            "path": str(cfg_path),
            "exe": str(codex_exe),
            "status": "FAILED",
            "error": (res.stderr or res.stdout).strip(),
        }
    return {
        "client": "codex",
        "path": str(cfg_path),
        "exe": str(codex_exe),
        "status": "UPDATED",
        "backup": backup["backup_path"],
    }


def main() -> int:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    lceda_exe = find_lceda_exe()
    results = [
        configure_antigravity(lceda_exe, ts),
        configure_opencode_project(lceda_exe, ts),
        configure_codex(lceda_exe, ts),
    ]
    print(json.dumps({"lceda_exe": str(lceda_exe), "results": results}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
