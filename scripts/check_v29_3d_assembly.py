#!/usr/bin/env python3
"""Pocket Synesthesia V2.9 — 1:1 Three-Layer Vertical Handheld 3D Spatial & Collision Verification.

Uses the exact measured dimensions from `Pocket Synesthesia V2.9 - 空间布局方案.html`:
  - Vertical handheld layout: PCB 70 x 104 mm (also checks 70 x 100 mm free-JLCPCB candidate!)
  - Three-layer stack:
      L1 Front Interaction Layer (+Z above PCB): ST7789 (62x37), RGB strip (67x5/8.1), 7-Key (41x25), Dual ToF top edge (DL1B 27x11.5 + TOF-Sense 35.5x13)
      L2 Control Layer (-Z below PCB, above insulation): ESP32-S3 (64x28), GY-6500 (26x15.5), MCP23017 (26.5x21.8), DRV2605L (18x15.5), LRA (15x8), MAX98357A (19x18), TF (21x18), INMP441 (10x10)
      Insulation barrier: 1.0 mm sheet separating L2 solder/pins from soft-pack battery
      L3 Energy Layer (back compartment): 124065 Battery (43x70x15) avoiding top 15mm antenna/ToF zone + Charger/Boost bay (16x35) + Mini360 (11x17) + 1410 Speaker (14x10x4.7)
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


def build_v29_modules(pcb_h_mm: float = 104.0) -> list[ModuleBox]:
    """Coordinate system (Vertical Handheld):
    - X: 0..70 mm (left -> right across handheld width)
    - Y: 0..pcb_h_mm (bottom -> top along handheld height; top = antenna & dual ToF)
    - Z:
        Main PCB:           Z = [ 0.0,  +1.6] mm (1.6 mm FR-4)
        L1 Interaction:     Z = [+2.6,  +6.6] mm (front side of PCB toward front shell; 1mm standoffs)
        L2 Control Modules: Z = [-7.0,   0.0] mm (mounted on PCB back side; max 5mm module + 2mm clearance)
        Insulation Sheet:   Z = [-8.0,  -7.0] mm (1.0 mm fiberglass/kapton barrier)
        L3 Energy Layer:    Z = [-23.0, -8.0] mm (15.0 mm 124065 battery + charger + Mini360 + speaker)
    """
    top = pcb_h_mm
    return [
        # Main PCB (70 x 104 x 1.6 mm)
        ModuleBox("MAIN_PCB", f"主PCB 70×{pcb_h_mm:g}×1.6mm", "carrier", "carrier_pcb", 35.0, top / 2.0, 0.0, 70.0, pcb_h_mm, 1.6, "#15803d"),

        # ==================== L1 交互层 (Front side, +Z) ====================
        # Top Edge Dual ToF (side-by-side: 27 + 35.5 = 62.5mm <= 70mm, gap=3.5mm!)
        ModuleBox("DL1B_TOF", "DL1B 近距离测距 (27×11.5mm)", "purchased", "front_panel", 15.5, top - 6.0, 2.2, 27.0, 11.5, 3.0, "#2563eb"),
        ModuleBox("TOF_SENSE", "Nooploop TOF-Sense (35.5×13mm)", "purchased", "front_panel", 50.5, top - 6.8, 2.2, 35.5, 13.0, 4.0, "#0284c7"),

        # Upper Front: ST7789 IPS Display (62 x 37 x 2.5 mm)
        ModuleBox("ST7789_LCD", "ST7789 2.0寸 IPS 彩屏 (62×37mm)", "pending_order", "front_panel", 35.0, top - 34.0, 2.6, 62.0, 37.0, 2.5, "#38bdf8"),

        # Below Screen: 20-LED RGB Strip (67 x 8.1 mm envelope including connector!)
        ModuleBox("RGB_STRIP", "20灯 RGB 灯条含接口 (67×8.1mm)", "purchased", "front_panel", 35.0, top - 58.0, 2.6, 67.0, 8.1, 3.3, "#eab308"),

        # Thumb Zone: 7-Key Navigation Module (41 x 25 x 4.0 mm)
        ModuleBox("KEY7_MOD", "七键导航模块 (41×25mm)", "pending_order", "front_panel", 35.0, top - 76.5, 2.6, 41.0, 25.0, 4.0, "#22c55e"),

        # ==================== L2 控制层 (PCB back side, Z in [-7.0, 0.0]) ====================
        # Left Column (X: 2..30): ESP32-S3 N16R8 vertical (28 x 64 x 5 mm), antenna at top edge!
        ModuleBox("ESP32_S3", "ESP32-S3 N16R8 开发板 (28×64×5mm, 顶部天线)", "purchased", "carrier_top", 16.0, top - 34.0, -6.5, 28.0, 64.0, 5.0, "#10b981"),

        # Top-Right Quiet Corner (away from amp/speaker/power): INMP441 Mic (10 x 10 x 2.5 mm)
        ModuleBox("INMP441", "INMP441 麦克风 (10×10mm, 远离功放/电源)", "purchased", "carrier_top", 62.0, top - 19.0, -3.0, 10.0, 10.0, 2.5, "#14b8a6"),

        # Right-Upper Edge (near right enclosure wall for card access): TF Card Module (21 x 18 x 3 mm)
        ModuleBox("MICRO_TF", "TF 读卡模块 (21×18mm, 朝右壳边)", "pending_order", "carrier_top", 58.0, top - 36.0, -3.5, 21.0, 18.0, 3.0, "#64748b"),

        # Center-Right (near chassis center, away from LRA): GY-6500 IMU (15.5 x 26 x 4 mm vertical)
        ModuleBox("GY_6500", "GY-6500 IMU (15.5×26mm, 居中避开马达)", "purchased", "carrier_top", 39.0, top - 39.0, -4.5, 15.5, 26.0, 4.0, "#ef4444"),

        # Mid-Right: MCP23017 HW-839 (26.5 x 21.8 x 2 mm)
        ModuleBox("MCP23017", "MCP23017 HW-839 (26.5×21.8mm)", "purchased", "carrier_top", 47.0, top - 66.0, -2.5, 26.5, 21.8, 2.0, "#06b6d4"),

        # Bottom-Left Grip Zone: DRV2605L (18 x 15.5 x 3 mm) + LRA (15 x 8 x 3 mm)
        ModuleBox("DRV2605L", "DRV2605L 触觉驱动 (18×15.5mm)", "purchased", "carrier_top", 12.0, 18.0, -3.5, 18.0, 15.5, 3.0, "#8b5cf6"),
        ModuleBox("LRA_MOTOR", "LRA 线性马达 (15×8mm, 握持区贴壳)", "purchased", "carrier_top", 12.0, 5.5, -3.5, 15.0, 8.0, 3.0, "#a855f7"),

        # Bottom-Right Audio Zone: MAX98357A Amp (19 x 18 x 3 mm)
        ModuleBox("MAX98357A", "MAX98357A I2S功放 (19×18mm)", "pending_order", "carrier_top", 57.0, 12.0, -3.5, 19.0, 18.0, 3.0, "#ec4899"),

        # ==================== 绝缘隔离层 (Z = [-8.0, -7.0]) ====================
        ModuleBox("INSULATION", "绝缘隔离层 (1.0mm 防电池顶刺)", "carrier", "under_mcu", 35.0, top / 2.0, -8.0, 68.0, pcb_h_mm - 16.0, 1.0, "#ca8a04"),

        # ==================== L3 能源层 (Back compartment, Z in [-23.0, -8.0]) ====================
        # Top 15mm (Y: top-15..top) KEPT 100% CLEAR of battery/metal for ESP32 antenna & dual ToF!
        # Left: 4000mAh 124065 Battery (43 x 70 x 15 mm) -> Y: [14..84] (20mm clearance from top edge!)
        ModuleBox("BAT_124065", "4000mAh 124065 电池 (43×70×15mm, 顶部避让天线)", "purchased", "carrier_bottom", 24.5, top - 53.0, -23.0, 43.0, 70.0, 15.0, "#f59e0b"),

        # Right-Upper Bay: Independent Charger/Boost Module Reserved Space (16 x 35 x 5 mm)
        ModuleBox("CHG_BOOST", "独立充电升压预留区 (16×35×5mm, 尺寸待定)", "purchased", "carrier_bottom", 59.0, top - 36.0, -14.0, 16.0, 35.0, 5.0, "#d97706", dims_verified=False),

        # Right-Mid: Mini360 Buck Module (11 x 17 x 4 mm)
        ModuleBox("MINI360", "Mini360 3.3V降压模块 (11×17×4mm)", "purchased", "carrier_bottom", 59.0, top - 66.0, -13.0, 11.0, 17.0, 4.0, "#b45309"),

        # Right-Bottom: 1410 Speaker Acoustic Chamber (14 x 10 x 4.7 mm)
        ModuleBox("SPK_1410", "1410 扬声器及声道 (14×10×4.7mm)", "pending_order", "carrier_bottom", 59.0, 15.0, -14.0, 14.0, 10.0, 4.7, "#db2777"),

        # Target Outer Shell Reference (76 x 110 x 34.6 mm actual Z envelope shown vs 32mm target)
        ModuleBox("SHELL_REF", "候选外壳参考 76×110×32mm", "enclosure", "shell", 35.0, top / 2.0, -24.5, 76.0, 110.0, 32.0, "#94a3b8"),
    ]


def main() -> int:
    out_dir = REPO_ROOT / "validation" / "pocket_synesthesia_v29" / "eda_output"
    out_dir.mkdir(parents=True, exist_ok=True)

    results = {}
    for label, h_mm in [("v29_104x70", 104.0), ("v29_100x70_free_jlcpcb", 100.0)]:
        boxes = build_v29_modules(pcb_h_mm=h_mm)
        collisions = detect_3d_collisions(boxes)
        # Check against both 32mm target shell and 35mm realistic shell
        fit_32 = check_enclosure_fit(boxes, shell_x=76.0, shell_y=110.0, shell_z=32.0, wall_mm=1.5)
        fit_35 = check_enclosure_fit(boxes, shell_x=76.0, shell_y=110.0, shell_z=35.0, wall_mm=1.5)
        phys = [b for b in boxes if b.layer_zone != "shell"]
        z_min = min(b.bounds[4] for b in phys)
        z_max = max(b.bounds[5] for b in phys)
        results[label] = {
            "pcb_mm": [70.0, h_mm],
            "module_count": len(phys),
            "collision_count": len(collisions),
            "collisions": collisions,
            "internal_z_span_mm": round(z_max - z_min, 2),
            "min_outer_thickness_with_3mm_walls_mm": round((z_max - z_min) + 3.0, 2),
            "fit_76x110x32_issues": fit_32,
            "fit_76x110x35_issues": fit_35,
        }
        if label == "v29_104x70":
            obj_p, mtl_p = export_obj_mtl(boxes, out_dir / "v29_3d_assembly.obj")
            html_p = export_interactive_html(
                boxes,
                collisions,
                out_dir / "v29_assembly_3d_viewer.html",
                title="Pocket Synesthesia V2.9 — 三层纵向掌机 3D 空间校核 (70×104mm)",
            )
            results[label]["outputs"] = {
                "obj": str(obj_p),
                "mtl": str(mtl_p),
                "html_viewer": str(html_p),
            }

    audit_path = REPO_ROOT / "validation" / "pocket_synesthesia_v29" / "v29_spatial_audit.json"
    audit_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
