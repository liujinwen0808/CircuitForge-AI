#!/usr/bin/env python3
"""CLI entrypoint for CircuitForge AI declarative Schematic + PCB synthesis."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from core.eda_builder import build_from_blueprint


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a CircuitForge AI schematic + PCB in JLCEDA Pro.")
    parser.add_argument("--blueprint", required=True, help="Path to blueprint.json")
    parser.add_argument("--output-dir", required=True, help="Directory for exported artifacts & reports")
    parser.add_argument("--design-spec", default=None, help="Optional path to design_spec.json for rules gate")
    parser.add_argument("--strict-rules", action="store_true", help="Abort EDA build if rules engine reports ERROR")
    parser.add_argument("--close-session", action="store_true", help="Close the CLI EDA window after build (default: keep visible and focused for user inspection)")
    args = parser.parse_args()

    report = build_from_blueprint(
        blueprint_path=Path(args.blueprint).resolve(),
        output_dir=Path(args.output_dir).resolve(),
        design_spec_path=Path(args.design_spec).resolve() if args.design_spec else None,
        strict_rules=args.strict_rules,
        keep_session=not args.close_session,
    )
    summary = {
        "slug": report.get("slug"),
        "project_uuid": report.get("project_uuid"),
        "rules_status": (report.get("rules_audit") or {}).get("status"),
        "schematic_placed": (report.get("schematic") or {}).get("placedCount"),
        "schematic_wires": (report.get("schematic") or {}).get("wireCountCreated"),
        "schematic_labels": (report.get("schematic") or {}).get("labelCountCreated"),
        "pcb_imported": (report.get("pcb") or {}).get("imported"),
        "pcb_outline_created": (report.get("pcb") or {}).get("outlineCreated"),
        "pcb_footprints": (report.get("pcb") or {}).get("footprintCount"),
        "pcb_moved": (report.get("pcb") or {}).get("movedCount"),
        "pcb_routing": (report.get("pcb") or {}).get("routingResult"),
        "pcb_pour": (report.get("pcb") or {}).get("pourResult"),
        "artifacts": report.get("artifacts"),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
