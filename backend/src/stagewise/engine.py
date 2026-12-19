"""The deterministic decision engine. No model calls in here.

Given verified schedule rules, the orders issued so far, a family profile and a
date, it works out which GRAP stage is in force for the family's area, which
rules apply to each child, car and job, and cites the exact source line for
every verdict. Rules whose quote could not be verified are never used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from .areas import AREA_GOVERNMENT, AREA_LABELS, normalise_all
from . import messages as M

IST = timezone(timedelta(hours=5, minutes=30))
STAGE_NAMES = {0: "No GRAP stage", 1: "Stage I (Poor)", 2: "Stage II (Very Poor)", 3: "Stage III (Severe)", 4: "Stage IV (Severe+)"}
BS_RANK = {"BS1": 1, "BS2": 2, "BS3": 3, "BS4": 4, "BS6": 6}
MODE_RANK = {"closed": 4, "online": 3, "hybrid": 2, "outdoor_activities_stopped": 1}
OBLIGATION_RANK = {"mandatory": 3, "state_decides": 2, "advisory": 1}
USABLE = {"verified", "verified_relocated"}


# ---------------------------------------------------------------- state ----
@dataclass
class Relaxation:
    stage: int
    clauses: list[str]
    scope: str | None
    replacement: str | None
    order_id: str
    source: dict


@dataclass
class GrapState:
    area: str
    stage: int = 0
    invoked_by: dict | None = None  # {order_id, issued_on, issued_time, source}
    relaxations: list[Relaxation] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)


def _order_time(order: dict) -> datetime:
    if order.get("effective_from"):
        try:
            dt = datetime.fromisoformat(order["effective_from"])
            return dt if dt.tzinfo else dt.replace(tzinfo=IST)
        except ValueError:
            pass
    d = date.fromisoformat(order["issued_on"])
    t = time.fromisoformat(order["issued_time"]) if order.get("issued_time") else time(0, 0)
    return datetime.combine(d, t, tzinfo=IST)


def grap_state(orders: list[dict], area: str, as_of: datetime) -> GrapState:
    state = GrapState(area=area)
    for order in sorted(orders, key=_order_time):
        if _order_time(order) > as_of:
            continue
        for action in order.get("actions", []):
            if action.get("verification", {}).get("status") not in USABLE:
                continue
            if area not in normalise_all(action.get("areas")):
                continue
            entry = {"order_id": order["order_id"], "issued_on": order["issued_on"], "issued_time": order.get("issued_time"),
                     "type": action["type"], "stage": action["stage"], "source": action["source"]}
            state.history.append(entry)
            if action["type"] == "invoke" and action["stage"] >= state.stage:
                state.stage = action["stage"]
                state.invoked_by = entry
            elif action["type"] == "revoke" and action["stage"] <= state.stage:
                state.stage = action["stage"] - 1
                state.invoked_by = entry
            elif action["type"] == "relax":
                state.relaxations.append(Relaxation(action["stage"], [str(c) for c in action.get("clauses") or []],
                                                    action.get("scope"), action.get("replacement"), order["order_id"], action["source"]))
    return state


# ------------------------------------------------------------- helpers ----
def _cite(rule: dict, doc_id: str) -> dict:
    s = rule["source"]
    return {"kind": "schedule", "doc_id": doc_id, "rule_id": rule["rule_id"], "stage": rule["stage"], "clause": rule["clause"],
            "page": s["page"], "line_start": s["line_start"], "line_end": s["line_end"], "quote": s["quote"],
            "status": rule["verification"]["status"]}


def _cite_order(entry_or_relax) -> dict:
    if isinstance(entry_or_relax, Relaxation):
        src, oid = entry_or_relax.source, entry_or_relax.order_id
    else:
        src, oid = entry_or_relax["source"], entry_or_relax["order_id"]
    return {"kind": "order", "doc_id": oid, "page": src["page"], "line_start": src["line_start"], "line_end": src["line_end"], "quote": src["quote"]}


def _in_force(rules: list[dict], state: GrapState, category: str) -> list[dict]:
    return [r for r in rules
            if r.get("category") == category
            and r.get("verification", {}).get("status") in USABLE
            and r["stage"] <= state.stage
            and state.area in normalise_all(r.get("areas"))]


def _relaxation_for(rule: dict, state: GrapState, topic_words: tuple[str, ...]) -> Relaxation | None:
    for rel in state.relaxations:
        if rel.stage == rule["stage"] and str(rule["clause"]) in rel.clauses:
            if rel.scope is None or any(w in rel.scope.lower() for w in topic_words):
                return rel
    return None


def _strongest(rules: list[dict], key) -> dict:
    return max(rules, key=lambda r: (OBLIGATION_RANK[r["obligation"]], key(r)))


# ------------------------------------------------------------- topics ----
def school_items(child: dict, rules: list[dict], state: GrapState, doc_id: str) -> dict:
    cls = int(child["class"])
    applicable = [r for r in _in_force(rules, state, "school") if cls in (r.get("school") or {}).get("classes", [])]
    subject = f"{child['name']}, Class {M.roman(cls)}"
    who = child["name"]
    if not applicable:
        return M.item(subject, who, "clear", "NO_CHANGE", M.school_no_change(child, state), [], M.school_unverified_none())

    main = _strongest(applicable, key=lambda r: MODE_RANK[r["school"]["mode"]])
    others = [r for r in applicable if r is not main]
    rel = _relaxation_for(main, state, ("school", "educat", "class", "student"))
    citations = [_cite(main, doc_id)] + [_cite(r, doc_id) for r in others]
    if rel:
        citations.append(_cite_order(rel))
        return M.item(subject, who, "watch", "RELAXED", M.school_relaxed(child, main, rel), citations, M.school_unverified(main))
    level = {"mandatory": "act", "state_decides": "watch", "advisory": "watch"}[main["obligation"]]
    verdict = {"mandatory": "REQUIRED", "state_decides": "STATE_DECIDES", "advisory": "ADVISORY"}[main["obligation"]]
    text = M.school_rule(child, main, others, AREA_GOVERNMENT.get(state.area))
    return M.item(subject, who, level, verdict, text, citations, M.school_unverified(main))


def _vehicle_matches(vehicle: dict, rule: dict) -> bool:
    v = rule.get("vehicle") or {}
    types = v.get("vehicle_types", [])
    if "ANY" not in types and vehicle["type"] not in types:
        return False
    for entry in v.get("restricted", []):
        fuel_ok = entry["fuel"] in ("any", vehicle["fuel"])
        bs_ok = entry["bs_at_or_below"] == "ANY" or BS_RANK.get(vehicle["bs"], 99) <= BS_RANK[entry["bs_at_or_below"]]
        if fuel_ok and bs_ok:
            return True
    return False


def vehicle_items(vehicle: dict, rules: list[dict], state: GrapState, doc_id: str) -> dict:
    subject = f"Your {vehicle['label']} ({M.vehicle_desc(vehicle)})"
    who = vehicle["label"][:1].upper() + vehicle["label"][1:]
    applicable = [r for r in _in_force(rules, state, "vehicle") if _vehicle_matches(vehicle, r)]
    if not applicable:
        return M.item(subject, who, "clear", "NO_CHANGE", M.vehicle_no_change(vehicle, state), [], M.vehicle_unverified(vehicle, None))
    main = _strongest(applicable, key=lambda r: 0)
    citations = [_cite(r, doc_id) for r in applicable]
    exempt = [e for e in (main.get("vehicle") or {}).get("exempt", []) if vehicle.get("exemption") and vehicle["exemption"].lower() in e.lower()]
    if exempt:
        return M.item(subject, who, "watch", "EXEMPT", M.vehicle_exempt(vehicle, main, exempt[0], state), citations, M.vehicle_unverified(vehicle, main))
    if main["obligation"] == "mandatory":
        return M.item(subject, who, "act", "RESTRICTED", M.vehicle_restricted(vehicle, main, state), citations, M.vehicle_unverified(vehicle, main))
    return M.item(subject, who, "watch", "STATE_DECIDES", M.vehicle_maybe(vehicle, main, AREA_GOVERNMENT.get(state.area)), citations, M.vehicle_unverified(vehicle, main))


def work_items(adult: dict, rules: list[dict], state: GrapState, doc_id: str) -> dict:
    subject = f"{adult['name']}, {adult['sector'].replace('_', ' ')} sector job"
    who = adult["name"]
    applicable = [r for r in _in_force(rules, state, "work") if adult["sector"] in (r.get("work") or {}).get("sectors", [])]
    gov = AREA_GOVERNMENT.get(state.area, "your state government")
    if not applicable:
        return M.item(subject, who, "clear", "NO_CHANGE", M.work_no_change(adult, state), [], M.work_unverified(adult, None, gov))
    main = _strongest(applicable, key=lambda r: 100 - ((r.get("work") or {}).get("onsite_cap_pct") or 100))
    citations = [_cite(r, doc_id) for r in applicable]
    if main["obligation"] == "mandatory":
        return M.item(subject, who, "act", "REQUIRED", M.work_required(adult, main), citations, M.work_unverified(adult, main, gov))
    return M.item(subject, who, "watch", "STATE_DECIDES", M.work_maybe(adult, main, gov), citations, M.work_unverified(adult, main, gov))


# ------------------------------------------------------------- briefing ----
def default_target(now: datetime | None = None) -> date:
    now = (now or datetime.now(IST)).astimezone(IST)
    return (now + timedelta(days=1)).date() if now.hour >= 12 else now.date()


def briefing(family: dict, ruleset: dict, orders: list[dict], target: date | None = None) -> dict:
    """Everything the family page shows. `ruleset` is the output of extract_schedule."""
    target = target or default_target()
    as_of = datetime.combine(target, time(7, 0), tzinfo=IST)  # what's in force when school starts
    area = next(iter(normalise_all([family["area"]])))
    rules = ruleset.get("rules", [])
    doc_id = ruleset.get("doc_id", "grap-schedule")
    state = grap_state(orders, area, as_of)

    sections = [
        {"topic": "school", "title": "School", "items": [school_items(c, rules, state, doc_id) for c in family.get("children", [])]},
        {"topic": "car", "title": "Car", "items": [vehicle_items(v, rules, state, doc_id) for v in family.get("vehicles", [])]},
        {"topic": "work", "title": "Work", "items": [work_items(a, rules, state, doc_id) for a in family.get("adults", []) if a.get("sector")]},
    ]
    sections = [s for s in sections if s["items"]]
    all_items = [i for s in sections for i in s["items"]]

    advisories = [{"rule_id": r["rule_id"], "summary": r["plain_summary"], "citation": _cite(r, doc_id)}
                  for r in _in_force(rules, state, "public_advisory")]

    return {
        "family": {k: family[k] for k in ("id", "name", "tagline") if k in family},
        "area": AREA_LABELS.get(area, area),
        "target_date": target.isoformat(),
        "target_label": target.strftime("%A, %d %b"),
        "grap": {
            "stage": state.stage,
            "stage_name": STAGE_NAMES[state.stage],
            "since": state.invoked_by and {**_cite_order(state.invoked_by), "issued_on": state.invoked_by["issued_on"],
                                           "issued_time": state.invoked_by["issued_time"], "type": state.invoked_by["type"]},
            "relaxations": [{"stage": r.stage, "clauses": r.clauses, "scope": r.scope, "replacement": r.replacement,
                             "citation": _cite_order(r)} for r in state.relaxations],
            "history": state.history,
        },
        "headline": M.headline(all_items, state, AREA_GOVERNMENT.get(area)),
        "sections": sections,
        "also_in_force": advisories,
        "ruleset": {"doc_id": doc_id, "rules_total": len(rules),
                    "rules_used": sum(1 for r in rules if r.get("verification", {}).get("status") in USABLE)},
        "principle": "The model reads. Code decides.",
    }
