"""Automated tests for T07: unified model adapter, GPT file handoff, and paid API guard."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from adapters.model_adapter import (
    FileHandoffAdapter,
    LocalCodexAdapter,
    ModelReviewRequest,
    ReservedPaidAPIAdapter,
)


class TestModelAdapter(unittest.TestCase):
    def test_file_handoff_generates_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adapter = FileHandoffAdapter(Path(tmp))
            req = ModelReviewRequest(
                task_id="REV-001",
                role="design_reviewer",
                prompt="Review ESP32 power rail margin and I2C address map.",
                context_files=["examples/02_esp32_sensor_board/design_spec.json"],
            )
            resp = adapter.execute_review(req)
            self.assertEqual(resp.status, "HANDOFF_READY")
            packet = Path(resp.metadata["packet_path"])
            self.assertTrue(packet.exists())
            self.assertIn("REV-001", packet.read_text(encoding="utf-8"))

    def test_paid_api_disabled_by_default(self) -> None:
        adapter = ReservedPaidAPIAdapter(approved=False)
        self.assertFalse(adapter.is_available())
        resp = adapter.execute_review(
            ModelReviewRequest(task_id="REV-002", role="reviewer", prompt="test", context_files=[])
        )
        self.assertEqual(resp.status, "DISABLED")

    def test_local_codex_detection_runs_without_error(self) -> None:
        adapter = LocalCodexAdapter()
        status = adapter.get_mcp_status()
        self.assertIn("available", status)


if __name__ == "__main__":
    unittest.main()
