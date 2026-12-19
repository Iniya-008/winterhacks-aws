"""Score extractions against hand-labelled gold files. Pure code.

Schedule: rules are matched on (stage, clause). A rule counts as "exactly
right" only if it is usable (quote verified) AND category, obligation and the
topic details (classes + mode, vehicle restrictions, work sectors + cap) all
match the gold label.

Orders: actions are matched on (type, stage); issued_on must match too.

Overclaims are counted separately: the model said "mandatory" where the gold
label is "state_decides". These are the errors that would hurt a family.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

USABLE = {"verified", "verified_relocated"}


def _key(r):
    return (int(r["stage"]), str(r["clause"]).strip().lower())


def _details_match(pred: dict, gold: dict) -> tuple[bool, list[str]]:
    wrong = []
    for f in ("category", "obligation"):
        if pred.get(f) != gold.get(f):
            wrong.append(f"{f}: {pred.get(f)} != {gold.get(f)}")
    cat = gold.get("category")
    if cat == "school":
        p, g = pred.get("school") or {}, gold.get("school") or {}
        if set(p.get("classes", [])) != set(g.get("classes", [])):
            wrong.append(f"classes: {sorted(p.get('classes', []))} != {sorted(g.get('classes', []))}")
        if p.get("mode") != g.get("mode"):
            wrong.append(f"mode: {p.get('mode')} != {g.get('mode')}")
    elif cat == "vehicle":
        norm = lambda v: {(x["fuel"], x["bs_at_or_below"]) for x in (v or {}).get("restricted", [])}
        if norm(pred.get("vehicle")) != norm(gold.get("vehicle")):
            wrong.append("vehicle restrictions differ")
    elif cat == "work":
        p, g = pred.get("work") or {}, gold.get("work") or {}
        if set(p.get("sectors", [])) != set(g.get("sectors", [])) or p.get("onsite_cap_pct") != g.get("onsite_cap_pct"):
            wrong.append("work sectors/cap differ")
    return not wrong, wrong


def score_schedule(pred: dict, gold: dict) -> dict:
    usable = {_key(r): r for r in pred["rules"] if r["verification"]["status"] in USABLE}
    gold_rules = {_key(r): r for r in gold["rules"]}
    exact, mismatches, overclaims = 0, [], 0
    for k, g in gold_rules.items():
        p = usable.get(k)
        if not p:
            continue
        ok, wrong = _details_match(p, g)
        exact += ok
        if not ok:
            mismatches.append({"rule": f"S{k[0]}-C{k[1]}", "wrong": wrong})
        if p.get("obligation") == "mandatory" and g.get("obligation") == "state_decides":
            overclaims += 1
    tp = len(set(usable) & set(gold_rules))
    fp = sorted(f"S{k[0]}-C{k[1]}" for k in set(usable) - set(gold_rules))
    fn = sorted(f"S{k[0]}-C{k[1]}" for k in set(gold_rules) - set(usable))
    all_pred = pred["rules"]
    return {
        "doc_id": pred["doc_id"],
        "gold_rules": len(gold_rules),
        "found": tp,
        "exactly_right": exact,
        "precision": round(tp / len(usable), 3) if usable else None,
        "recall": round(tp / len(gold_rules), 3) if gold_rules else None,
        "citation_valid_rate": round(sum(r["verification"]["status"] in USABLE for r in all_pred) / len(all_pred), 3) if all_pred else None,
        "overclaims": overclaims,
        "extra_rules": fp,
        "missed_rules": fn,
        "field_mismatches": mismatches,
    }


def score_order(pred: dict, gold: dict) -> dict:
    o = pred["order"]
    p_actions = {(a["type"], a["stage"]) for a in o["actions"] if a.get("verification", {}).get("status") in USABLE}
    g_actions = {(a["type"], a["stage"]) for a in gold["actions"]}
    date_ok = o.get("issued_on") == gold.get("issued_on")
    return {
        "doc_id": pred["doc_id"],
        "actions_gold": len(g_actions),
        "actions_right": len(p_actions & g_actions),
        "extra_actions": sorted(map(list, p_actions - g_actions)),
        "missed_actions": sorted(map(list, g_actions - p_actions)),
        "issued_on_right": date_ok,
        "exactly_right": date_ok and p_actions == g_actions,
    }


def score_all(pred_dir: Path, gold_dir: Path) -> dict:
    schedules, orders, missing = [], [], []
    model_ids = set()
    for gold_file in sorted(Path(gold_dir).glob("*.gold.json")):
        gold = json.loads(gold_file.read_text())
        pred_file = Path(pred_dir) / f"{gold['doc_id']}.extracted.json"
        if not pred_file.exists():
            missing.append(gold["doc_id"])
            continue
        pred = json.loads(pred_file.read_text())
        model_ids.add(pred.get("model_id"))
        (schedules if gold["kind"] == "schedule" else orders).append(
            score_schedule(pred, gold) if gold["kind"] == "schedule" else score_order(pred, gold))

    rules_total = sum(s["gold_rules"] for s in schedules)
    rules_right = sum(s["exactly_right"] for s in schedules)
    orders_right = sum(o["exactly_right"] for o in orders)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_ids": sorted(m for m in model_ids if m),
        "headline": {
            "rules_exactly_right": rules_right, "rules_total": rules_total,
            "rules_pct": round(100 * rules_right / rules_total, 1) if rules_total else None,
            "orders_exactly_right": orders_right, "orders_total": len(orders),
            "overclaims": sum(s["overclaims"] for s in schedules),
            "citation_valid_rate": schedules[0]["citation_valid_rate"] if len(schedules) == 1 else None,
        },
        "schedules": schedules,
        "orders": orders,
        "not_yet_extracted": missing,
    }


def load_results(path: Path) -> dict | None:
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else None
