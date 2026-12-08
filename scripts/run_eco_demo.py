"""End-to-end demonstration of Constraint-Locked ECO & Automatic Rollback.

Demonstrates two real engineering scenarios on `CircuitForge AI`:
  1. Valid Cost-Down ECO (`r1 -> r2`): Replaces ESP32-S3 + CP2102N + BME680 with
     ESP32-C3-MINI-1 (native USB) + AHT20 + BMP280, cutting BOM cost by ~49.6%
     while preserving AP63203 buck thermal headroom, zero I2C collisions, and
     hand-solderable >=0603 packages -> COMMITTED with SHA-256 verification.
  2. Unsafe Cost-Down ECO (`r2 -> r3_unsafe`): Replaces AP63203 buck with an
     overheating AMS1117-3.3 LDO (dissipation > 0.8W limit) and inserts a
     forbidden 0201 resistor -> BLOCKED and AUTOMATICALLY ROLLED BACK with
     cryptographic SHA-256 proof that `active_design_spec.json` stays intact.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.eco_engine import apply_controlled_eco


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_unsafe_candidate(r2_spec: dict) -> dict:
    unsafe = copy.deepcopy(r2_spec)
    unsafe["revision"] = "r3-unsafe-ldo-0201"
    # Replace high-efficiency Buck with an overheating linear LDO under Wi-Fi TX peak load
    for reg in unsafe.get("power_rails", []):
        if reg.get("name") == "3V3_MAIN":
            reg["regulator_type"] = "ldo"
            reg["vin_v"] = 5.0
            reg["voltage_v"] = 3.3
            reg["max_current_ma"] = 500.0
            reg["ldo_max_power_w"] = 0.75
            if reg.get("loads"):
                reg["loads"][0]["peak_ma"] = 550.0  # (5.0 - 3.3) * 0.55A = 0.935W > 0.75W + exceeds 400mA derated cap
    # Inject a forbidden 0201 part into BOM
    unsafe.setdefault("bom", []).append(
        {
            "refdes": "R_TINY",
            "part": "0201 10k 1%",
            "package": "0201",
            "qty": 1,
            "unit_cost_cny": 0.01,
            "jlc_library_tier": "basic",
        }
    )
    return unsafe


def render_markdown(report: dict) -> str:
    s1 = report["scenario_1_valid_cost_down"]
    s2 = report["scenario_2_unsafe_rollback"]
    d1 = s1["bom_diff"]
    lines = [
        "# CircuitForge AI — Constraint-Locked ECO & Automatic Rollback Report",
        "",
        "Generated automatically by [`scripts/run_eco_demo.py`](../../scripts/run_eco_demo.py) using `core/eco_engine.py`, `core/rules_engine.py`, and `core/lock_manager.py`.",
        "",
        "## Scenario 1: Valid Cost-Down Revision (`r1` → `r2`)",
        f"- **Decision**: `{s1['decision']}`",
        f"- **Baseline Cost**: `¥{d1['baseline_cost_cny']:.2f}` → **Candidate Cost**: `¥{d1['candidate_cost_cny']:.2f}` (**`{d1['cost_delta_cny']:+.2f}` CNY / `{d1['cost_delta_pct']:+.1f}%`**)",
        f"- **Deterministic Rules**: baseline=`{s1['baseline_status']}`, candidate=`{s1['candidate_status']}`",
        f"- **Post-Commit SHA-256**: `{s1.get('post_sha256')}`",
        "",
        "### BOM Diff Summary",
        f"- Added ({len(d1['added'])}): " + (", ".join(f"{x['refdes']} ({x['part']})" for x in d1["added"]) or "none"),
        f"- Removed ({len(d1['removed'])}): " + (", ".join(f"{x['refdes']} ({x['part']})" for x in d1["removed"]) or "none"),
        f"- Changed ({len(d1['changed'])}): " + (", ".join(f"{x['refdes']}: {x['from_part']} -> {x['to_part']}" for x in d1["changed"]) or "none"),
        "",
        "## Scenario 2: Unsafe Cost-Down Revision (`r2` → `r3-unsafe-ldo-0201`)",
        f"- **Decision**: `{s2['decision']}`",
        f"- **Block Reason**: `{s2.get('block_reason')}`",
        f"- **Pre-Attempt Active Spec SHA-256**: `{report['rollback_verification']['pre_sha256']}`",
        f"- **Post-Rollback Active Spec SHA-256**: `{report['rollback_verification']['post_sha256']}`",
        f"- **Cryptographic Rollback Integrity**: `{report['rollback_verification']['sha256_preserved']}` (active revision remains `{report['rollback_verification']['active_revision_after_rollback']}`)",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    r1_path = ROOT / "examples" / "02_esp32_sensor_board" / "design_spec.json"
    r2_path = ROOT / "examples" / "03_cost_down_revision" / "design_spec.json"
    out_dir = ROOT / "examples" / "03_cost_down_revision"

    r1_spec = json.loads(r1_path.read_text(encoding="utf-8"))
    r2_spec = json.loads(r2_path.read_text(encoding="utf-8"))
    r3_unsafe = build_unsafe_candidate(r2_spec)

    with tempfile.TemporaryDirectory(prefix="cf_eco_demo_") as tmp:
        tmp_path = Path(tmp)
        proj_dir = tmp_path / "project"
        state_dir = tmp_path / "state"

        # Scenario 1: Valid cost-down r1 -> r2
        s1 = apply_controlled_eco(
            project_dir=proj_dir,
            project_id="esp32-envnode-eco-demo",
            baseline_spec=r1_spec,
            candidate_spec=r2_spec,
            state_dir=state_dir,
            owner="antigravity",
        )
        active_file = proj_dir / "active_design_spec.json"
        pre_sha = sha256_file(active_file)

        # Scenario 2: Unsafe cost-down r2 -> r3_unsafe (must block + roll back)
        s2 = apply_controlled_eco(
            project_dir=proj_dir,
            project_id="esp32-envnode-eco-demo",
            baseline_spec=r2_spec,
            candidate_spec=r3_unsafe,
            state_dir=state_dir,
            owner="antigravity",
        )
        post_sha = sha256_file(active_file)
        active_after = json.loads(active_file.read_text(encoding="utf-8"))

    report = {
        "scenario_1_valid_cost_down": s1,
        "scenario_2_unsafe_rollback": s2,
        "rollback_verification": {
            "pre_sha256": pre_sha,
            "post_sha256": post_sha,
            "sha256_preserved": pre_sha == post_sha,
            "active_revision_after_rollback": active_after.get("revision"),
        },
    }

    (out_dir / "eco_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "eco_report.md").write_text(render_markdown(report), encoding="utf-8")

    print(json.dumps({
        "scenario_1_decision": s1["decision"],
        "cost_delta_cny": s1["bom_diff"]["cost_delta_cny"],
        "cost_delta_pct": s1["bom_diff"]["cost_delta_pct"],
        "scenario_2_decision": s2["decision"],
        "scenario_2_block_reason": s2.get("block_reason"),
        "sha256_preserved": pre_sha == post_sha,
    }, indent=2, ensure_ascii=False))
    assert s1["decision"] == "COMMITTED"
    assert s2["decision"] == "BLOCKED_AND_ROLLED_BACK"
    assert pre_sha == post_sha
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
