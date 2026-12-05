"""Deterministic hardware design rules engine for CircuitForge AI.

Priority checks (per specification):
1. GPIO pin allocation & electrical/strapping conflict check
2. I2C bus 7-bit address collision & pull-up resistor check
3. Power rail current budget, derating margin & linear regulator thermal check
4. BOM cost, forbidden parts, library tier & minimum package size constraints
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass
class Finding:
    rule_id: str
    category: str
    severity: str  # ERROR | WARNING | INFO
    message: str
    refs: list[str]
    suggestion: str = ""


def _parse_i2c_addr(raw: str | int) -> int:
    if isinstance(raw, int):
        return raw
    s = str(raw).strip().lower()
    return int(s, 16) if s.startswith("0x") else int(s, 10)


def check_gpio(spec: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    mcu = spec.get("mcu", {})
    input_only = set(str(p) for p in mcu.get("input_only_pins", []))
    strapping = set(str(p) for p in mcu.get("strapping_pins", []))
    reserved = set(str(p) for p in mcu.get("reserved_pins", []))
    allocations = spec.get("gpio_allocations", [])

    by_pin: dict[str, list[dict[str, Any]]] = {}
    for alloc in allocations:
        pin = str(alloc["pin"])
        by_pin.setdefault(pin, []).append(alloc)

        direction = str(alloc.get("direction", "io")).lower()
        sig = alloc.get("signal", "UNNAMED")
        if pin in reserved:
            findings.append(
                Finding(
                    rule_id="GPIO-003",
                    category="gpio",
                    severity="ERROR",
                    message=f"Pin {pin} ({sig}) uses MCU reserved pin (e.g. internal flash/USB).",
                    refs=[pin, sig],
                    suggestion="Reassign signal to a free general-purpose GPIO.",
                )
            )
        if pin in input_only and direction in ("out", "output", "io", "bidir", "open_drain"):
            findings.append(
                Finding(
                    rule_id="GPIO-002",
                    category="gpio",
                    severity="ERROR",
                    message=f"Pin {pin} ({sig}) is input-only on {mcu.get('part', 'MCU')}, cannot drive '{direction}'.",
                    refs=[pin, sig],
                    suggestion="Move output/bidirectional signal to an output-capable GPIO.",
                )
            )
        if pin in strapping and not alloc.get("strapping_safe_verified", False):
            findings.append(
                Finding(
                    rule_id="GPIO-004",
                    category="gpio",
                    severity="WARNING",
                    message=f"Pin {pin} ({sig}) is a boot strapping pin; external pull/load may affect boot mode.",
                    refs=[pin, sig],
                    suggestion="Verify idle boot level or move to a non-strapping GPIO.",
                )
            )

    for pin, items in sorted(by_pin.items()):
        if len(items) > 1:
            # Allow shared bus signals only if all entries declare the exact same shared_bus name
            shared_buses = {i.get("shared_bus") for i in items}
            if None in shared_buses or len(shared_buses) > 1:
                sigs = [i.get("signal", "UNNAMED") for i in items]
                findings.append(
                    Finding(
                        rule_id="GPIO-001",
                        category="gpio",
                        severity="ERROR",
                        message=f"GPIO pin conflict on {pin}: assigned to multiple signals {sigs}.",
                        refs=[pin] + sigs,
                        suggestion="Assign distinct GPIO pins or explicitly bind signals to a shared bus.",
                    )
                )
    return findings


def check_i2c(spec: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    buses = spec.get("i2c_buses", [])
    for bus in buses:
        bus_name = bus.get("name", "I2C0")
        pullups = bus.get("pullup_ohms")
        if not pullups:
            findings.append(
                Finding(
                    rule_id="I2C-002",
                    category="i2c",
                    severity="ERROR",
                    message=f"I2C bus '{bus_name}' does not specify external pull-up resistors.",
                    refs=[bus_name],
                    suggestion="Add 2.2k–10k pull-up resistors to bus VDD on SDA and SCL.",
                )
            )
        elif pullups < 1000 or pullups > 20000:
            findings.append(
                Finding(
                    rule_id="I2C-003",
                    category="i2c",
                    severity="WARNING",
                    message=f"I2C bus '{bus_name}' pull-up value {pullups} ohm is outside typical 1k–20k range.",
                    refs=[bus_name],
                    suggestion="Use 2.2k–4.7k for 400kHz or 4.7k–10k for 100kHz.",
                )
            )

        # I2C-005: Equivalent parallel pull-up check across breakout modules with onboard pull-ups
        parallel_ohms = [float(r) for r in bus.get("module_onboard_pullups_ohms", []) if float(r) > 0]
        if pullups and bus.get("carrier_pullups_populated", True):
            parallel_ohms.append(float(pullups))
        if len(parallel_ohms) > 1:
            r_eq = 1.0 / sum(1.0 / r for r in parallel_ohms)
            vdd = float(bus.get("logic_voltage_v", 3.3))
            sink_ma = (vdd / r_eq) * 1000.0
            if r_eq < 1500.0 or sink_ma > 3.0:
                findings.append(
                    Finding(
                        rule_id="I2C-005",
                        category="i2c",
                        severity="WARNING",
                        message=(
                            f"I2C bus '{bus_name}' parallel pull-up R_eq={r_eq:.0f} ohm across {len(parallel_ohms)} resistors "
                            f"(sink={sink_ma:.2f}mA @ {vdd}V); too stiff (<1.5k ohm)."
                        ),
                        refs=[bus_name],
                        suggestion="Depopulate redundant breakout pull-ups or leave carrier pull-ups DNP so R_eq stays 2.2k–4.7k.",
                    )
                )

        addr_map: dict[int, list[str]] = {}
        for dev in bus.get("devices", []):
            addr = _parse_i2c_addr(dev["address_7bit"])
            ref = f"{dev.get('refdes', '?')}:{dev.get('part', '?')}"
            if addr < 0x08 or addr > 0x77:
                findings.append(
                    Finding(
                        rule_id="I2C-004",
                        category="i2c",
                        severity="ERROR",
                        message=f"I2C device {ref} on '{bus_name}' uses reserved 7-bit address 0x{addr:02X}.",
                        refs=[bus_name, ref],
                        suggestion="Use a valid 7-bit address in 0x08..0x77.",
                    )
                )
            addr_map.setdefault(addr, []).append(ref)

        for addr, refs in sorted(addr_map.items()):
            if len(refs) > 1:
                findings.append(
                    Finding(
                        rule_id="I2C-001",
                        category="i2c",
                        severity="ERROR",
                        message=f"I2C address collision on '{bus_name}' at 0x{addr:02X}: {refs}.",
                        refs=[bus_name] + refs,
                        suggestion="Change ADDR pin strapping, move one device to a second I2C bus, or add an I2C mux.",
                    )
                )
    return findings


def check_power_budget(spec: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    rails = spec.get("power_rails", [])
    for rail in rails:
        name = rail.get("name", "RAIL")
        v_in = float(rail.get("vin_v", rail.get("voltage_v", 5.0)))
        v_out = float(rail.get("voltage_v", 3.3))
        max_ma = float(rail.get("max_current_ma", 0.0))
        derating = float(rail.get("derating_ratio", 0.8))
        reg_type = str(rail.get("regulator_type", "ldo")).lower()
        max_power_w = rail.get("max_power_dissipation_w")

        loads = rail.get("loads", [])
        typ_ma = sum(float(l.get("typical_ma", 0.0)) for l in loads)
        peak_ma = sum(float(l.get("peak_ma", l.get("typical_ma", 0.0))) for l in loads)
        safe_limit_ma = max_ma * derating

        if peak_ma > max_ma:
            findings.append(
                Finding(
                    rule_id="PWR-001",
                    category="power",
                    severity="ERROR",
                    message=(
                        f"Power rail '{name}' peak load {peak_ma:.1f}mA exceeds regulator max {max_ma:.1f}mA "
                        f"(typical={typ_ma:.1f}mA)."
                    ),
                    refs=[name],
                    suggestion="Select a higher-current regulator or split heavy loads onto a dedicated rail.",
                )
            )
        elif peak_ma > safe_limit_ma:
            findings.append(
                Finding(
                    rule_id="PWR-002",
                    category="power",
                    severity="WARNING",
                    message=(
                        f"Power rail '{name}' peak load {peak_ma:.1f}mA exceeds {int(derating*100)}% "
                        f"derated limit {safe_limit_ma:.1f}mA (max={max_ma:.1f}mA)."
                    ),
                    refs=[name],
                    suggestion="Increase current margin to at least 20% above peak load.",
                )
            )

        if reg_type == "ldo" and v_in > v_out and max_power_w is not None:
            diss_w = (v_in - v_out) * (peak_ma / 1000.0)
            if diss_w > float(max_power_w):
                findings.append(
                    Finding(
                        rule_id="PWR-003",
                        category="power",
                        severity="ERROR",
                        message=(
                            f"LDO on rail '{name}' dissipates {diss_w:.3f}W at peak load "
                            f"({v_in}V->{v_out}V @ {peak_ma:.1f}mA), exceeding thermal limit {max_power_w}W."
                        ),
                        refs=[name],
                        suggestion="Switch to a buck DC-DC converter or a lower-thetaJA package.",
                    )
                )
    return findings


_PACKAGE_ORDER = {
    "0201": 1,
    "0402": 2,
    "0603": 3,
    "0805": 4,
    "1206": 5,
    "1210": 6,
}


def check_bom(spec: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    bom = spec.get("bom", [])
    constraints = spec.get("bom_constraints", {})
    max_total_cny = constraints.get("max_total_cost_cny")
    forbidden_parts = set(constraints.get("forbidden_parts", []))
    min_smd = constraints.get("min_passive_package")
    max_extended_count = constraints.get("max_extended_library_parts")

    total_cost = 0.0
    extended_count = 0
    for item in bom:
        ref = item.get("refdes", "?")
        part = item.get("part", "?")
        qty = int(item.get("qty", 1))
        unit_cost = float(item.get("unit_cost_cny", 0.0))
        pkg = str(item.get("package", ""))
        lib_tier = str(item.get("jlc_library_tier", "basic")).lower()
        total_cost += qty * unit_cost

        if part in forbidden_parts:
            findings.append(
                Finding(
                    rule_id="BOM-002",
                    category="bom",
                    severity="ERROR",
                    message=f"Component {ref} ({part}) is in forbidden_parts list.",
                    refs=[ref, part],
                    suggestion="Replace with an approved alternative part.",
                )
            )
        if min_smd and pkg in _PACKAGE_ORDER and min_smd in _PACKAGE_ORDER:
            if _PACKAGE_ORDER[pkg] < _PACKAGE_ORDER[min_smd]:
                findings.append(
                    Finding(
                        rule_id="BOM-003",
                        category="bom",
                        severity="ERROR",
                        message=f"Component {ref} ({part}) uses package {pkg}, smaller than allowed minimum {min_smd}.",
                        refs=[ref, part],
                        suggestion=f"Change footprint to {min_smd} or larger for hand/low-cost assembly.",
                    )
                )
        if lib_tier == "extended":
            extended_count += 1

    if max_total_cny is not None and total_cost > float(max_total_cny):
        findings.append(
            Finding(
                rule_id="BOM-001",
                category="bom",
                severity="ERROR",
                message=f"Total BOM cost ¥{total_cost:.2f} exceeds budget cap ¥{float(max_total_cny):.2f}.",
                refs=["BOM_TOTAL"],
                suggestion="Perform cost-down substitution while preserving locked electrical constraints.",
            )
        )
    if max_extended_count is not None and extended_count > int(max_extended_count):
        findings.append(
            Finding(
                rule_id="BOM-004",
                category="bom",
                severity="WARNING",
                message=f"BOM uses {extended_count} JLCPCB extended-library parts (cap={max_extended_count}), increasing SMT setup fees.",
                refs=["BOM_LIBRARY_TIER"],
                suggestion="Swap passives/common ICs to JLCPCB basic library parts.",
            )
        )
    return findings


def check_power_safety_and_runtime(spec: dict[str, Any]) -> list[Finding]:
    """Check rail isolation, USB backfeed protection, dual-rail jumper rules, and battery runtime."""
    findings: list[Finding] = []
    ps = spec.get("power_architecture", {})
    if not ps:
        return findings

    if ps.get("isolated_3v3_rails_shorted", False):
        findings.append(
            Finding(
                rule_id="PWR-004",
                category="power",
                severity="ERROR",
                message="Onboard MCU 3.3V regulator output is shorted in parallel with external 3V3_PERIPH rail.",
                refs=["3V3_MCU", "3V3_PERIPH"],
                suggestion="Keep 3V3_MCU and 3V3_PERIPH strictly isolated; share GND only.",
            )
        )
    if ps.get("has_dual_usb_power_paths", False) and not ps.get("usb_backfeed_protection_verified", False):
        findings.append(
            Finding(
                rule_id="PWR-005",
                category="power",
                severity="WARNING",
                message="Dual USB power paths (MCU USB + charger/boost module) require verified backfeed isolation.",
                refs=["USB_VBUS", "5V_SYS"],
                suggestion="Add ideal diode / Schottky isolation or test board USB vs boost rail before assembly.",
            )
        )
    if ps.get("dual_supply_selector_shorted", False):
        findings.append(
            Finding(
                rule_id="PWR-007",
                category="power",
                severity="ERROR",
                message="Dual-supply selector (e.g. 3.3V / 5V amp rail) has both pads bridged simultaneously.",
                refs=["AMP_VDD_SEL"],
                suggestion="Use a 3-pin 0R/solder-bridge selector with only one rail populated at a time.",
            )
        )

    bat = ps.get("battery", {})
    if bat:
        wh = float(bat.get("energy_wh", 0.0))
        usable = float(bat.get("usable_efficiency", 0.85))
        target_h = float(bat.get("target_runtime_hours", 0.0))
        est_avg_w = float(bat.get("estimated_avg_power_w", 0.0))
        if wh > 0 and target_h > 0:
            max_avg_w = (wh * usable) / target_h
            if est_avg_w > max_avg_w:
                findings.append(
                    Finding(
                        rule_id="PWR-006",
                        category="power",
                        severity="WARNING",
                        message=(
                            f"Estimated average power {est_avg_w:.2f}W exceeds {max_avg_w:.2f}W cap for "
                            f"{target_h:.1f}h runtime ({wh}Wh * {int(usable*100)}%)."
                        ),
                        refs=["BATTERY_RUNTIME"],
                        suggestion="Reduce display/RGB duty cycle or verify average load under real firmware.",
                    )
                )
        if not bat.get("max_charge_discharge_verified", True):
            findings.append(
                Finding(
                    rule_id="PWR-008",
                    category="power",
                    severity="WARNING",
                    message="Battery max continuous charge/discharge rating is unverified; do not enable 2.4A fast charge or full-load draw yet.",
                    refs=["BATTERY_CELL"],
                    suggestion="Confirm cell datasheet C-rate and measure IP5306 charge/load thermals first.",
                )
            )
    return findings


def check_spi_and_mechanical(spec: dict[str, Any]) -> list[Finding]:
    """Check shared SPI CS pull-ups and mechanical Z-stack / module clearance envelopes."""
    findings: list[Finding] = []
    for bus in spec.get("spi_buses", []):
        bname = bus.get("name", "SPI")
        devs = bus.get("devices", [])
        cs_pins = []
        for d in devs:
            cs = d.get("cs_pin")
            cs_pins.append(cs)
            if len(devs) > 1 and not d.get("cs_pullup_ohms"):
                findings.append(
                    Finding(
                        rule_id="BUS-001",
                        category="bus",
                        severity="WARNING",
                        message=f"Shared SPI device {d.get('name')} on '{bname}' (CS={cs}) lacks external CS pull-up resistor.",
                        refs=[bname, str(cs)],
                        suggestion="Add 10k pull-up on each shared SPI CS line to avoid bus contention during boot.",
                    )
                )
        if len(cs_pins) != len(set(cs_pins)):
            findings.append(
                Finding(
                    rule_id="BUS-002",
                    category="bus",
                    severity="ERROR",
                    message=f"Shared SPI bus '{bname}' has duplicate CS pin assignments: {cs_pins}.",
                    refs=[bname],
                    suggestion="Assign an independent CS GPIO for every SPI peripheral.",
                )
            )

    mech = spec.get("mechanical", {})
    if mech:
        target_max_mm = mech.get("target_max_thickness_mm")
        stack_layers = mech.get("z_stack_mm", [])
        if target_max_mm is not None and stack_layers:
            total_z = sum(float(item.get("thickness_mm", 0.0)) for item in stack_layers)
            if total_z > float(target_max_mm):
                findings.append(
                    Finding(
                        rule_id="MECH-001",
                        category="mechanical",
                        severity="ERROR",
                        message=f"Full-overlap Z-stack thickness {total_z:.1f}mm exceeds enclosure target {float(target_max_mm):.1f}mm.",
                        refs=["Z_STACK"],
                        suggestion="Stagger thick modules out of the battery+MCU+display overlap zone or revise enclosure height.",
                    )
                )
        for zone in mech.get("clearance_checks", []):
            avail = float(zone.get("available_height_mm", 0.0))
            req = float(zone.get("module_height_mm", 0.0))
            if req > avail:
                findings.append(
                    Finding(
                        rule_id="MECH-002",
                        category="mechanical",
                        severity="ERROR",
                        message=(
                            f"Mechanical interference in zone '{zone.get('zone')}': module '{zone.get('module')}' "
                            f"height {req:.1f}mm exceeds available clearance {avail:.1f}mm."
                        ),
                        refs=[str(zone.get("zone")), str(zone.get("module"))],
                        suggestion="Relocate module outside the low-clearance overlap zone or increase standoff height.",
                    )
                )
    return findings


def evaluate_design(spec: dict[str, Any]) -> dict[str, Any]:
    """Run all deterministic checks and return a structured verification report."""
    findings = (
        check_gpio(spec)
        + check_i2c(spec)
        + check_power_budget(spec)
        + check_power_safety_and_runtime(spec)
        + check_spi_and_mechanical(spec)
        + check_bom(spec)
    )
    errors = [f for f in findings if f.severity == "ERROR"]
    warnings = [f for f in findings if f.severity == "WARNING"]

    total_bom_cny = sum(
        int(i.get("qty", 1)) * float(i.get("unit_cost_cny", 0.0))
        for i in spec.get("bom", [])
    )
    rail_summaries = []
    for r in spec.get("power_rails", []):
        peak = sum(float(l.get("peak_ma", l.get("typical_ma", 0.0))) for l in r.get("loads", []))
        rail_summaries.append(
            {
                "name": r.get("name"),
                "voltage_v": r.get("voltage_v"),
                "peak_ma": round(peak, 2),
                "max_ma": r.get("max_current_ma"),
            }
        )

    return {
        "design_name": spec.get("name", "unnamed"),
        "revision": spec.get("revision", "r0"),
        "passed": len(errors) == 0,
        "status": "PASS" if len(errors) == 0 else "FAIL",
        "summary": {
            "error_count": len(errors),
            "warning_count": len(warnings),
            "total_bom_cost_cny": round(total_bom_cny, 2),
            "power_rails": rail_summaries,
        },
        "findings": [asdict(f) for f in findings],
    }
