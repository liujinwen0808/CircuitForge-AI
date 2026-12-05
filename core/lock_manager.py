"""Unified task queue, project-level mutex lock, snapshot & rollback manager.

Honest security boundary:
- This lock protects all writers going through CircuitForge AI scripts / CLI / gateway.
- External AI clients directly connected to `lceda-pro --mcp stdio` CAN bypass this
  application-level lock. Until a unified MCP proxy/gateway is enforced across all
  clients, concurrent writes from multiple MCP clients remain PROHIBITED by policy
  (single designated writer only).
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
import time
import uuid
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Callable


class LockAcquisitionError(RuntimeError):
    """Raised when a project lock is already held by another active task."""


class BaselineMismatchError(RuntimeError):
    """Raised when the project directory changed unexpectedly since snapshot."""


@dataclass
class ProjectLockRecord:
    task_id: str
    owner: str
    project_id: str
    acquired_at: str
    expires_at: str
    pid: int
    note: str = ""

    def is_expired(self, now: datetime.datetime | None = None) -> bool:
        now = now or datetime.datetime.now(datetime.timezone.utc)
        exp = datetime.datetime.fromisoformat(self.expires_at)
        return now >= exp


class OperationLogger:
    """Append-only JSONL audit log for all lock, queue, snapshot and EDA actions."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, event: str, **fields: Any) -> dict[str, Any]:
        entry = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "event": event,
            **fields,
        }
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry


