#!/usr/bin/env python3
"""
DIGITWIN: Retrospective Historical Event Replay & Discrepancy CLI (Roadmap T6.1)

Compares observed hourly outage & restoration logs (JSON matching
docs/apsdma/templates/historical_event_schema.json) against CascadeSimulationEngine.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.historical_replay import evaluate_historical_replay


def main() -> int:
    parser = argparse.ArgumentParser(description="DIGITWIN Historical Outage Replay & Calibration CLI")
    parser.add_argument("--input", required=True, help="Path to historical event JSON payload")
    parser.add_argument("--output", default="", help="Optional path to write JSON discrepancy report")
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    report = evaluate_historical_replay(payload)
    out_json = json.dumps(report, indent=2)
    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(out_json, encoding="utf-8")
    print(out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
