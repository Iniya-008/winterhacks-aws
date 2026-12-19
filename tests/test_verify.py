from stagewise.verify import norm


def by_id(ruleset, rid):
    return next(r for r in ruleset["rules"] if r["rule_id"] == rid)


def test_quotes_verified(ruleset):
    assert by_id(ruleset, "S3-C11")["verification"]["status"] == "verified"
    assert by_id(ruleset, "S3-C5")["verification"]["status"] == "verified"  # quote spans two lines


def test_wrong_line_numbers_are_corrected(ruleset):
    r = by_id(ruleset, "S2-C2")
    assert r["verification"]["status"] == "verified_relocated"
    assert (r["source"]["page"], r["source"]["line_start"]) == (1, 8)


def test_hallucinated_rule_is_unverified(ruleset):
    assert by_id(ruleset, "S3-C99")["verification"]["status"] == "unverified"


def test_may_downgrades_mandatory(ruleset):
    r = by_id(ruleset, "S3-C12")
    assert r["obligation"] == "state_decides"
    assert any("downgraded" in n for n in r["verification"]["notes"])


def test_report(ruleset):
    rep = ruleset["report"]
    assert rep["rules_after_dedupe"] == 11
    assert rep["verification"]["unverified"] == 1
    assert rep["citation_valid_rate"] == round(10 / 11, 3)


def test_norm_handles_typography():
    assert norm("State\u2019s  \u201cbest\u201d \u2013 plan") == norm("State's \"best\" - plan")
    assert norm("hy-\nbrid mode") == "hybrid mode"


def test_orders_verified(invoke3, relax):
    assert invoke3["actions"][0]["verification"]["status"] == "verified"
    assert relax["actions"][0]["verification"]["status"] == "verified"
    assert invoke3["order_id"] == "test-order-invoke-3"


def test_pdf_path_matches_text_path():
    """Same model output, but the document comes from a real PDF via pypdf."""
    import json
    from conftest import FIX, FakeBedrock
    from stagewise.doctext import load_pdf
    from stagewise.extractor import BedrockExtractor
    doc = load_pdf("synthetic-schedule", (FIX / "synthetic_schedule.pdf").read_bytes())
    out = BedrockExtractor(FakeBedrock([json.loads((FIX / "schedule_model_output.json").read_text())]), "m").extract_schedule(doc)
    assert out["report"]["verification"]["unverified"] == 1
    assert out["report"]["citation_valid_rate"] == round(10 / 11, 3)


def test_textract_failure_does_not_crash():
    """A scanned page on an account without Textract: the page is left empty, ingestion continues."""
    import io
    from pypdf import PdfWriter
    from stagewise.doctext import load_pdf

    class NoTextract:
        def detect_document_text(self, **kw):
            raise RuntimeError("AccessDeniedException")

    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    w.write(buf)
    doc = load_pdf("scan", buf.getvalue(), textract_client=NoTextract())
    assert doc.stats()["unreadable_pages"] == [1]
