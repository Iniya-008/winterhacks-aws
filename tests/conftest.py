import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
FIX = ROOT / "tests" / "fixtures"

from stagewise.doctext import load_text  # noqa: E402
from stagewise.extractor import BedrockExtractor  # noqa: E402
from stagewise.fake import FakeBedrock  # noqa: E402,F401


def _fix_json(name):
    return json.loads((FIX / name).read_text())


@pytest.fixture
def schedule_doc():
    return load_text("synthetic-schedule", (FIX / "synthetic_schedule.txt").read_text())


@pytest.fixture
def ruleset(schedule_doc):
    ext = BedrockExtractor(FakeBedrock([_fix_json("schedule_model_output.json")]), "fake-model")
    return ext.extract_schedule(schedule_doc)


def _order(fname_txt, fname_json, doc_id):
    doc = load_text(doc_id, (FIX / fname_txt).read_text())
    ext = BedrockExtractor(FakeBedrock([_fix_json(fname_json)]), "fake-model")
    return ext.extract_order(doc)["order"]


@pytest.fixture
def invoke3():
    return _order("synthetic_order_invoke3.txt", "order_invoke3_model_output.json", "test-order-invoke-3")


@pytest.fixture
def relax():
    return _order("synthetic_order_relax.txt", "order_relax_model_output.json", "test-order-relax")


@pytest.fixture
def families():
    from stagewise import resource_json
    return {f["id"]: f for f in resource_json("families.json")}
