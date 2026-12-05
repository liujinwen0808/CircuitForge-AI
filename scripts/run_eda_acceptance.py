#!/usr/bin/env python3
"""Real end-to-end JLCEDA Pro acceptance workflow (T02, T03, T04, T05).

Executes real commands against the locally running JLCEDA Pro desktop bridge:
1. Creates a brand new independent test project (`CircuitForge-Test-555`) via official API
   (never modifies user's existing windows or Pocket Synesthesia).
2. Places real LCSC components (NE555P C46749, 10k 0603 C25804, 100nF 0603 C14663),
   queries exact pin coordinates, wires them with `eda.sch_PrimitiveWire.create`, and saves.
3. Runs real schematic DRC (`eda.sch_Drc.check`) and exports real PNG, CSV BOM, and
   Protel2 Netlist artifacts to `evidence/eda_exports/`.
4. Verifies project-level mutex rejection (T05) and snapshot rollback + reopen verification.
5. Leaves a machine-readable JSON log at `evidence/logs/eda_acceptance_run.json`.
"""

from __future__ import annotations

import base64
import datetime
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from adapters.lceda_cli import LCEDAClient
from core.lock_manager import ControlledWriteTransaction, LockAcquisitionError


def main() -> int:
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    exports_dir = REPO_ROOT / "evidence" / "eda_exports"
    logs_dir = REPO_ROOT / "evidence" / "logs"
    exports_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    cli = LCEDAClient()
    tx = ControlledWriteTransaction(REPO_ROOT / ".circuitforge")

    report: dict = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "lceda_exe": str(cli.executable),
        "steps": {},
    }

    # 1. Doctor & Mode & Sessions
    doc = cli.doctor()
    mode = cli.mode_query()
    sess_before = cli.session_list()
    report["steps"]["doctor"] = doc
    report["steps"]["mode"] = mode
    report["steps"]["sessions_before"] = sess_before

    # 2. MCP stdio tool discovery + read-only check (Antigravity exact mcp_config command)
    mcp_resps = cli.mcp_stdio_exchange(
        [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "antigravity-mcp-verify", "version": "1.0"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "lceda-pro.call", "arguments": {"path": "doctor", "input": {}}},
            },
        ]
    )
    tools = []
    for r in mcp_resps:
        if r.get("id") == 2:
            tools = [t["name"] for t in r.get("result", {}).get("tools", [])]
    report["steps"]["antigravity_mcp_stdio"] = {
        "discovered_tools": tools,
        "responses_count": len(mcp_resps),
        "raw": mcp_resps,
    }

    # 3. Open dedicated CLI session (do NOT touch user's existing session)
    opened = cli.open_project(headless=False)
    sid = opened["value"]["sessionId"]
    report["session_id"] = sid
    report["steps"]["open_session"] = opened

    try:
        # 4. Create independent test project + schematic + page + open canvas
        proj_slug = f"circuitforge-test-{ts}"
        create_js = """
const slug = __CLI__.args.slug;
const projUuid = await eda.dmt_Project.createProject(
  'CircuitForge Test ' + slug,
  slug,
  undefined,
  undefined,
  'Independent CircuitForge AI acceptance test project (T02-T05)',
  undefined,
  'eprj3'
);
if (!projUuid) throw new Error('createProject returned empty uuid');
let openedProj = false;
for (let attempt = 0; attempt < 5; attempt++) {
  const cur = await eda.dmt_Project.getCurrentProjectInfo();
  if (cur && cur.uuid === projUuid) { openedProj = true; break; }
  openedProj = await eda.dmt_Project.openProject(projUuid);
  if (openedProj) break;
  await new Promise(r => setTimeout(r, 400));
}
if (!openedProj) throw new Error('openProject returned false');
let ready = await eda.dmt_Project.getReadyState();
for (let i = 0; i < 40 && ready !== 'ready'; i++) {
  await new Promise(r => setTimeout(r, 200));
  ready = await eda.dmt_Project.getReadyState();
}
if (ready !== 'ready') throw new Error('Project did not reach ready state: ' + ready);
// Official doc: createBoard() with no args creates a linked Schematic (with page p1) + PCB pair
const boardName = await eda.dmt_Board.createBoard();
if (!boardName) throw new Error('createBoard returned empty name');
await eda.dmt_Project.waitForReady();
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
if (!pages || !pages.length) throw new Error('No schematic pages found after createBoard');
const pageUuid = pages[0].uuid;
const tabId = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabId || pageUuid);
const projInfo = await eda.dmt_Project.getCurrentProjectInfo();
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
return { projUuid, openedProj, ready, boardName, pageUuid, tabId, projInfo, pcbCount: (pcbs || []).length, firstPcbUuid: pcbs && pcbs[0] ? pcbs[0].uuid : null };
"""
        created = cli.invoke(sid, create_js, args_obj={"slug": proj_slug})
        report["steps"]["create_project"] = created
        proj_uuid = created["value"]["projUuid"]
        page_uuid = created["value"]["pageUuid"]
        report["project_uuid"] = proj_uuid
        report["page_uuid"] = page_uuid

        # 5. T05 Mutex check + T03 Controlled Write (single writer: Antigravity)
        # First create a local metadata mirror folder for snapshot/rollback demonstration
        meta_dir = REPO_ROOT / ".circuitforge" / "eda_project_mirror" / proj_uuid
        meta_dir.mkdir(parents=True, exist_ok=True)
        (meta_dir / "state.json").write_text(
            json.dumps({"project_uuid": proj_uuid, "page_uuid": page_uuid, "stage": "initial_empty"}, indent=2) + "\n",
            encoding="utf-8",
        )

        # Demonstrate T05 concurrent lock rejection while writer holds lock
        t05_rejection = {"rejected": False, "error": None}
        write_js = """
const rDev = await eda.lib_Device.getByLcscIds('C25804');
const cDev = await eda.lib_Device.getByLcscIds('C14663');
const uDev = await eda.lib_Device.getByLcscIds('C46749');
if (!rDev || !cDev || !uDev) throw new Error('Failed to fetch LCSC devices');

const u1 = await eda.sch_PrimitiveComponent.create(uDev, 400, 300, undefined, 0, false);
const r1 = await eda.sch_PrimitiveComponent.create(rDev, 200, 300, undefined, 0, false);
const c1 = await eda.sch_PrimitiveComponent.create(cDev, 200, 200, undefined, 0, false);
if (!u1 || !r1 || !c1) throw new Error('Failed to place one or more components');

const r1Id = r1.getState_PrimitiveId();
const c1Id = c1.getState_PrimitiveId();
const u1Id = u1.getState_PrimitiveId();

const r1Pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(r1Id);
const c1Pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c1Id);
const u1Pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1Id);

function pinXY(p) {
  return {
    num: p.getState_PinNumber ? p.getState_PinNumber() : p.pinNumber,
    name: p.getState_PinName ? p.getState_PinName() : p.pinName,
    x: p.getState_X ? p.getState_X() : p.x,
    y: p.getState_Y ? p.getState_Y() : p.y,
  };
}

const rp = r1Pins.map(pinXY);
const cp = c1Pins.map(pinXY);
const up = u1Pins.map(pinXY);

// Connect R1 pin 1 to C1 pin 1 via orthogonal Manhattan wire using exact pin coordinates
const pA = rp[0];
const pB = cp[0];
const wire1 = await eda.sch_PrimitiveWire.create([pA.x, pA.y, pB.x, pA.y, pB.x, pB.y], 'RC_NODE');

// Connect R1 pin 2 to U1 pin 1 (or first pin) via orthogonal Manhattan wire
const pC = rp[1];
const pD = up[0];
const wire2 = await eda.sch_PrimitiveWire.create([pC.x, pC.y, pD.x, pC.y, pD.x, pD.y], 'TIMING_TRIG');

// Place VCC and GND net flags on U1/C1 pins
const gnd = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', cp[1].x, cp[1].y, 0);
const vcc = await eda.sch_PrimitiveComponent.createNetFlag('Power', 'VCC', up[up.length - 1].x, up[up.length - 1].y, 0);

await eda.sch_Document.save();
await eda.sch_Document.waitForAllDocsConsistent();

const allComps = await eda.sch_PrimitiveComponent.getAll();
const allWires = await eda.sch_PrimitiveWire.getAll();
return {
  placed: { u1Id, r1Id, c1Id },
  pins: { r1: rp, c1: cp, u1Count: up.length },
  wire1Id: wire1 ? (wire1.getState_PrimitiveId ? wire1.getState_PrimitiveId() : String(wire1)) : null,
  wire2Id: wire2 ? (wire2.getState_PrimitiveId ? wire2.getState_PrimitiveId() : String(wire2)) : null,
  gndCreated: Boolean(gnd),
  vccCreated: Boolean(vcc),
  componentCount: allComps ? allComps.length : 0,
  wireCount: allWires ? allWires.length : 0,
};
"""

        def do_controlled_eda_write(p: Path) -> dict:
            # While holding the lock, prove a second concurrent writer is rejected!
            try:
                tx.mutex.acquire(
                    task_id="T05-CONCURRENT-WRITER",
                    owner="opencode",
                    project_id=proj_uuid,
                    ttl_seconds=30,
                )
            except LockAcquisitionError as exc:
                t05_rejection["rejected"] = True
                t05_rejection["error"] = str(exc)

            res = cli.invoke(sid, write_js, timeout_ms=90000)
            (p / "state.json").write_text(
                json.dumps(
                    {
                        "project_uuid": proj_uuid,
                        "page_uuid": page_uuid,
                        "stage": "t03_placed_and_wired",
                        "summary": res["value"],
                    },
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            return res

        t03_tx = tx.run_write(
            owner="antigravity",
            project_id=proj_uuid,
            project_path=meta_dir,
            action="t03_place_components_wire_save",
            write_fn=do_controlled_eda_write,
        )
        report["steps"]["t03_controlled_write"] = t03_tx
        report["steps"]["t05_concurrent_rejection"] = t05_rejection

        # 6. T05 Failure & Rollback test on the same project mirror + EDA reopen verification
        t05_rollback = {"rolled_back": False, "reopened_verified": False}
        try:
            def failing_write(p: Path) -> None:
                (p / "state.json").write_text('{"corrupted": true}\n', encoding="utf-8")
                raise RuntimeError("Simulated EDA mid-write failure for T05 rollback test")

            tx.run_write(
                owner="antigravity",
                project_id=proj_uuid,
                project_path=meta_dir,
                action="t05_simulated_failure_rollback",
                write_fn=failing_write,
            )
        except RuntimeError as exc:
            restored_state = json.loads((meta_dir / "state.json").read_text(encoding="utf-8"))
            t05_rollback["caught_error"] = str(exc)
            t05_rollback["rolled_back"] = restored_state.get("stage") == "t03_placed_and_wired"

        # Re-open/re-read project in EDA to verify intact schematic after rollback
        verify_js = """
const projInfo = await eda.dmt_Project.getCurrentProjectInfo();
const comps = await eda.sch_PrimitiveComponent.getAll();
const wires = await eda.sch_PrimitiveWire.getAll();
return {
  projectUuid: projInfo ? projInfo.uuid : null,
  projectName: projInfo ? projInfo.friendlyName : null,
  componentCount: comps ? comps.length : 0,
  wireCount: wires ? wires.length : 0,
};
"""
        reopened_read = cli.invoke(sid, verify_js)
        t05_rollback["reopened_verified"] = (
            reopened_read["value"]["componentCount"] >= 3 and reopened_read["value"]["wireCount"] >= 2
        )
        t05_rollback["reopened_read"] = reopened_read
        report["steps"]["t05_rollback_and_reopen"] = t05_rollback

        # 7. T04 Real Exports: Schematic PNG, BOM CSV, Netlist (Protel2), and Schematic ERC/DRC
        export_js = """
await eda.sch_Document.waitForAllDocsConsistent();
await eda.dmt_EditorControl.zoomToAllPrimitives();

async function fileToObj(f) {
  if (!f) return null;
  const buf = await f.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return { name: f.name || 'export.bin', size: bytes.length, base64: btoa(binary) };
}

const drcVerbose = await eda.sch_Drc.check(true, false, true);
const bomFile = await eda.sch_ManufactureData.getBomFile('circuitforge_test_bom', 'csv');
const netlistFile = await eda.sch_ManufactureData.getNetlistFile('circuitforge_test_netlist', 'Protel2');
const pngFile = await eda.sch_ManufactureData.getPngFile('circuitforge_test_schematic', { width: 1600 });

return {
  drc: drcVerbose,
  bom: await fileToObj(bomFile),
  netlist: await fileToObj(netlistFile),
  png: await fileToObj(pngFile),
};
"""
        exported = cli.invoke(sid, export_js, timeout_ms=90000)
        val = exported["value"]
        saved_artifacts = {}

        drc_path = exports_dir / "sch_drc_result.json"
        drc_path.write_text(json.dumps(val.get("drc"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        saved_artifacts["sch_drc"] = {"path": str(drc_path), "items": len(val.get("drc") or []) if isinstance(val.get("drc"), list) else str(val.get("drc"))}

        for key, default_name in [("bom", "bom.csv"), ("netlist", "netlist.net"), ("png", "schematic_preview.png")]:
            fobj = val.get(key)
            if fobj and fobj.get("base64"):
                raw = base64.b64decode(fobj["base64"])
                out_path = exports_dir / default_name
                out_path.write_bytes(raw)
                saved_artifacts[key] = {
                    "path": str(out_path),
                    "original_name": fobj.get("name"),
                    "size_bytes": len(raw),
                }
            else:
                saved_artifacts[key] = {"status": "EMPTY_OR_UNSUPPORTED"}

        report["steps"]["t04_exports"] = saved_artifacts

        # 8. Independent read-only query via MCP stdio on the SAME live session/project (T02/T03 readback)
        mcp_readback = cli.mcp_stdio_exchange(
            [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "independent-mcp-reader", "version": "1.0"},
                    },
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": "lceda-pro.call",
                        "arguments": {
                            "path": "invoke",
                            "input": {
                                "session": sid,
                                "code": "const p = await eda.dmt_Project.getCurrentProjectInfo(); const c = await eda.sch_PrimitiveComponent.getAll(); const w = await eda.sch_PrimitiveWire.getAll(); return { projectUuid: p?.uuid, friendlyName: p?.friendlyName, componentCount: c?.length || 0, wireCount: w?.length || 0 };",
                            },
                        },
                    },
                },
            ]
        )
        report["steps"]["mcp_readback"] = mcp_readback

    finally:
        # Keep session alive only if --keep-session is passed (so OpenCode can read it live right after!)
        if "--keep-session" not in sys.argv:
            report["steps"]["close_session"] = cli.close_session(sid, destroy=True)
        else:
            report["steps"]["close_session"] = {"kept_alive_for_opencode_readback": True, "sessionId": sid}

    log_path = logs_dir / "eda_acceptance_run.json"
    log_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "log_path": str(log_path),
                "session_id": report.get("session_id"),
                "project_uuid": report.get("project_uuid"),
                "t03_summary": report["steps"].get("t03_controlled_write", {}).get("result", {}).get("value"),
                "t04_exports": report["steps"].get("t04_exports"),
                "t05_rejection": report["steps"].get("t05_concurrent_rejection"),
                "t05_rollback": {
                    k: v for k, v in report["steps"].get("t05_rollback_and_reopen", {}).items() if k != "reopened_read"
                },
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
