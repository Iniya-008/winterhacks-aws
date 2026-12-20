#!/usr/bin/env python3
"""Build frontend/sample-data.json from the SYNTHETIC test fixtures so the web
app runs with no backend at all (e.g. opened from disk or on a fresh Amplify
deploy before the API exists). The page shows a 'Sample data' banner in this
mode. Never present sample data as a real order in the demo video.

    python scripts/build_sample.py
"""

import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
FIX = ROOT / "tests" / "fixtures"

from stagewise import engine, resource_json  # noqa: E402
from stagewise.doctext import load_text  # noqa: E402
from stagewise.extractor import BedrockExtractor  # noqa: E402
from stagewise.fake import FakeBedrock  # noqa: E402

SAMPLE_DATES = [date(2026, 12, 18), date(2026, 12, 19), date(2026, 12, 20)]
DEFAULT_DATE = date(2026, 12, 19)


def sample_extractions():
    sched = load_text("sample-grap-schedule", (FIX / "synthetic_schedule.txt").read_text())
    ruleset = BedrockExtractor(FakeBedrock([json.loads((FIX / "schedule_model_output.json").read_text())]), "sample (no model call)").extract_schedule(sched)
    orders = []
    for doc_id, txt, out in (("sample-order-stage-3", "synthetic_order_invoke3.txt", "order_invoke3_model_output.json"),
                             ("sample-order-relax-schools", "synthetic_order_relax.txt", "order_relax_model_output.json")):
        doc = load_text(doc_id, (FIX / txt).read_text())
        orders.append(BedrockExtractor(FakeBedrock([json.loads((FIX / out).read_text())]), "sample").extract_order(doc)["order"])
    return ruleset, orders


def main():
    ruleset, orders = sample_extractions()
    families = resource_json("families.json")
    data = {
        "sample": True,
        "families": families,
        "default_date": DEFAULT_DATE.isoformat(),
        "dates": [d.isoformat() for d in SAMPLE_DATES],
        "briefings": {f["id"]: {d.isoformat(): engine.briefing(f, ruleset, orders, d) for d in SAMPLE_DATES} for f in families},
        "changes": {f["id"]: {d.isoformat(): engine.changes(f, ruleset, orders, d - timedelta(days=1), d) for d in SAMPLE_DATES}
                    for f in families},
        "rules": {"doc_id": ruleset["doc_id"], "model_id": ruleset["model_id"], "report": ruleset["report"], "rules": ruleset["rules"]},
        "state": {"accuracy": None},
    }
    out = ROOT / "frontend" / "sample-data.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
