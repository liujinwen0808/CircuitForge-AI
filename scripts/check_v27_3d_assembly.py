#!/usr/bin/env python3
"""Build 1:1 3D physical assembly of ALL purchased & planned Pocket Synesthesia V2.7 modules,
run exact 3D AABB collision detection, export CATIA-ready OBJ/MTL, and open interactive 3D HTML viewer.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from core.mech_3d_checker import (
    ModuleBox,
    check_enclosure_fit,
    detect_3d_collisions,
    export_interactive_html,
    export_obj_mtl,
)


def build_v27_modules() -> list[ModuleBox]:
    """All purchased & planned V2.7 physical modules in real mm (Z=0 is carrier PCB bottom face)."""
    # Coordinate convention:
    # X: 0..88 mm (left -> right)
    # Y: 0..58 mm (bottom -> top)
    # Z: 0..1.6 mm = 88x58mm Carrier PCB; +Z = top side toward front panel; -Z = bottom side toward battery
    return [
        # Carrier PCB (88 x 58 x 1.6 mm)
        ModuleBox("CARRIER_PCB", "88×58mm 双层载板 (FR-4)", "carrier", "carrier_pcb", 44.0, 29.0, 0.0, 88.0, 58.0, 1.6, "#1d4ed8"),

        # Bottom Side: Purchased 124065 4000mAh Li-ion Battery (70 x 43 x 15 mm) with 1mm insulation pad
        ModuleBox("BAT_124065", "力量达 124065 4000mAh 电池 (已购)", "purchased", "carrier_bottom", 44.0, 29.0, -16.0, 70.0, 43.0, 15.0, "#f59e0b"),

        # Carrier Top — Purchased ESP32-S3 DevBoard (65 x 30 x 5 mm) mounted at 3mm target low-profile gap (Z=4.6..9.6)
        ModuleBox("ESP32_S3", "ESP32-S3 YD-ESP32-23 开发板 (已购)", "purchased", "carrier_top", 54.0, 27.7, 4.6, 65.0, 30.0, 5.0, "#10b981", note="与载板间目标间隙3mm"),

        # Under/Around ESP32 — Purchased GY-6500 IMU (28 x 17 x 4 mm) -> seated on carrier top (Z=1.6..5.6) -> COLLIDES with ESP32_S3 (Z=4.6) by 1.0mm!
        ModuleBox("GY_6500", "GY-6500 IMU 模块 (已购)", "purchased", "under_mcu", 42.0, 27.5, 1.6, 28.0, 17.0, 4.0, "#ef4444", note="4mm厚 > 3mm间隙，会顶到ESP32背面"),

        # Purchased IP5306 Power Module (est. 25 x 17 x 4 mm, dims pending verify) on left power zone
        ModuleBox("IP5306", "IP5306 充放电模块 (已购，尺寸待实测)", "purchased", "carrier_top", 13.5, 45.0, 1.6, 25.0, 17.0, 4.0, "#f97316", dims_verified=False),

        # Purchased DRV2605L (20 x 17 x 3 mm) + LRA (15 x 8 x 3 mm) in lower-left grip zone
        ModuleBox("DRV2605L", "DRV2605L 触觉驱动模块 (已购)", "purchased", "carrier_top", 31.0, 9.5, 1.6, 20.0, 17.0, 3.0, "#8b5cf6"),
        ModuleBox("LRA_MOTOR", "LRA 线性马达 (已购)", "purchased", "carrier_top", 12.0, 22.0, 1.6, 15.0, 8.0, 3.0, "#a855f7"),

        # Purchased MCP23017 HW-839 (26 x 21 x 2 mm) in bottom-center zone
        ModuleBox("MCP23017", "MCP23017 HW-839 IO扩展 (已购)", "purchased", "carrier_top", 50.0, 11.0, 1.6, 26.0, 21.0, 2.0, "#06b6d4"),

        # Purchased INMP441 Mic (est. 14 x 14 x 2.5 mm) at top-right quiet corner
        ModuleBox("INMP441", "INMP441 麦克风 (已购，尺寸待实测)", "purchased", "carrier_top", 78.0, 50.0, 1.6, 14.0, 14.0, 2.5, "#14b8a6", dims_verified=False),

        # Purchased DL1B ToF (est. 25 x 11 x 3 mm) at top-left optical window
        ModuleBox("DL1B_TOF", "DL1B 激光测距 (已购，尺寸待实测)", "purchased", "carrier_top", 15.0, 52.5, 1.6, 25.0, 11.0, 3.0, "#3b82f6", dims_verified=False),

        # Pending Order Modules on Carrier Top:
        ModuleBox("MICRO_TF", "微型 TF 卡模块 (待下单)", "pending_order", "carrier_top", 10.5, 9.5, 1.6, 18.5, 17.5, 3.0, "#64748b"),
        ModuleBox("MAX98357A", "MAX98357A I2S 功放 (待下单)", "pending_order", "carrier_top", 76.0, 10.0, 1.6, 19.2, 18.0, 3.0, "#ec4899"),
        ModuleBox("SPK_1410", "1410 8Ω 1W 扬声器 (待下单)", "pending_order", "carrier_top", 76.0, 32.0, 1.6, 14.5, 10.5, 4.7, "#db2777"),

        # Front Panel Layer (above ESP32 Z=9.6mm + 1mm clearance => Z=10.6mm):
        # ST7789 2.0" Display (est. 58 x 35 x 2.5 mm) top face
        ModuleBox("ST7789_LCD", "2.0寸 ST7789 IPS 彩屏 (待下单，尺寸待测)", "pending_order", "front_panel", 44.0, 41.0, 10.6, 58.0, 35.0, 2.5, "#38bdf8", dims_verified=False),
        # Purchased 20-LED RGB Strip (50 x 5 x 3.3 mm) horizontally below screen
        ModuleBox("RGB_STRIP", "20灯 WS2812 RGB 灯条 (已购)", "purchased", "front_panel", 44.0, 20.5, 10.6, 50.0, 5.0, 3.3, "#eab308"),
        # 7-Key Module (41 x 25 x 4 mm) on lower front face -> check overlap with RGB_STRIP!
        ModuleBox("KEY7_MOD", "七键交互模块 (待下单，厚待测)", "pending_order", "front_panel", 44.0, 12.5, 10.6, 41.0, 25.0, 4.0, "#22c55e", dims_verified=False),

        # Target Outer Enclosure Reference (96 x 66 x 34 mm)
        ModuleBox("SHELL_REF", "目标外壳包络 96×66×34mm", "enclosure", "shell", 44.0, 29.0, -18.5, 96.0, 66.0, 34.0, "#94a3b8"),
    ]


def main() -> int:
    out_dir = REPO_ROOT / "validation" / "pocket_synesthesia_v27" / "eda_output"
    out_dir.mkdir(parents=True, exist_ok=True)

    boxes = build_v27_modules()
    collisions = detect_3d_collisions(boxes)
    enclosure_issues = check_enclosure_fit(boxes, shell_x=96.0, shell_y=66.0, shell_z=34.0, wall_mm=1.5)

    obj_path, mtl_path = export_obj_mtl(boxes, out_dir / "modules_3d_assembly.obj")
    html_path = export_interactive_html(boxes, collisions, out_dir / "assembly_3d_viewer.html")

    report = {
        "module_count": len(boxes) - 2,
        "collision_count": len(collisions),
        "collisions": collisions,
        "enclosure_fit_issues": enclosure_issues,
        "outputs": {
            "obj": str(obj_path),
            "mtl": str(mtl_path),
            "html_viewer": str(html_path),
        },
    }
    report_path = out_dir / "assembly_3d_collisions.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
