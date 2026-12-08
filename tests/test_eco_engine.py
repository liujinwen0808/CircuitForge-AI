"""Automated tests for Case 03: Constraint-Locked ECO cost-down approval & unsafe LDO rollback."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from core.eco_engine import apply_controlled_eco

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestECOEngine(unittest.TestCase):
    def test_valid_cost_down_eco_commits_and_unsafe_ldo_eco_rolls_back(self) -> None:
        r1 = json.loads((REPO_ROOT / "examples/02_esp32_sensor_board/design_spec.json").read_text(encoding="utf-8"))
        r2 = json.loads((REPO_ROOT / "examples/03_cost_down_revision/design_spec.json").read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj_dir = root / "eco_proj"
            state_dir = root / "state"

            # 1. Valid cost-down ECO (r1 ¥39.01 -> r2 ¥19.67, -49.6%) must COMMIT
            res_ok = apply_controlled_eco(proj_dir, "eco-demo", r1, r2, state_dir)
            self.assertEqual(res_ok["decision"], "COMMITTED")
            self.assertLess(res_ok["bom_diff"]["cost_delta_cny"], -15.0)
            active = json.loads((proj_dir / "active_design_spec.json").read_text(encoding="utf-8"))
            self.assertEqual(active["revision"], "r2_cost_down")

            # 2. Unsafe naive cost-down (swapping 1.5A Buck to overheating 500mA LDO + 0201 resistor) must ROLL BACK
            r3_unsafe = copy.deepcopy(r2)
            r3_unsafe["revision"] = "r3_unsafe_ldo"
            r3_unsafe["power_rails"][0]["regulator_type"] = "ldo"
            r3_unsafe["power_rails"][0]["max_current_ma"] = 350.0
            r3_unsafe["power_rails"][0]["max_power_dissipation_w"] = 0.4
            r3_unsafe["bom"].append(
                {"refdes": "R99", "part": "RES-0201-TINY", "qty": 1, "unit_cost_cny": 0.01, "package": "0201", "jlc_library_tier": "basic"}
            )
            res_bad = apply_controlled_eco(proj_dir, "eco-demo", r2, r3_unsafe, state_dir)
            self.assertEqual(res_bad["decision"], "BLOCKED_AND_ROLLED_BACK")
            self.assertIn("PWR-001", res_bad["block_reason"])
            self.assertIn("PWR-003", res_bad["block_reason"])
            self.assertIn("BOM-003", res_bad["block_reason"])

            # Verify active file rolled back cleanly to r2_cost_down
            after_rb = json.loads((proj_dir / "active_design_spec.json").read_text(encoding="utf-8"))
            self.assertEqual(after_rb["revision"], "r2_cost_down")


if __name__ == "__main__":
    unittest.main()
