"""Automated tests for T05: task queue, project-level mutex lock, stale recovery, and snapshot rollback."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core.lock_manager import (
    ControlledWriteTransaction,
    LockAcquisitionError,
    OperationLogger,
    ProjectMutex,
)


class TestLockAndRecovery(unittest.TestCase):
    def test_second_writer_rejected_and_release_restores_access(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            logger = OperationLogger(state / "ops.jsonl")
            mutex = ProjectMutex(state / "locks", logger)

            rec = mutex.acquire(task_id="T-001", owner="antigravity", project_id="proj-alpha", ttl_seconds=60)
            self.assertEqual(rec.owner, "antigravity")

            with self.assertRaises(LockAcquisitionError):
                mutex.acquire(task_id="T-002", owner="opencode", project_id="proj-alpha", ttl_seconds=60)

            # Wrong owner cannot release
            with self.assertRaises(LockAcquisitionError):
                mutex.release(project_id="proj-alpha", task_id="T-002", owner="opencode")

            self.assertTrue(mutex.release(project_id="proj-alpha", task_id="T-001", owner="antigravity"))
            rec2 = mutex.acquire(task_id="T-002", owner="opencode", project_id="proj-alpha", ttl_seconds=60)
            self.assertEqual(rec2.owner, "opencode")
            mutex.release(project_id="proj-alpha", task_id="T-002", owner="opencode")

    def test_expired_lock_auto_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            logger = OperationLogger(state / "ops.jsonl")
            mutex = ProjectMutex(state / "locks", logger)

            mutex.acquire(task_id="T-STALE", owner="crashed-agent", project_id="proj-stale", ttl_seconds=-5)
            rec = mutex.acquire(task_id="T-NEW", owner="antigravity", project_id="proj-stale", ttl_seconds=60)
            self.assertEqual(rec.task_id, "T-NEW")
            mutex.release(project_id="proj-stale", task_id="T-NEW", owner="antigravity")

    def test_failed_write_triggers_snapshot_rollback_and_releases_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "sample.eprj3"
            proj.mkdir()
            (proj / "project.json").write_text('{"version": 1, "parts": ["R1"]}\n', encoding="utf-8")

            tx = ControlledWriteTransaction(root / "state")

            def corrupt_then_fail(p: Path) -> None:
                (p / "project.json").write_text('{"version": 999, "corrupted": true}\n', encoding="utf-8")
                raise RuntimeError("Simulated EDA write failure")

            with self.assertRaises(RuntimeError):
                tx.run_write(
                    owner="antigravity",
                    project_id="sample-eprj3",
                    project_path=proj,
                    action="simulated_corrupt_write",
                    write_fn=corrupt_then_fail,
                )

            # Verify exact rollback
            self.assertEqual(
                (proj / "project.json").read_text(encoding="utf-8"),
                '{"version": 1, "parts": ["R1"]}\n',
            )
            # Verify lock was cleanly released
            self.assertIsNone(tx.mutex.inspect("sample-eprj3"))
            tasks = tx.queue.list_tasks()
            self.assertEqual(tasks[-1]["status"], "ROLLED_BACK")


if __name__ == "__main__":
    unittest.main()
