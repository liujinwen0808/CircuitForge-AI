#!/usr/bin/env python3
"""Run all 3 independent runnable CircuitForge AI examples and print structured results."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from core.rules_engine import evaluate_design


def main() -> int:
    example_files = sorted((REPO_ROOT / "examples").glob("*/design_spec.json"))
    results = []
    all_ok = True
    for ef in example_files:
        spec = json.loads(ef.read_text(encoding="utf-8"))
        report = evaluate_design(spec)
        report["source_file"] = str(ef.relative_to(REPO_ROOT))
        results.append(report)
        if not report["passed"]:
            all_ok = False
    print(json.dumps({"example_count": len(results), "all_passed": all_ok, "results": results}, indent=2, ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
