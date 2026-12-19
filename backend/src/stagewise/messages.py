"""Plain-language wording. Templates, not a model, so the words can never
claim more than the rule says. 'may' stays 'may'."""

from __future__ import annotations

_ROMAN = {0: "Pre-primary", 1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII"}
_FUEL = {"petrol": "petrol", "diesel": "diesel", "cng": "CNG", "electric": "electric"}
_BS = {"BS1": "BS-I", "BS2": "BS-II", "BS3": "BS-III", "BS4": "BS-IV", "BS6": "BS-VI"}
_STAGE_SHORT = {0: "no GRAP stage", 1: "Stage I", 2: "Stage II", 3: "Stage III", 4: "Stage IV"}
_MODE_TEXT = {
    "hybrid": "run in hybrid mode (in person and online)",
    "online": "move online",
    "closed": "stay closed for in-person classes",
    "outdoor_activities_stopped": "stop outdoor activities",
}


def roman(n: int) -> str:
    return _ROMAN.get(n, str(n))


_MODE_TAG = {"hybrid": "Hybrid", "online": "Online", "closed": "Closed", "outdoor_activities_stopped": "No outdoor play"}


def item(subject, who, level, verdict, text, citations, couldnt_verify):
    return {"subject": subject, "who": who, "tag": text.get("tag", ""), "level": level, "verdict": verdict, "headline": text["headline"],
            "detail": text.get("detail", ""), "citations": citations, "couldnt_verify": couldnt_verify}


def _stage(state) -> str:
    return _STAGE_SHORT[state.stage]


# ---------------- school ----------------
def school_rule(child, rule, others, gov):
    mode = rule["school"]["mode"]
    cls = roman(int(child["class"]))
    extra = [o["plain_summary"] for o in others]
    if rule["obligation"] == "mandatory":
        headline = f"Class {cls} must {_MODE_TEXT[mode]}."
        detail = (f"GRAP {_stage_of(rule)} requires this for {child['name']}'s class. "
                  "Your school decides the timetable and how the online option works.")
    else:
        headline = f"Class {cls} may {_MODE_TEXT[mode]}. Not confirmed yet."
        detail = f"GRAP leaves this to {gov}. Wait for a notice from them or the school."
    if extra:
        detail += " Also: " + " ".join(extra)
    tag = _MODE_TAG[mode] if rule["obligation"] == "mandatory" else f"Maybe {_MODE_TAG[mode].lower()}"
    return {"headline": headline, "detail": detail, "tag": tag}


def school_relaxed(child, rule, rel):
    cls = roman(int(child["class"]))
    headline = f"Class {cls}: the usual {_stage_of(rule)} school rule has been relaxed."
    detail = rel.replacement or "A later order relaxed this clause for educational institutions. Check the school's notice."
    return {"headline": headline, "detail": detail, "tag": "Relaxed"}


def school_no_change(child, state):
    cls = roman(int(child["class"]))
    if state.stage == 0:
        return {"headline": f"School as usual for Class {cls}.", "detail": "No GRAP stage is in force.", "tag": "As usual"}
    return {"headline": f"No GRAP change for Class {cls}.",
            "detail": f"Rules in force up to {_stage(state)} don't cover this class. School runs as usual unless the school says otherwise.",
            "tag": "As usual"}


def school_unverified(rule):
    notes = ["Your school's own notice: GRAP sets the rule, the school sets the timetable."]
    if rule["school"]["mode"] == "hybrid":
        notes.append("Whether in-person attendance is optional for your child; that is up to the school.")
    return notes


def school_unverified_none():
    return ["A school can still choose to go online on its own."]


# ---------------- vehicles ----------------
def vehicle_desc(v):
    return f"{_BS.get(v['bs'], v['bs'])} {_FUEL.get(v['fuel'], v['fuel'])}"


def vehicle_restricted(v, rule, state):
    return {"headline": f"Don't drive the {v['label']}.",
            "detail": f"{vehicle_desc(v)} cars are restricted under GRAP {_stage_of(rule)}. "
                      "Plan a cab, metro or carpool, or use another car that isn't restricted.", "tag": "Don't drive"}


def vehicle_maybe(v, rule, gov):
    return {"headline": f"The {v['label']} may be restricted. Not confirmed yet.",
            "detail": f"GRAP leaves this decision to {gov}.", "tag": "Maybe restricted"}


def vehicle_exempt(v, rule, exemption, state):
    return {"headline": f"The {v['label']} is covered by an exemption.",
            "detail": f"The restriction lists an exemption for {exemption}. Carry proof in the car.", "tag": "Exempt"}


def vehicle_no_change(v, state):
    if state.stage == 0:
        return {"headline": f"The {v['label']} is fine to drive.", "detail": "No GRAP stage is in force.", "tag": "OK to drive"}
    return {"headline": f"The {v['label']} is fine to drive.",
            "detail": f"No GRAP rule up to {_stage(state)} restricts {vehicle_desc(v)} cars.", "tag": "OK to drive"}


def vehicle_unverified(v, rule):
    notes = [f"Your car's emission norm ({vehicle_desc(v)}) comes from your profile. Check your RC if unsure."]
    if rule:
        notes.append("Fines and checkpoint timings are set by traffic police, not by this order.")
    return notes


# ---------------- work ----------------
def work_required(a, rule):
    cap = (rule.get("work") or {}).get("onsite_cap_pct")
    cap_text = f"at {cap}% in the office" if cap is not None else "with reduced attendance"
    return {"headline": f"{a['name']}'s office must run {cap_text}.",
            "detail": "Ask your manager which days you're in. The rest work from home.",
            "tag": f"{cap}% in office" if cap is not None else "Reduced office"}


def work_maybe(a, rule, gov):
    cap = (rule.get("work") or {}).get("onsite_cap_pct")
    cap_text = f"{cap}% in the office and the rest working from home" if cap is not None else "work from home"
    return {"headline": "Work from home is possible, not confirmed.",
            "detail": f"GRAP {_stage_of(rule)} lets {gov} decide on {cap_text}. "
                      "Until they announce it, plan to go in as usual.", "tag": "Maybe WFH"}


def work_no_change(a, state):
    return {"headline": "Work as usual.",
            "detail": "No GRAP rule in force covers office attendance." if state.stage else "No GRAP stage is in force.",
            "tag": "As usual"}


def work_unverified(a, rule, gov):
    notes = []
    if rule and rule["obligation"] == "state_decides":
        notes.append(f"Whether {gov} has issued its own order. StageWise reads CAQM orders, not state notices.")
    notes.append("Your employer can still choose work from home on its own.")
    return notes


# ---------------- headline ----------------
def headline(items, state, gov):
    if state.stage == 0:
        return "No GRAP restrictions are in force."
    act = sum(1 for i in items if i["level"] == "act")
    watch = sum(1 for i in items if i["level"] == "watch")
    parts = []
    if act:
        parts.append(f"{act} thing{'s' if act != 1 else ''} change{'s' if act == 1 else ''} for your family")
    if watch:
        parts.append(f"{watch} depend{'s' if watch == 1 else ''} on a decision not made yet")
    if not parts:
        return f"{_STAGE_SHORT[state.stage]} is in force, but nothing changes for your family."
    text = " and ".join(parts)
    return text[0].upper() + text[1:] + "."


def _stage_of(rule):
    return f"Stage {roman(rule['stage'])}, clause {rule['clause']}"
