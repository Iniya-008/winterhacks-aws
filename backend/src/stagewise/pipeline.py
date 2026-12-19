"""Shared by the Lambda handler and the local CLI: PDF in, verified JSON out."""

from __future__ import annotations

import os
import re

from .doctext import load_pdf, load_text
from .extractor import BedrockExtractor


def doc_id_from_key(key: str) -> str:
    name = key.rsplit("/", 1)[-1]
    name = re.sub(r"\.(pdf|txt)$", "", name, flags=re.I)
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", name).strip("-").lower() or "document"


def kind_from_key(key: str) -> str:
    """schedule/... -> schedule; orders/... -> order."""
    return "schedule" if key.startswith("schedule/") or "schedule" in key.lower().split("/")[0] else "order"


def make_extractor(session=None) -> BedrockExtractor:
    import boto3
    session = session or boto3
    region = os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION") or "ap-south-1"
    client = session.client("bedrock-runtime", region_name=region)
    return BedrockExtractor(client, os.environ.get("BEDROCK_MODEL_ID", "apac.amazon.nova-pro-v1:0"))


def run(key: str, body: bytes, extractor: BedrockExtractor, textract=None, kind: str | None = None) -> tuple[dict, dict]:
    """Returns (extracted, document_dict)."""
    doc_id = doc_id_from_key(key)
    if key.lower().endswith(".txt"):
        doc = load_text(doc_id, body.decode("utf-8"))
    else:
        doc = load_pdf(doc_id, body, textract_client=textract)
    kind = kind or kind_from_key(key)
    extracted = extractor.extract_schedule(doc) if kind == "schedule" else extractor.extract_order(doc)
    extracted["document_stats"] = doc.stats()
    return extracted, doc.to_dict()
