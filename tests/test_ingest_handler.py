import json
import os

from conftest import FIX


class FakeS3:
    def __init__(self, objects):
        self.objects, self.put = objects, {}

    def get_object(self, Bucket, Key):
        import io
        return {"Body": io.BytesIO(self.objects[Key])}

    def put_object(self, Bucket, Key, Body, ContentType=None):
        self.put[Key] = Body


def test_ingest_handler_end_to_end(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("TABLE_NAME", "t")
    monkeypatch.setenv("USE_TEXTRACT", "false")
    from handlers import ingest
    from stagewise.extractor import BedrockExtractor
    from stagewise.fake import FakeBedrock
    from stagewise.store import MemoryStore

    s3 = FakeS3({"schedule/GRAP Schedule.pdf": (FIX / "synthetic_schedule.pdf").read_bytes()})
    store = MemoryStore()
    monkeypatch.setattr(ingest, "s3", s3)
    monkeypatch.setattr(ingest, "store", store)
    monkeypatch.setattr(ingest.pipeline, "make_extractor",
                        lambda: BedrockExtractor(FakeBedrock([json.loads((FIX / "schedule_model_output.json").read_text())]), "m"))

    event = {"Records": [{"s3": {"bucket": {"name": "b"}, "object": {"key": "schedule/GRAP+Schedule.pdf"}}}]}
    out = ingest.handler(event, None)
    assert out["ingested"][0]["doc_id"] == "grap-schedule"
    assert "processed/grap-schedule.extracted.json" in s3.put
    assert store.active_ruleset()["report"]["verification"]["unverified"] == 1
