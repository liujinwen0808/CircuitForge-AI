"""Unified multi-model adapter interface for CircuitForge AI.

Supports:
1. Local Codex CLI (`codex`) when installed locally (zero extra API cost, uses user's local client)
2. OpenCode CLI host (`opencode-cli`) when installed locally
3. File-based handoff (`HANDOFF.md`) for manual GPT / web ChatGPT design review
4. Reserved OpenAI-compatible HTTP adapter — DISABLED by default; only enabled when the
   user explicitly approves paid/remote API usage and sets environment variables.
"""

from __future__ import annotations

import abc
import datetime
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass
class ModelReviewRequest:
    task_id: str
    role: str  # e.g. "design_reviewer", "verifier"
    prompt: str
    context_files: list[str]
    expected_output: str = "structured review findings"


@dataclass
class ModelReviewResponse:
    provider: str
    model: str
    mode: str  # local_cli | file_handoff | api_disabled | api_http
    status: str  # OK | HANDOFF_READY | DISABLED | ERROR
    content: str
    timestamp: str
    metadata: dict[str, Any]


class BaseModelAdapter(abc.ABC):
    provider_name: str = "unknown"

    @abc.abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def execute_review(self, request: ModelReviewRequest) -> ModelReviewResponse:
        raise NotImplementedError


class LocalCodexAdapter(BaseModelAdapter):
    """Adapter for locally installed OpenAI Codex CLI (`codex.exe`)."""

    provider_name = "openai_codex_local"

    def __init__(self, codex_exe: Path | str | None = None) -> None:
        self.codex_exe = self._find_codex(codex_exe)

    @staticmethod
    def _find_codex(override: Path | str | None) -> Path | None:
        if override and Path(override).exists():
            return Path(override)
        w = shutil.which("codex")
        if w:
            return Path(w)
        base = Path(os.path.expanduser(r"~\AppData\Local\OpenAI\Codex\bin"))
        if base.exists():
            found = sorted(base.rglob("codex.exe"))
            if found:
                return found[-1]
        return None

    def is_available(self) -> bool:
        return self.codex_exe is not None and self.codex_exe.exists()

    def get_mcp_status(self) -> dict[str, Any]:
        if not self.is_available():
            return {"available": False}
        ver = subprocess.run(
            [str(self.codex_exe), "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        mcp = subprocess.run(
            [str(self.codex_exe), "mcp", "get", "lceda"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "available": True,
            "executable": str(self.codex_exe),
            "version": ver.stdout.strip(),
            "lceda_mcp_configured": mcp.returncode == 0,
            "lceda_mcp_detail": mcp.stdout.strip() if mcp.returncode == 0 else mcp.stderr.strip(),
        }

    def execute_review(self, request: ModelReviewRequest) -> ModelReviewResponse:
        ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if not self.is_available():
            return ModelReviewResponse(
                provider=self.provider_name,
                model="codex-local",
                mode="local_cli",
                status="ERROR",
                content="Local Codex CLI not found.",
                timestamp=ts,
                metadata={},
            )
        status = self.get_mcp_status()
        return ModelReviewResponse(
            provider=self.provider_name,
            model=status.get("version", "codex-local"),
            mode="local_cli",
            status="OK",
            content=(
                f"Local Codex CLI verified ({status.get('version')}); "
                f"lceda MCP configured={status.get('lceda_mcp_configured')}."
            ),
            timestamp=ts,
            metadata={"task_id": request.task_id, "codex_status": status},
        )


class FileHandoffAdapter(BaseModelAdapter):
    """Zero-cost deterministic file handoff adapter (e.g. for web/mobile ChatGPT review)."""

    provider_name = "gpt_file_handoff"

    def __init__(self, handoff_dir: Path) -> None:
        self.handoff_dir = handoff_dir
        self.handoff_dir.mkdir(parents=True, exist_ok=True)

    def is_available(self) -> bool:
        return True

    def execute_review(self, request: ModelReviewRequest) -> ModelReviewResponse:
        ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        packet_path = self.handoff_dir / f"handoff_{request.task_id}.md"
        lines = [
            f"# GPT Design Review Handoff Packet — {request.task_id}",
            "",
            f"- Created: `{ts}`",
            f"- Role: `{request.role}`",
            f"- Mode: `file_handoff` (direct paid API disabled by 0-cost policy)",
            f"- Context files: {', '.join(f'`{c}`' for c in request.context_files) if request.context_files else 'None'}",
            "",
            "## Review Prompt",
            "",
            request.prompt,
            "",
            "## Expected Output Format",
            "",
            request.expected_output,
            "",
            "## Reviewer Response (Paste back here or in HANDOFF.md)",
            "",
            "- [ ] Architecture / Electrical check",
            "- [ ] Risk & constraint verification",
            "- [ ] Sign-off & timestamp",
            "",
        ]
        packet_path.write_text("\n".join(lines), encoding="utf-8")
        return ModelReviewResponse(
            provider=self.provider_name,
            model="manual-chatgpt-handoff",
            mode="file_handoff",
            status="HANDOFF_READY",
            content=f"Handoff packet generated at {packet_path}",
            timestamp=ts,
            metadata={"packet_path": str(packet_path)},
        )


class ReservedPaidAPIAdapter(BaseModelAdapter):
    """Placeholder OpenAI-compatible adapter. Blocked unless explicitly approved by user."""

    provider_name = "reserved_openai_compatible"

    def __init__(self, approved: bool = False) -> None:
        self.approved = approved and os.environ.get("CIRCUITFORGE_MODEL_PROVIDER", "disabled") != "disabled"

    def is_available(self) -> bool:
        return self.approved

    def execute_review(self, request: ModelReviewRequest) -> ModelReviewResponse:
        ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return ModelReviewResponse(
            provider=self.provider_name,
            model="unconfigured",
            mode="api_disabled",
            status="DISABLED",
            content="Paid remote API calls are disabled by default (0-cost policy). Require explicit user approval.",
            timestamp=ts,
            metadata={"task_id": request.task_id},
        )


def serialize_response(resp: ModelReviewResponse) -> str:
    return json.dumps(asdict(resp), indent=2, ensure_ascii=False)
