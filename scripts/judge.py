#!/usr/bin/env python3
"""Watch the night play out in the terminal. No AWS account, no browser, no model call.

    python scripts/judge.py

Runs the real verification code and the real decision engine on the synthetic
test documents (clearly marked as not a real CAQM order) and prints what happens:
what the extraction returned, what code rejected or downgraded, Priya's answers
before and after the order, and what changed, with the line that caused it.
"""

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from build_sample import sample_extractions  # noqa: E402
from stagewise import engine, resource_json  # noqa: E402

FRI, SAT, SUN = date(2026, 12, 18), date(2026, 12, 19), date(2026, 12, 20)


def h(title):
    print(f"\n== {title}")


def main():
    ruleset, orders = sample_extractions()
    priya = next(f for f in resource_json("families.json") if f["id"] == "priya")

    print("StageWise judge walkthrough: synthetic test documents, NOT a real CAQM order.")

    h("1. The model read the GRAP schedule (recorded output, no model called)")
    r = ruleset["report"]
    print(f"   {r['raw_rules_from_model']} rules returned by the extraction step.")

    h("2. Code checked every quote against the document")
    for rule in ruleset["rules"]:
        v = rule["verification"]
        if v["status"] != "verified" or v["notes"]:
            print(f"   {rule['rule_id']:>7}  {v['status']:<19} {'; '.join(v['notes'])}")
    print(f"   Result: {r['verification']}. Rejected rules are never used.")

    h(f"3. {FRI.strftime('%A %d %b')}: Priya's family before the order")
    b = engine.briefing(priya, ruleset, orders, FRI)
    print(f"   {b['grap']['stage_name']}. {b['headline']}")

    h("4. 9 PM: a Stage III order arrives")
    b = engine.briefing(priya, ruleset, orders, SAT)
    s = b["grap"]["since"]
    print(f"   Order {s['doc_id']}, page {s['page']}, lines {s['line_start']}-{s['line_end']}:")
    print(f"   \"{s['quote']}\"")
    print(f"   {b['headline']}")
    for sec in b["sections"]:
        for it in sec["items"]:
            print(f"   {it['who']:<11} {it['tag']:<11} {it['headline']}")

    h("5. What changed, and why")
    c = engine.changes(priya, ruleset, orders, FRI, SAT)
    for x in c["changed"]:
        rule = x["rule_citations"][0]
        print(f"   {x['who']:<11} {x['before']['tag']} -> {x['after']['tag']}"
              f"   (order {x['caused_by'][0]['doc_id']}; schedule Stage {rule['stage']}, clause {rule['clause']}: \"{rule['quote'][:60]}...\")")
    print(f"   Unchanged: {', '.join(u['who'] for u in c['unchanged'])}")

    h("6. A later order relaxes the school rule")
    c = engine.changes(priya, ruleset, orders, SAT, SUN)
    for x in c["changed"]:
        print(f"   {x['who']:<11} {x['before']['tag']} -> {x['after']['tag']}   (order {x['caused_by'][0]['doc_id']})")

    h("7. Trust Loop for Saturday")
    for st in b["trust"]["steps"]:
        print(f"   {st['label']:<12} [{st['status']}] {st['summary']}")
    for w in b["trust"]["warnings"]:
        print(f"   ! {w}")

    print("\nThe model reads. Code decides. Evidence earns trust.")


if __name__ == "__main__":
    main()
