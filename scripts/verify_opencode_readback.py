#!/usr/bin/env python3
"""Verify live OpenCode v2.2.5 MCP tool discovery and read-only query against an active LCEDA session."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OC_CLI = Path(r"C:\Users\ASUS\AppData\Roaming\ai.opencode.desktop\cli\2.2.5-x64\opencode-cli.exe")
LOG_OUT = REPO_ROOT / "evidence" / "logs" / "t02_t03_opencode_readback.log"


def main() -> int:
    session_id = sys.argv[1] if len(sys.argv) > 1 else "11f6ad0a-b1c4-4bc8-a45f-cbdab3b8404c"

    # 1. Confirm MCP connected in project directory
    mcp_list = subprocess.run(
        [str(OC_CLI), "mcp", "list"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    print("MCP LIST:", mcp_list.stdout.strip())

    # 2. Ask OpenCode (using free model, 0 cost) to invoke lceda MCP read-only
    prompt = (
        f"Use your connected lceda MCP tool (read-only only; do NOT edit or close any session). "
        f"Call lceda-pro.call with path='invoke' and input={{\"session\": \"{session_id}\", "
        f"\"code\": \"const p = await eda.dmt_Project.getCurrentProjectInfo(); "
        f"const c = await eda.sch_PrimitiveComponent.getAll(); "
        f"const w = await eda.sch_PrimitiveWire.getAll(); "
        f"return {{ projectUuid: p?.uuid, friendlyName: p?.friendlyName, componentCount: c?.length || 0, wireCount: w?.length || 0 }};\"}}. "
        f"Return concise JSON with the MCP tool name you called and the exact readback result."
    )

    records = []
    success = False
    for model in ["opencode/mimo-v2.6-flash-free", "opencode/hy4-flash-free", "zhipuai/glm-4.7-flash"]:
        print(f"=== Trying OpenCode model: {model} ===", flush=True)
        try:
            r = subprocess.run(
                [str(OC_CLI), "run", "-m", model, "--auto", prompt],
                cwd=str(REPO_ROOT),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=35,
            )
            rec = {"model": model, "rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr}
            records.append(rec)
            print("RC:", r.returncode)
            print("STDOUT:", r.stdout[:1800])
            if r.stderr.strip():
                print("STDERR:", r.stderr[:600])
            if r.returncode == 0 and ("componentCount" in r.stdout or "2885de87" in r.stdout):
                success = True
                break
        except subprocess.TimeoutExpired as exc:
            rec = {
                "model": model,
                "rc": -1,
                "error": "TIMEOUT_45S",
                "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
                "stderr": (exc.stderr or "") if isinstance(exc.stderr, str) else "",
            }
            records.append(rec)
            print("TIMEOUT on", model)

    LOG_OUT.parent.mkdir(parents=True, exist_ok=True)
    LOG_OUT.write_text(
        json.dumps(
            {
                "session_id": session_id,
                "mcp_list": mcp_list.stdout.strip(),
                "success": success,
                "attempts": records,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print("WROTE:", LOG_OUT, "success=", success)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
