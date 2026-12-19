from datetime import date, datetime

from stagewise import engine


def items(brief, topic):
    return next(s for s in brief["sections"] if s["topic"] == topic)["items"]


def test_priya_stage3(ruleset, invoke3, families):
    b = engine.briefing(families["priya"], ruleset, [invoke3], date(2026, 12, 19))
    assert b["grap"]["stage"] == 3
    assert b["area"] == "Gurugram"
    school = items(b, "school")
    aarav, diya = school
    assert aarav["verdict"] == "REQUIRED" and aarav["citations"][0]["rule_id"] == "S3-C11"
    assert diya["verdict"] == "NO_CHANGE"  # Class VII is only covered at Stage IV
    car = items(b, "car")[0]
    assert car["verdict"] == "RESTRICTED" and car["citations"][0]["clause"] == "5"
    work = items(b, "work")[0]
    assert work["verdict"] == "STATE_DECIDES" and "Haryana" in work["detail"]
    assert b["headline"].startswith("2 things change")
    assert b["grap"]["since"]["quote"].startswith("the Sub-Committee hereby invokes")


def test_every_verdict_has_a_citation_or_is_no_change(ruleset, invoke3, families):
    for fam in families.values():
        b = engine.briefing(fam, ruleset, [invoke3], date(2026, 12, 19))
        for s in b["sections"]:
            for it in s["items"]:
                assert it["verdict"] == "NO_CHANGE" or it["citations"], it
                assert it["couldnt_verify"], it


def test_unverified_rule_never_used(ruleset, invoke3, families):
    # S3-C99 (hallucinated) would ban every car. The BS-VI petrol car must stay clear.
    b = engine.briefing(families["verma"], ruleset, [invoke3], date(2026, 12, 19))
    assert items(b, "car")[0]["verdict"] == "NO_CHANGE"


def test_order_before_it_is_issued_does_not_apply(ruleset, invoke3, families):
    b = engine.briefing(families["priya"], ruleset, [invoke3], date(2026, 12, 18))  # 07:00 on the 18th, order at 21:00
    assert b["grap"]["stage"] == 0
    assert all(i["level"] == "clear" for s in b["sections"] for i in s["items"])


def test_relaxation(ruleset, invoke3, relax, families):
    b = engine.briefing(families["priya"], ruleset, [invoke3, relax], date(2026, 12, 20))
    aarav = items(b, "school")[0]
    assert aarav["verdict"] == "RELAXED"
    assert any(c["kind"] == "order" and c["doc_id"] == "test-order-relax" for c in aarav["citations"])


def test_revoke(ruleset, invoke3, families):
    revoke = {"order_id": "rev", "issued_on": "2026-12-20", "issued_time": "10:00", "effective": "immediate",
              "actions": [{"type": "revoke", "stage": 3, "areas": ["NCR"], "description": "", "verification": {"status": "verified"},
                           "source": {"page": 1, "line_start": 1, "line_end": 1, "quote": "revoked"}}]}
    assert engine.grap_state([invoke3, revoke], "GURUGRAM", datetime(2026, 12, 21, 7, tzinfo=engine.IST)).stage == 2


def test_stage4_covers_class7(ruleset, families):
    invoke4 = {"order_id": "s4", "issued_on": "2026-12-18", "issued_time": "21:00", "effective": "immediate",
               "actions": [{"type": "invoke", "stage": 4, "areas": ["NCR"], "description": "", "verification": {"status": "verified"},
                            "source": {"page": 1, "line_start": 1, "line_end": 1, "quote": "invokes Stage-IV"}}]}
    b = engine.briefing(families["priya"], ruleset, [invoke4], date(2026, 12, 19))
    assert [i["verdict"] for i in items(b, "school")] == ["REQUIRED", "REQUIRED"]
    assert len(b["also_in_force"]) == 3  # two Stage I advisories + Stage IV mask advisory


def test_khan_old_petrol_restricted_in_noida(ruleset, invoke3, families):
    b = engine.briefing(families["khan"], ruleset, [invoke3], date(2026, 12, 19))
    assert items(b, "car")[0]["verdict"] == "RESTRICTED"
    assert [s["topic"] for s in b["sections"]] == ["car"]


def test_exemption(ruleset, invoke3, families):
    fam = dict(families["khan"])
    fam["vehicles"] = [dict(fam["vehicles"][0], exemption="persons with disabilities")]
    b = engine.briefing(fam, ruleset, [invoke3], date(2026, 12, 19))
    assert items(b, "car")[0]["verdict"] == "EXEMPT"