class TaskQueue:
    """File-backed deterministic FIFO task queue for single-writer serialization."""

    def __init__(self, queue_path: Path, logger: OperationLogger) -> None:
        self.queue_path = queue_path
        self.logger = logger
        self.queue_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.queue_path.exists():
            self._save([])

    def _load(self) -> list[dict[str, Any]]:
        return json.loads(self.queue_path.read_text(encoding="utf-8"))

    def _save(self, items: list[dict[str, Any]]) -> None:
        tmp = self.queue_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.queue_path)

    def enqueue(self, owner: str, project_id: str, action: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        items = self._load()
        task = {
            "task_id": f"TASK-{uuid.uuid4().hex[:10].upper()}",
            "owner": owner,
            "project_id": project_id,
            "action": action,
            "payload": payload or {},
            "status": "QUEUED",
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        items.append(task)
        self._save(items)
        self.logger.record("task_enqueued", task_id=task["task_id"], owner=owner, project_id=project_id, action=action)
        return task

    def update_status(self, task_id: str, status: str, detail: str = "") -> dict[str, Any] | None:
        items = self._load()
        updated = None
        for item in items:
            if item["task_id"] == task_id:
                item["status"] = status
                item["detail"] = detail
                item["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                updated = item
                break
        if updated:
            self._save(items)
            self.logger.record("task_status", task_id=task_id, status=status, detail=detail)
        return updated

    def list_tasks(self) -> list[dict[str, Any]]:
        return self._load()


class ProjectMutex:
    """Atomic filesystem mutex lock per EDA project_id using O_CREAT | O_EXCL."""

    def __init__(self, lock_dir: Path, logger: OperationLogger) -> None:
        self.lock_dir = lock_dir
        self.logger = logger
        self.lock_dir.mkdir(parents=True, exist_ok=True)

    def _lock_path(self, project_id: str) -> Path:
        safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in project_id)
        return self.lock_dir / f"{safe}.lock.json"

    def inspect(self, project_id: str) -> ProjectLockRecord | None:
        p = self._lock_path(project_id)
        if not p.exists():
            return None
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return ProjectLockRecord(**data)
        except Exception:
            return None

    def acquire(
        self,
        task_id: str,
        owner: str,
        project_id: str,
        ttl_seconds: int = 300,
        note: str = "",
        recover_stale: bool = True,
    ) -> ProjectLockRecord:
        p = self._lock_path(project_id)
        now = datetime.datetime.now(datetime.timezone.utc)
        rec = ProjectLockRecord(
            task_id=task_id,
            owner=owner,
            project_id=project_id,
            acquired_at=now.isoformat(),
            expires_at=(now + datetime.timedelta(seconds=ttl_seconds)).isoformat(),
            pid=os.getpid(),
            note=note,
        )
        payload = json.dumps(asdict(rec), indent=2, ensure_ascii=False).encode("utf-8")

        for attempt in range(2):
            try:
                fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                try:
                    os.write(fd, payload)
                finally:
                    os.close(fd)
                self.logger.record(
                    "lock_acquired",
                    task_id=task_id,
                    owner=owner,
                    project_id=project_id,
                    lock_path=str(p),
                )
                return rec
            except FileExistsError:
                existing = self.inspect(project_id)
                if recover_stale and existing and existing.is_expired(now) and attempt == 0:
                    self.logger.record(
                        "lock_stale_recovered",
                        project_id=project_id,
                        stale_task_id=existing.task_id,
                        stale_owner=existing.owner,
                        recovered_by=owner,
                    )
                    try:
                        p.unlink()
                    except FileNotFoundError:
                        pass
                    continue
                holder = asdict(existing) if existing else {"raw": "corrupted_or_unreadable"}
                self.logger.record(
                    "lock_rejected",
                    task_id=task_id,
                    owner=owner,
                    project_id=project_id,
                    current_holder=holder,
                )
                raise LockAcquisitionError(
                    f"Project '{project_id}' is locked by owner='{holder.get('owner')}' "
                    f"task_id='{holder.get('task_id')}' since {holder.get('acquired_at')}"
                )
        raise LockAcquisitionError(f"Failed to acquire lock for project '{project_id}'")

    def release(self, project_id: str, task_id: str, owner: str) -> bool:
        p = self._lock_path(project_id)
        existing = self.inspect(project_id)
        if not existing:
            return False
        if existing.task_id != task_id or existing.owner != owner:
            raise LockAcquisitionError(
                f"Cannot release lock held by ({existing.owner}, {existing.task_id}) "
                f"from ({owner}, {task_id})"
            )
        p.unlink(missing_ok=True)
        self.logger.record("lock_released", task_id=task_id, owner=owner, project_id=project_id)
        return True

    def force_recover(self, project_id: str, reason: str, operator: str) -> bool:
        p = self._lock_path(project_id)
        if not p.exists():
            return False
        existing = self.inspect(project_id)
        p.unlink(missing_ok=True)
        self.logger.record(
            "lock_force_recovered",
            project_id=project_id,
            operator=operator,
            reason=reason,
            previous_holder=asdict(existing) if existing else None,
        )
        return True


def compute_tree_digest(target: Path) -> str:
    """Deterministic SHA-256 digest of a file or directory tree (baseline version check)."""
    h = hashlib.sha256()
    if target.is_file():
        h.update(target.name.encode("utf-8"))
        h.update(target.read_bytes())
        return h.hexdigest()
    for p in sorted(target.rglob("*")):
        if p.is_file():
            rel = p.relative_to(target).as_posix()
            h.update(rel.encode("utf-8"))
            h.update(b"\x00")
            h.update(p.read_bytes())
            h.update(b"\x00")
    return h.hexdigest()


class SnapshotManager:
    """Pre-write snapshot, baseline verification, and atomic rollback for EDA projects."""

    def __init__(self, snapshot_root: Path, logger: OperationLogger) -> None:
        self.snapshot_root = snapshot_root
        self.logger = logger
        self.snapshot_root.mkdir(parents=True, exist_ok=True)

    def create_snapshot(self, project_path: Path, project_id: str, task_id: str) -> dict[str, Any]:
        if not project_path.exists():
            raise FileNotFoundError(f"Project path does not exist: {project_path}")
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        snap_dir = self.snapshot_root / f"{project_id}_{task_id}_{ts}"
        snap_payload = snap_dir / project_path.name
        snap_dir.mkdir(parents=True, exist_ok=True)
        if project_path.is_dir():
            shutil.copytree(project_path, snap_payload)
        else:
            shutil.copy2(project_path, snap_payload)
        digest = compute_tree_digest(project_path)
        meta = {
            "snapshot_id": snap_dir.name,
            "project_id": project_id,
            "task_id": task_id,
            "project_path": str(project_path),
            "snapshot_payload": str(snap_payload),
            "is_dir": project_path.is_dir(),
            "baseline_sha256": digest,
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        (snap_dir / "snapshot_meta.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        self.logger.record("snapshot_created", **meta)
        return meta

    def verify_baseline(self, project_path: Path, expected_sha256: str) -> str:
        actual = compute_tree_digest(project_path)
        if actual != expected_sha256:
            raise BaselineMismatchError(
                f"Baseline hash mismatch for {project_path}: expected={expected_sha256}, actual={actual}"
            )
        return actual

    def restore_snapshot(self, meta: dict[str, Any]) -> dict[str, Any]:
        project_path = Path(meta["project_path"])
        payload = Path(meta["snapshot_payload"])
        if not payload.exists():
            raise FileNotFoundError(f"Snapshot payload missing: {payload}")
        if meta["is_dir"]:
            if project_path.exists():
                shutil.rmtree(project_path)
            shutil.copytree(payload, project_path)
        else:
            project_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(payload, project_path)
        restored_digest = compute_tree_digest(project_path)
        ok = restored_digest == meta["baseline_sha256"]
        result = {
            "snapshot_id": meta["snapshot_id"],
            "project_path": str(project_path),
            "restored_sha256": restored_digest,
            "matches_baseline": ok,
        }
        self.logger.record("snapshot_restored", **result)
        if not ok:
            raise RuntimeError(f"Restored snapshot hash mismatch: {result}")
        return result


class ControlledWriteTransaction:
    """End-to-end guarded write: acquire lock -> snapshot -> verify baseline -> write -> verify -> rollback on error -> release."""

    def __init__(self, state_dir: Path) -> None:
        self.state_dir = state_dir
        self.logger = OperationLogger(state_dir / "operation_log.jsonl")
        self.queue = TaskQueue(state_dir / "task_queue.json", self.logger)
        self.mutex = ProjectMutex(state_dir / "locks", self.logger)
        self.snapshots = SnapshotManager(state_dir / "snapshots", self.logger)

    def run_write(
        self,
        owner: str,
        project_id: str,
        project_path: Path,
        action: str,
        write_fn: Callable[[Path], Any],
        verify_fn: Callable[[Path], bool] | None = None,
        ttl_seconds: int = 300,
    ) -> dict[str, Any]:
        task = self.queue.enqueue(owner=owner, project_id=project_id, action=action)
        task_id = task["task_id"]
        lock_rec = None
        snap_meta = None
        try:
            lock_rec = self.mutex.acquire(
                task_id=task_id,
                owner=owner,
                project_id=project_id,
                ttl_seconds=ttl_seconds,
                note=action,
            )
            self.queue.update_status(task_id, "RUNNING")
            snap_meta = self.snapshots.create_snapshot(project_path, project_id, task_id)
            self.snapshots.verify_baseline(project_path, snap_meta["baseline_sha256"])

            write_result = write_fn(project_path)
            if verify_fn is not None and not verify_fn(project_path):
                raise RuntimeError("Post-write verification returned False")

            post_digest = compute_tree_digest(project_path)
            self.queue.update_status(task_id, "COMMITTED", detail=f"post_sha256={post_digest}")
            self.logger.record(
                "write_committed",
                task_id=task_id,
                owner=owner,
                project_id=project_id,
                post_sha256=post_digest,
            )
            return {
                "ok": True,
                "task_id": task_id,
                "snapshot": snap_meta,
                "post_sha256": post_digest,
                "result": write_result,
            }
        except Exception as exc:
            restored = None
            if snap_meta is not None:
                restored = self.snapshots.restore_snapshot(snap_meta)
            self.queue.update_status(task_id, "ROLLED_BACK" if restored else "FAILED", detail=str(exc))
            self.logger.record(
                "write_failed",
                task_id=task_id,
                owner=owner,
                project_id=project_id,
                error=str(exc),
                rolled_back=bool(restored),
            )
            raise
        finally:
            if lock_rec is not None:
                self.mutex.release(project_id=project_id, task_id=task_id, owner=owner)
