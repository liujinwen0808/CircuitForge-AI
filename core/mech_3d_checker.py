"""3D Mechanical Envelope, Multi-Module AABB Collision Detector & 3D Assembly Exporter.

Models real purchased breakout modules, carrier PCB, battery, and enclosure walls
in 3D millimeters so engineers can verify exact X/Y/Z interferences before fabrication.
Outputs:
  1. JSON collision report with exact X/Y/Z overlap in mm for every colliding pair
  2. Wavefront OBJ + MTL 3D assembly (openable in CATIA / Windows 3D Viewer / Blender)
  3. Zero-dependency standalone interactive HTML5 3D viewer (orbit, zoom, layer visibility,
     red highlight for colliding modules)
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass
class ModuleBox:
    id: str
    name: str
    status: str  # purchased | pending_order | carrier | enclosure
    layer_zone: str  # front_panel | carrier_top | under_mcu | carrier_pcb | carrier_bottom | shell
    x_mm: float  # center X (0..88)
    y_mm: float  # center Y (0..58, 0=bottom edge, 58=top edge)
    z_min_mm: float  # Z=0 is bottom face of carrier PCB; +Z is up toward screen, -Z is down toward battery
    lx_mm: float
    ly_mm: float
    lz_mm: float
    color: str
    dims_verified: bool = True
    note: str = ""

    @property
    def bounds(self) -> tuple[float, float, float, float, float, float]:
        return (
            self.x_mm - self.lx_mm / 2.0,
            self.x_mm + self.lx_mm / 2.0,
            self.y_mm - self.ly_mm / 2.0,
            self.y_mm + self.ly_mm / 2.0,
            self.z_min_mm,
            self.z_min_mm + self.lz_mm,
        )


def detect_3d_collisions(boxes: list[ModuleBox], clearance_tol_mm: float = 0.05) -> list[dict[str, Any]]:
    """Exact 3D AABB interference detection between all physical modules (excluding shell)."""
    physical = [b for b in boxes if b.layer_zone != "shell"]
    collisions: list[dict[str, Any]] = []
    for i in range(len(physical)):
        a = physical[i]
        ax0, ax1, ay0, ay1, az0, az1 = a.bounds
        for j in range(i + 1, len(physical)):
            b = physical[j]
            bx0, bx1, by0, by1, bz0, bz1 = b.bounds
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            oz = min(az1, bz1) - max(az0, bz0)
            if ox > clearance_tol_mm and oy > clearance_tol_mm and oz > clearance_tol_mm:
                collisions.append(
                    {
                        "pair": [a.id, b.id],
                        "names": [a.name, b.name],
                        "overlap_mm": {
                            "x": round(ox, 2),
                            "y": round(oy, 2),
                            "z": round(oz, 2),
                        },
                        "severity": "ERROR",
                        "message": (
                            f"3D 实体干涉: {a.name} ({a.id}) 与 {b.name} ({b.id}) "
                            f"重叠 X={ox:.1f}mm, Y={oy:.1f}mm, Z={oz:.1f}mm"
                        ),
                    }
                )
    return collisions


def check_enclosure_fit(boxes: list[ModuleBox], shell_x: float, shell_y: float, shell_z: float, wall_mm: float = 1.5) -> list[dict[str, Any]]:
    """Check whether all internal physical parts fit inside inner cavity of target enclosure."""
    physical = [b for b in boxes if b.layer_zone != "shell"]
    xs = [v for b in physical for v in (b.bounds[0], b.bounds[1])]
    ys = [v for b in physical for v in (b.bounds[2], b.bounds[3])]
    zs = [v for b in physical for v in (b.bounds[4], b.bounds[5])]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    span_z = max(zs) - min(zs)
    inner_x = shell_x - 2 * wall_mm
    inner_y = shell_y - 2 * wall_mm
    inner_z = shell_z - 2 * wall_mm
    issues = []
    for axis, span, limit in [("X", span_x, inner_x), ("Y", span_y, inner_y), ("Z", span_z, inner_z)]:
        if span > limit:
            issues.append(
                {
                    "axis": axis,
                    "occupied_mm": round(span, 2),
                    "inner_cavity_mm": round(limit, 2),
                    "overflow_mm": round(span - limit, 2),
                }
            )
    return issues


def export_obj_mtl(boxes: list[ModuleBox], obj_path: Path) -> tuple[Path, Path]:
    """Export multi-object Wavefront OBJ + MTL (millimeter units) for CATIA / 3D Viewer."""
    mtl_path = obj_path.with_suffix(".mtl")
    mtl_lines = ["# CircuitForge AI 3D Module Assembly Materials"]
    obj_lines = [
        "# CircuitForge AI 3D Module Assembly (Units: mm)",
        f"mtllib {mtl_path.name}",
    ]

    v_offset = 1
    for b in boxes:
        hex_c = b.color.lstrip("#")
        r = int(hex_c[0:2], 16) / 255.0
        g = int(hex_c[2:4], 16) / 255.0
        bl = int(hex_c[4:6], 16) / 255.0
        alpha = 0.18 if b.layer_zone == "shell" else 1.0
        mtl_lines += [
            f"newmtl mat_{b.id}",
            f"Kd {r:.3f} {g:.3f} {bl:.3f}",
            f"d {alpha:.2f}",
            "",
        ]
        x0, x1, y0, y1, z0, z1 = b.bounds
        verts = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        obj_lines.append(f"o {b.id}")
        obj_lines.append(f"usemtl mat_{b.id}")
        for vx, vy, vz in verts:
            obj_lines.append(f"v {vx:.3f} {vy:.3f} {vz:.3f}")
        # 6 quad faces
        faces = [
            (0, 3, 2, 1), (4, 5, 6, 7),
            (0, 1, 5, 4), (2, 3, 7, 6),
            (1, 2, 6, 5), (3, 0, 4, 7),
        ]
        for f in faces:
            idx = " ".join(str(v_offset + k) for k in f)
            obj_lines.append(f"f {idx}")
        v_offset += 8

    obj_path.parent.mkdir(parents=True, exist_ok=True)
    mtl_path.write_text("\n".join(mtl_lines) + "\n", encoding="utf-8")
    obj_path.write_text("\n".join(obj_lines) + "\n", encoding="utf-8")
    return obj_path, mtl_path


def export_interactive_html(
    boxes: list[ModuleBox],
    collisions: list[dict[str, Any]],
    html_path: Path,
    title: str = "Pocket Synesthesia V2.7 — 3D 实物模块干涉检查器",
) -> Path:
    """Export standalone zero-CDN interactive 3D HTML viewer (drag to rotate, scroll to zoom)."""
    colliding_ids = sorted({cid for c in collisions for cid in c["pair"]})
    phys_boxes = [b for b in boxes if b.layer_zone != "shell"] or boxes
    cx_center = (min(b.bounds[0] for b in phys_boxes) + max(b.bounds[1] for b in phys_boxes)) / 2.0
    cy_center = (min(b.bounds[2] for b in phys_boxes) + max(b.bounds[3] for b in phys_boxes)) / 2.0
    cz_center = (min(b.bounds[4] for b in phys_boxes) + max(b.bounds[5] for b in phys_boxes)) / 2.0
    data_payload = {
        "center": [round(cx_center, 2), round(cy_center, 2), round(cz_center, 2)],
        "boxes": [
            {
                **asdict(b),
                "bounds": list(b.bounds),
                "colliding": b.id in colliding_ids,
            }
            for b in boxes
        ],
        "collisions": collisions,
    }

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>{title}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; }}
  body {{ background: #0f172a; color: #e2e8f0; display: flex; height: 100vh; overflow: hidden; }}
  #viewport {{ flex: 1; position: relative; cursor: grab; }}
  #viewport:active {{ cursor: grabbing; }}
  canvas {{ width: 100%; height: 100%; display: block; }}
  #sidebar {{ width: 390px; background: #1e293b; border-left: 1px solid #334155; padding: 16px; overflow-y: auto; }}
  h1 {{ font-size: 16px; margin-bottom: 6px; color: #38bdf8; }}
  .sub {{ font-size: 12px; color: #94a3b8; margin-bottom: 12px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }}
  button {{ background: #334155; color: #f8fafc; border: 1px solid #475569; border-radius: 6px; padding: 5px 10px; font-size: 12px; cursor: pointer; }}
  button:hover {{ background: #475569; }}
  button.active {{ background: #0284c7; border-color: #38bdf8; }}
  .section-title {{ font-size: 13px; font-weight: 700; margin: 12px 0 6px; color: #cbd5e1; border-bottom: 1px solid #334155; padding-bottom: 4px; }}
  .collision-card {{ background: #450a0a; border: 1px solid #ef4444; border-radius: 6px; padding: 8px; margin-bottom: 6px; font-size: 12px; color: #fecaca; }}
  .ok-card {{ background: #052e16; border: 1px solid #22c55e; border-radius: 6px; padding: 8px; font-size: 12px; color: #bbf7d0; }}
  .item {{ display: flex; align-items: center; gap: 8px; padding: 5px 6px; border-radius: 5px; font-size: 12px; margin-bottom: 3px; background: #0f172a; }}
  .item.colliding {{ border: 1px solid #ef4444; background: #2d1215; }}
  .swatch {{ width: 12px; height: 12px; border-radius: 3px; flex-shrink: 0; }}
  .meta {{ color: #94a3b8; font-size: 11px; }}
  .hud {{ position: absolute; left: 14px; bottom: 14px; background: rgba(15,23,42,0.85); border: 1px solid #334155; border-radius: 8px; padding: 8px 12px; font-size: 12px; pointer-events: none; }}
</style>
</head>
<body>
<div id="viewport">
  <canvas id="c"></canvas>
  <div class="hud">左键拖动旋转 · 滚轮缩放 · 红色线框闪烁 = 3D 实体干涉 · 单位: mm</div>
</div>
<div id="sidebar">
  <h1>{title}</h1>
  <div class="sub">包含您已购与待购的全部实物模块真实三维尺寸包络（支持按层显隐与爆炸视图检查）</div>
  <div class="controls">
    <button onclick="setView(-0.6, 0.55)">等轴测</button>
    <button onclick="setView(0, 1.56)">顶视图(XY)</button>
    <button onclick="setView(0, 0.02)">正视图(XZ)</button>
    <button onclick="setView(1.57, 0.02)">侧视图(YZ)</button>
    <button id="btnExplode" onclick="toggleExplode()">爆炸视图: 关</button>
    <button id="btnFront" class="active" onclick="toggleLayer('front_panel', this)">前面板(屏/灯/键)</button>
    <button id="btnShell" onclick="toggleLayer('shell', this)">外壳包络</button>
  </div>
  <div class="section-title">3D 自动干涉检测结果 (<span id="colCount">0</span>)</div>
  <div id="collisions"></div>
  <div class="section-title">全部实物器件清单 (单位: mm)</div>
  <div id="list"></div>
</div>
<script>
const DATA = {json.dumps(data_payload, ensure_ascii=False)};
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');

let yaw = -0.62, pitch = 0.52, zoom = 5.4, explode = false;
const visibleLayers = {{
  front_panel: true, carrier_top: true, under_mcu: true,
  carrier_pcb: true, carrier_bottom: true, shell: false
}};

function resize() {{
  canvas.width = canvas.clientWidth * devicePixelRatio;
  canvas.height = canvas.clientHeight * devicePixelRatio;
  draw();
}}
window.addEventListener('resize', resize);

let dragging = false, lx = 0, ly = 0;
canvas.addEventListener('mousedown', e => {{ dragging = true; lx = e.clientX; ly = e.clientY; }});
window.addEventListener('mouseup', () => dragging = false);
window.addEventListener('mousemove', e => {{
  if (!dragging) return;
  yaw += (e.clientX - lx) * 0.008;
  pitch = Math.max(-1.55, Math.min(1.55, pitch + (e.clientY - ly) * 0.008));
  lx = e.clientX; ly = e.clientY;
  draw();
}});
canvas.addEventListener('wheel', e => {{
  e.preventDefault();
  zoom = Math.max(1.8, Math.min(18, zoom * (e.deltaY > 0 ? 0.9 : 1.1)));
  draw();
}}, {{ passive: false }});

function setView(y, p) {{ yaw = y; pitch = p; draw(); }}
function toggleExplode() {{
  explode = !explode;
  document.getElementById('btnExplode').textContent = '爆炸视图: ' + (explode ? '开' : '关');
  document.getElementById('btnExplode').classList.toggle('active', explode);
  draw();
}}
function toggleLayer(layer, btn) {{
  visibleLayers[layer] = !visibleLayers[layer];
  btn.classList.toggle('active', visibleLayers[layer]);
  draw();
}}

function layerZOffset(zone) {{
  if (!explode) return 0;
  return {{ front_panel: 28, carrier_top: 10, under_mcu: 4, carrier_pcb: 0, carrier_bottom: -22, shell: 0 }}[zone] || 0;
}}

function project(x, y, z) {{
  let px = x - DATA.center[0], py = y - DATA.center[1], pz = z - DATA.center[2];
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  let x1 = px * cy - py * sy;
  let y1 = px * sy + py * cy;
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  let y2 = y1 * sp + pz * cp;
  let z2 = y1 * cp - pz * sp;
  const cx = canvas.width / 2, cyScr = canvas.height / 2;
  const scale = zoom * devicePixelRatio;
  return {{ sx: cx + x1 * scale, sy: cyScr - y2 * scale, depth: z2 }};
}}

const FACES = [
  [0,1,2,3], [4,5,6,7], [0,1,5,4], [2,3,7,6], [1,2,6,5], [3,0,4,7]
];

function draw() {{
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const polys = [];
  const labels = [];

  for (const b of DATA.boxes) {{
    if (!visibleLayers[b.layer_zone]) continue;
    const dz = layerZOffset(b.layer_zone);
    const [x0, x1, y0, y1, z0r, z1r] = b.bounds;
    const z0 = z0r + dz, z1 = z1r + dz;
    const pts = [
      project(x0, y0, z0), project(x1, y0, z0), project(x1, y1, z0), project(x0, y1, z0),
      project(x0, y0, z1), project(x1, y0, z1), project(x1, y1, z1), project(x0, y1, z1),
    ];
    for (const f of FACES) {{
      const depth = (pts[f[0]].depth + pts[f[1]].depth + pts[f[2]].depth + pts[f[3]].depth) / 4;
      polys.push({{ pts: f.map(i => pts[i]), depth, box: b }});
    }}
    const topCenter = project((x0+x1)/2, (y0+y1)/2, z1 + 0.5);
    labels.push({{ x: topCenter.sx, y: topCenter.sy, depth: topCenter.depth, box: b }});
  }}

  polys.sort((a, b) => a.depth - b.depth);
  for (const p of polys) {{
    ctx.beginPath();
    ctx.moveTo(p.pts[0].sx, p.pts[0].sy);
    for (let i = 1; i < 4; i++) ctx.lineTo(p.pts[i].sx, p.pts[i].sy);
    ctx.closePath();
    const isShell = p.box.layer_zone === 'shell';
    ctx.globalAlpha = isShell ? 0.12 : (p.box.layer_zone === 'front_panel' ? 0.65 : 0.88);
    ctx.fillStyle = p.box.color;
    ctx.fill();
    ctx.globalAlpha = 1.0;
    ctx.lineWidth = p.box.colliding ? 2.2 * devicePixelRatio : 1.0 * devicePixelRatio;
    ctx.strokeStyle = p.box.colliding ? '#ff2d55' : (isShell ? '#64748b' : '#0f172a');
    ctx.stroke();
  }}

  ctx.font = `${{11 * devicePixelRatio}}px "Segoe UI", "Microsoft YaHei", sans-serif`;
  ctx.textAlign = 'center';
  for (const lb of labels) {{
    if (lb.box.layer_zone === 'shell' || lb.box.layer_zone === 'carrier_pcb') continue;
    ctx.fillStyle = lb.box.colliding ? '#fecaca' : '#f8fafc';
    ctx.fillText(lb.box.id, lb.x, lb.y);
  }}
}}

// Populate sidebar
document.getElementById('colCount').textContent = DATA.collisions.length;
const colDiv = document.getElementById('collisions');
if (DATA.collisions.length === 0) {{
  colDiv.innerHTML = '<div class="ok-card">未检测到 3D 实体碰撞（请继续复核导线弯折与公差）。</div>';
}} else {{
  colDiv.innerHTML = DATA.collisions.map(c => `<div class="collision-card">⚠ ${{c.message}}</div>`).join('');
}}
const listDiv = document.getElementById('list');
listDiv.innerHTML = DATA.boxes.map(b => `
  <div class="item ${{b.colliding ? 'colliding' : ''}}">
    <span class="swatch" style="background:${{b.color}}"></span>
    <div>
      <div><b>${{b.id}}</b> — ${{b.name}} ${{b.colliding ? '🔴干涉' : ''}}</div>
      <div class="meta">${{b.lx_mm}}×${{b.ly_mm}}×${{b.lz_mm}} mm | Z:[${{b.bounds[4].toFixed(1)}}, ${{b.bounds[5].toFixed(1)}}] | ${{b.status}} ${{b.dims_verified ? '' : '(待实测)'}}</div>
    </div>
  </div>
`).join('');

resize();
</script>
</body>
</html>
"""
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding="utf-8")
    return html_path
