"""Constraint-Locked Engineering Change Order (ECO) & Cost-Down Revision Engine.

Evaluates a proposed hardware revision against a locked baseline:
1. Runs deterministic rules (`core/rules_engine.py`) on both baseline and candidate.
2. Computes structured BOM cost delta, component diff, and locked-constraint preservation.
3. Executes through `ControlledWriteTransaction` (`core/lock_manager.py`) so any
   unsafe revision (e.g. LDO thermal violation, I2C collision, forbidden package) is
   deterministically BLOCKED and ROLLED BACK with SHA-256 verification.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

from core.lock_manager import ControlledWriteTransaction
from core.rules_engine import evaluate_design


def diff_bom(baseline: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    b_map = {item["refdes"]: item for item in baseline.get("bom", [])}
    c_map = {item["refdes"]: item for item in candidate.get("bom", [])}

    added, removed, changed, unchanged = [], [], [], []
    for ref, item in sorted(c_map.items()):
        if ref not in b_map:
            added.append({"refdes": ref, "part": item["part"], "unit_cost_cny": item["unit_cost_cny"]})
        elif b_map[ref]["part"] != item["part"] or b_map[ref]["unit_cost_cny"] != item["unit_cost_cny"]:
            changed.append(
                {
                    "refdes": ref,
                    "from_part": b_map[ref]["part"],
                    "to_part": item["part"],
                    "from_cost": b_map[ref]["unit_cost_cny"],
                    "to_cost": item["unit_cost_cny"],
                }
            )
        else:
            unchanged.append(ref)

    for ref, item in sorted(b_map.items()):
        if ref not in c_map:
            removed.append({"refdes": ref, "part": item["part"], "unit_cost_cny": item["unit_cost_cny"]})

    b_total = sum(int(i.get("qty", 1)) * float(i.get("unit_cost_cny", 0.0)) for i in baseline.get("bom", []))
    c_total = sum(int(i.get("qty", 1)) * float(i.get("unit_cost_cny", 0.0)) for i in candidate.get("bom", []))
    delta = c_total - b_total
    pct = (delta / b_total * 100.0) if b_total > 0 else 0.0
    return {
        "baseline_cost_cny": round(b_total, 2),
        "candidate_cost_cny": round(c_total, 2),
        "cost_delta_cny": round(delta, 2),
        "cost_delta_pct": round(pct, 1),
        "added": added,
        "removed": removed,
        "changed": changed,
        "unchanged_count": len(unchanged),
    }


def apply_controlled_eco(
    project_dir: Path,
    project_id: str,
    baseline_spec: dict[str, Any],
    candidate_spec: dict[str, Any],
    state_dir: Path,
    owner: str = "antigravity",
) -> dict[str, Any]:
    """Apply an ECO revision under atomic lock + snapshot; rollback automatically if rules fail."""
    project_dir.mkdir(parents=True, exist_ok=True)
    spec_file = project_dir / "active_design_spec.json"
    if not spec_file.exists():
        spec_file.write_text(json.dumps(baseline_spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    baseline_eval = evaluate_design(baseline_spec)
    candidate_eval = evaluate_design(candidate_spec)
    bom_diff = diff_bom(baseline_spec, candidate_spec)

    tx = ControlledWriteTransaction(state_dir)
    eco_record: dict[str, Any] = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "project_id": project_id,
        "baseline_revision": baseline_spec.get("revision", "r1"),
        "candidate_revision": candidate_spec.get("revision", "r2"),
        "baseline_status": baseline_eval["status"],
        "candidate_status": candidate_eval["status"],
        "bom_diff": bom_diff,
        "candidate_findings": candidate_eval["findings"],
    }

    def _write_candidate(p: Path) -> dict[str, Any]:
        (p / "active_design_spec.json").write_text(
            json.dumps(candidate_spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        if not candidate_eval["passed"]:
            err_ids = [f["rule_id"] for f in candidate_eval["findings"] if f["severity"] == "ERROR"]
            raise RuntimeError(f"ECO blocked by deterministic rules gate: {err_ids}")
        return {"committed_revision": candidate_spec.get("revision")}

    try:
        tx_res = tx.run_write(
            owner=owner,
            project_id=project_id,
            project_path=project_dir,
            action=f"eco_{baseline_spec.get('revision')}_to_{candidate_spec.get('revision')}",
            write_fn=_write_candidate,
        )
        eco_record["decision"] = "COMMITTED"
        eco_record["task_id"] = tx_res["task_id"]
        eco_record["post_sha256"] = tx_res["post_sha256"]
    except RuntimeError as exc:
        eco_record["decision"] = "BLOCKED_AND_ROLLED_BACK"
        eco_record["block_reason"] = str(exc)

    return eco_record
