"""Automated tests for deterministic hardware rule engine and all 3 independent examples."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from core.rules_engine import evaluate_design

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestRulesEngine(unittest.TestCase):
    def test_all_three_examples_pass(self) -> None:
        files = sorted((REPO_ROOT / "examples").glob("*/design_spec.json"))
        self.assertGreaterEqual(len(files), 3)
        for f in files:
            spec = json.loads(f.read_text(encoding="utf-8"))
            res = evaluate_design(spec)
            self.assertTrue(res["passed"], f"Example {f.name} unexpectedly failed: {res['findings']}")

    def test_detects_gpio_i2c_power_and_bom_violations(self) -> None:
        bad_spec = {
            "name": "negative_fault_injection",
            "mcu": {
                "part": "ESP32",
                "input_only_pins": ["GPIO34"],
                "strapping_pins": ["GPIO0"],
                "reserved_pins": ["GPIO6"],
            },
            "gpio_allocations": [
                {"pin": "GPIO4", "signal": "LED_A", "direction": "output"},
                {"pin": "GPIO4", "signal": "RELAY_B", "direction": "output"},
                {"pin": "GPIO34", "signal": "BUZZER", "direction": "output"},
                {"pin": "GPIO6", "signal": "SPI_CS", "direction": "output"},
            ],
            "i2c_buses": [
                {
                    "name": "I2C0",
                    "devices": [
                        {"refdes": "U1", "part": "BME280", "address_7bit": "0x76"},
                        {"refdes": "U2", "part": "BMP280", "address_7bit": "0x76"},
                    ],
                }
            ],
            "power_rails": [
                {
                    "name": "3V3_LDO",
                    "vin_v": 5.0,
                    "voltage_v": 3.3,
                    "regulator_type": "ldo",
                    "max_current_ma": 500.0,
                    "max_power_dissipation_w": 0.5,
                    "loads": [{"name": "ESP32_TX", "typical_ma": 200.0, "peak_ma": 600.0}],
                }
            ],
            "bom_constraints": {
                "max_total_cost_cny": 10.0,
                "forbidden_parts": ["BAD_REG"],
                "min_passive_package": "0402",
            },
            "bom": [
                {"refdes": "U9", "part": "BAD_REG", "qty": 1, "unit_cost_cny": 15.0, "package": "0201", "jlc_library_tier": "extended"}
            ],
        }
        res = evaluate_design(bad_spec)
        self.assertFalse(res["passed"])
        rule_ids = {f["rule_id"] for f in res["findings"]}
        for expected in ("GPIO-001", "GPIO-002", "GPIO-003", "I2C-001", "I2C-002", "PWR-001", "PWR-003", "BOM-001", "BOM-002", "BOM-003"):
            self.assertIn(expected, rule_ids)

    def test_detects_v2_power_isolation_i2c_parallel_spi_and_mechanical_rules(self) -> None:
        spec = {
            "name": "v2_multi_subsystem_faults",
            "i2c_buses": [
                {
                    "name": "I2C0",
                    "logic_voltage_v": 3.3,
                    "pullup_ohms": 4700,
                    "carrier_pullups_populated": True,
                    "module_onboard_pullups_ohms": [4700, 4700, 4700],
                    "devices": [{"refdes": "U1", "part": "IMU", "address_7bit": "0x68"}],
                }
            ],
            "spi_buses": [
                {
                    "name": "SPI2",
                    "devices": [
                        {"name": "LCD", "cs_pin": "GPIO4"},
                        {"name": "TF", "cs_pin": "GPIO4"},
                    ],
                }
            ],
            "power_architecture": {
                "isolated_3v3_rails_shorted": True,
                "has_dual_usb_power_paths": True,
                "usb_backfeed_protection_verified": False,
                "dual_supply_selector_shorted": True,
                "battery": {
                    "energy_wh": 14.8,
                    "usable_efficiency": 0.85,
                    "target_runtime_hours": 6.0,
                    "estimated_avg_power_w": 2.6,
                    "max_charge_discharge_verified": False,
                },
            },
            "mechanical": {
                "target_max_thickness_mm": 35.0,
                "z_stack_mm": [{"part": "stack", "thickness_mm": 38.1}],
                "clearance_checks": [
                    {"zone": "under_mcu", "module": "GY-6500", "available_height_mm": 3.0, "module_height_mm": 4.0}
                ],
            },
        }
        res = evaluate_design(spec)
        self.assertFalse(res["passed"])
        rule_ids = {f["rule_id"] for f in res["findings"]}
        for expected in ("I2C-005", "BUS-001", "BUS-002", "PWR-004", "PWR-005", "PWR-006", "PWR-007", "PWR-008", "MECH-001", "MECH-002"):
            self.assertIn(expected, rule_ids)


if __name__ == "__main__":
    unittest.main()
