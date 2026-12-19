"""The deploy helper's smoke-test cleanup must never leave synthetic data behind
or delete a real schedule. Runs against moto's fake AWS."""
import importlib.util
import json
from pathlib import Path

import pytest

moto = pytest.importorskip("moto")


def load_setup():
    path = Path(__file__).resolve().parents[1] / "scripts" / "aws_setup.py"
    spec = importlib.util.spec_from_file_location("aws_setup", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@moto.mock_aws
def test_smoke_cleanup_restores_real_schedule(monkeypatch):
    import boto3
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    setup = load_setup()
    sess = boto3.Session(region_name="ap-south-1")
    sess.client("s3").create_bucket(Bucket="sw-test-bucket", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
    ddb = sess.resource("dynamodb")
    table = ddb.create_table(TableName="t", BillingMode="PAY_PER_REQUEST",
                             KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
                             AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}])
    real = {"pk": "RULESET", "sk": "ACTIVE", "body": json.dumps({"doc_id": "grap-schedule"})}
    table.put_item(Item=real)
    # what a smoke run leaves behind
    table.put_item(Item={"pk": "RULESET", "sk": "ACTIVE", "body": json.dumps({"doc_id": "smoke-test-schedule"})})
    table.put_item(Item={"pk": "RULESET", "sk": "smoke-test-schedule", "body": "{}"})
    table.put_item(Item={"pk": "ORDER", "sk": "2026-12-18#smoke-test-order", "body": "{}"})
    table.put_item(Item={"pk": "ORDER", "sk": "2025-11-11#real-order", "body": "{}"})
    s3 = sess.client("s3")
    for k in ("schedule/smoke-test-schedule.txt", "processed/smoke-test-order.extracted.json", "orders/real.pdf"):
        s3.put_object(Bucket="sw-test-bucket", Key=k, Body=b"x")

    setup._cleanup_smoke(sess, {"bucket": "sw-test-bucket", "table": "t"}, previous_active=real)

    assert json.loads(table.get_item(Key={"pk": "RULESET", "sk": "ACTIVE"})["Item"]["body"])["doc_id"] == "grap-schedule"
    orders = [i["sk"] for i in table.scan()["Items"] if i["pk"] == "ORDER"]
    assert orders == ["2025-11-11#real-order"]
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket="sw-test-bucket")["Contents"]]
    assert keys == ["orders/real.pdf"]


@moto.mock_aws
def test_api_lambda_against_dynamodb(monkeypatch, ruleset, invoke3):
    """The deployed API Lambda path: real Store code on (fake) DynamoDB, through the Lambda handler."""
    import boto3
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("TABLE_NAME", "t2")
    boto3.resource("dynamodb", region_name="ap-south-1").create_table(
        TableName="t2", BillingMode="PAY_PER_REQUEST",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}])
    from stagewise.store import Store
    from handlers import api
    st = Store()
    st.put_ruleset(ruleset)
    st.put_order({"order": invoke3})
    monkeypatch.setattr(api, "_store", st)
    event = {"rawPath": "/briefing", "requestContext": {"http": {"method": "GET"}},
             "queryStringParameters": {"family": "priya", "date": "2026-12-19"}}
    resp = api.handler(event, None)
    body = json.loads(resp["body"])
    assert resp["statusCode"] == 200 and body["grap"]["stage"] == 3
    assert resp["headers"]["content-type"] == "application/json"
