#!/usr/bin/env python3
"""One command to put StageWise on your AWS account. Works on Windows, Mac and Linux.

    python scripts/aws_setup.py check       # tools, credentials, Bedrock model access
    python scripts/aws_setup.py deploy      # SAM build + deploy, writes frontend/config.js
    python scripts/aws_setup.py smoke       # end-to-end test on synthetic docs, then cleans up
    python scripts/aws_setup.py frontend    # publish the web app on AWS Amplify Hosting
    python scripts/aws_setup.py upload schedule data/grap_schedule.pdf
    python scripts/aws_setup.py upload order data/orders/2025-11-11_invoke_stage3.pdf
    python scripts/aws_setup.py status      # what's deployed and what's been ingested
    python scripts/aws_setup.py all         # check + deploy + smoke + frontend

Options: --region ap-south-1  --stack stagewise  --model <bedrock model id>
Needs: Python 3.10+, boto3, AWS CLI v2 (signed in), AWS SAM CLI.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / ".stagewise.json"

try:
    import boto3
    from botocore.exceptions import ClientError, NoCredentialsError
except ImportError:
    sys.exit("boto3 is missing. Run:  pip install boto3")


# ---------------------------------------------------------------- helpers
def say(msg: str, kind: str = "") -> None:
    mark = {"ok": "[ok]  ", "bad": "[!!]  ", "step": "\n==> ", "": "      "}[kind]
    print(f"{mark}{msg}", flush=True)


def load_state() -> dict:
    return json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}


def save_state(**kw) -> dict:
    s = load_state()
    s.update(kw)
    STATE_FILE.write_text(json.dumps(s, indent=2))
    return s


def run(cmd: list[str]) -> None:
    say(" ".join(cmd))
    exe = shutil.which(cmd[0])
    if not exe:
        sys.exit(f"'{cmd[0]}' is not installed or not on PATH. See docs/AWS_SETUP.md.")
    subprocess.run([exe, *cmd[1:]], cwd=ROOT, check=True)


def session(region: str):
    return boto3.Session(region_name=region)


def stack_outputs(sess, stack: str) -> dict:
    cf = sess.client("cloudformation")
    try:
        out = cf.describe_stacks(StackName=stack)["Stacks"][0].get("Outputs", [])
    except ClientError:
        return {}
    return {o["OutputKey"]: o["OutputValue"] for o in out}


def http_get_json(url: str):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode())


# ---------------------------------------------------------------- check
def cmd_check(a) -> bool:
    say("Checking your machine and AWS account", "step")
    ok = True
    for tool, hint in (("aws", "AWS CLI v2"), ("sam", "AWS SAM CLI")):
        if shutil.which(tool):
            say(f"{hint} found", "ok")
        else:
            say(f"{hint} not found. Install it (docs/AWS_SETUP.md, step 2).", "bad")
            ok = False

    sess = session(a.region)
    try:
        ident = sess.client("sts").get_caller_identity()
        say(f"Signed in to account {ident['Account']} as {ident['Arn'].split('/')[-1]}", "ok")
    except (NoCredentialsError, ClientError) as e:
        say(f"Not signed in to AWS ({type(e).__name__}). Run 'aws configure' or 'aws sso login' (docs/AWS_SETUP.md, step 3).", "bad")
        return False

    say(f"Region: {a.region}")
    say("New 'free plan' accounts in India are tied to ap-southeast-2 (Sydney). If deploy fails with")
    say("access errors, check your Region in AWS Settings and pass --region <that region>.")
    model = a.model or load_state().get("model")
    say("Testing Bedrock (one tiny call)...")
    cmd = [sys.executable, str(ROOT / "scripts" / "bedrock_check.py"), "--region", a.region]
    if model:
        cmd += ["--model", model]
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    print("\n".join("      " + l for l in res.stdout.strip().splitlines()))
    found = [l.split("=", 1)[1].strip() for l in res.stdout.splitlines() if "BEDROCK_MODEL_ID=" in l]
    if res.returncode == 0 and found:
        save_state(model=found[0], region=a.region)
        say(f"Bedrock works with {found[0]} (saved for deploy)", "ok")
    else:
        say("Bedrock isn't callable yet. Open the Bedrock console in this region > Model access, enable a model, then re-run.", "bad")
        ok = False
    return ok


# ---------------------------------------------------------------- deploy
def cmd_deploy(a) -> dict:
    st = load_state()
    model = a.model or st.get("model")
    if not model:
        sys.exit("No Bedrock model chosen yet. Run:  python scripts/aws_setup.py check")
    say(f"Deploying stack '{a.stack}' to {a.region} with model {model}", "step")
    run(["sam", "build", "--template", "template.yaml"])
    run(["sam", "deploy", "--stack-name", a.stack, "--region", a.region, "--resolve-s3",
         "--capabilities", "CAPABILITY_IAM", "--no-confirm-changeset", "--no-fail-on-empty-changeset",
         "--parameter-overrides", f"BedrockModelId={model}",
         f"UseTextract={'false' if getattr(a, 'no_textract', False) else 'true'}"])
    out = stack_outputs(session(a.region), a.stack)
    if not out:
        sys.exit("Deploy finished but the stack has no outputs. Check the CloudFormation console.")
    (ROOT / "frontend" / "config.js").write_text(f'window.STAGEWISE_API = "{out["ApiUrl"]}";\n')
    s = save_state(region=a.region, stack=a.stack, model=model, api=out["ApiUrl"], bucket=out["DocsBucketName"],
                   table=out["TableName"], ingest_fn=out["IngestFunctionName"])
    say(f"API      {s['api']}", "ok")
    say(f"Bucket   {s['bucket']}", "ok")
    say(f"Table    {s['table']}", "ok")
    say("frontend/config.js now points at your API", "ok")
    return s


# ---------------------------------------------------------------- upload
def _need_stack() -> dict:
    s = load_state()
    if not s.get("bucket"):
        sys.exit("Nothing deployed yet. Run:  python scripts/aws_setup.py deploy")
    return s


def upload(sess, s: dict, kind: str, path: Path, key_name: str | None = None) -> str:
    prefix = "schedule/" if kind == "schedule" else "orders/"
    key = prefix + (key_name or path.name)
    sess.client("s3").upload_file(str(path), s["bucket"], key)
    say(f"uploaded s3://{s['bucket']}/{key}", "ok")
    return key


def wait_for_processed(sess, s: dict, doc_id: str, timeout: int = 420) -> dict | None:
    s3 = sess.client("s3")
    key = f"processed/{doc_id}.extracted.json"
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            body = s3.get_object(Bucket=s["bucket"], Key=key)["Body"].read()
            return json.loads(body)
        except ClientError:
            print(f"      waiting for the ingest Lambda... {int(time.time() - t0)}s", end="\r", flush=True)
            time.sleep(5)
    print()
    return None


def doc_id_for(name: str) -> str:
    sys.path.insert(0, str(ROOT / "backend" / "src"))
    from stagewise.pipeline import doc_id_from_key
    return doc_id_from_key(name)


def summarise(extracted: dict) -> None:
    bad = extracted.get("document_stats", {}).get("unreadable_pages")
    if bad:
        say(f"pages {bad} are scans with no text and Textract isn't available, so they were skipped", "bad")
    if extracted["kind"] == "schedule":
        r = extracted["report"]
        say(f"{r['rules_after_dedupe']} rules read; verification {r['verification']}", "ok")
        for rule in extracted["rules"]:
            if rule["verification"]["status"] == "unverified":
                say(f"rejected {rule['rule_id']}: {'; '.join(rule['verification']['notes'])}")
    else:
        o = extracted["order"]
        acts = ", ".join(f"{x['type']} Stage {x['stage']} ({x['verification'].get('status')})" for x in o["actions"])
        say(f"order dated {o.get('issued_on')} {o.get('issued_time') or ''}: {acts}", "ok")


def cmd_upload(a) -> None:
    s = _need_stack()
    sess = session(s["region"])
    path = Path(a.file)
    if not path.exists():
        sys.exit(f"No such file: {path}")
    say(f"Sending {path.name} through the pipeline", "step")
    upload(sess, s, a.kind, path)
    extracted = wait_for_processed(sess, s, doc_id_for(path.name))
    if extracted:
        summarise(extracted)
    else:
        say("No result yet. Check the logs:  aws logs tail /aws/lambda/" + s["ingest_fn"] + " --since 10m", "bad")


# ---------------------------------------------------------------- smoke test
SMOKE_SCHEDULE = "smoke-test-schedule.txt"
SMOKE_ORDER = "smoke-test-order.txt"


def cmd_smoke(a) -> bool:
    s = _need_stack()
    sess = session(s["region"])
    say("End-to-end test with synthetic documents (real Bedrock, real Lambda)", "step")
    fix = ROOT / "tests" / "fixtures"
    table = sess.resource("dynamodb").Table(s["table"])
    previous_active = table.get_item(Key={"pk": "RULESET", "sk": "ACTIVE"}).get("Item")
    try:
        return _smoke(sess, s, fix)
    finally:
        say("Removing the synthetic test data so it never mixes with real orders", "step")
        _cleanup_smoke(sess, s, previous_active)


def _smoke(sess, s: dict, fix: Path) -> bool:
    upload(sess, s, "schedule", fix / "synthetic_schedule.txt", SMOKE_SCHEDULE)
    sched = wait_for_processed(sess, s, doc_id_for(SMOKE_SCHEDULE))
    if not sched:
        say("The schedule didn't come back. Check the ingest Lambda logs.", "bad")
        return False
    summarise(sched)
    upload(sess, s, "order", fix / "synthetic_order_invoke3.txt", SMOKE_ORDER)
    order = wait_for_processed(sess, s, doc_id_for(SMOKE_ORDER))
    if not order:
        say("The order didn't come back. Check the ingest Lambda logs.", "bad")
        return False
    summarise(order)

    b = http_get_json(f"{s['api']}/briefing?family=priya&date=2026-12-19")
    say(f"API answered: {b['grap']['stage_name']} for {b['area']}. \"{b['headline']}\"", "ok")
    for sec in b["sections"]:
        for it in sec["items"]:
            say(f"{it['who']}: {it['tag']}")
    passed = b["grap"]["stage"] == 3
    say("Smoke test passed" if passed else "The API answered, but the stage isn't III. Read the order extraction above.", "ok" if passed else "bad")
    return passed


def _cleanup_smoke(sess, s: dict, previous_active=None) -> None:
    s3 = sess.client("s3")
    table = sess.resource("dynamodb").Table(s["table"])
    sched_id, order_id = doc_id_for(SMOKE_SCHEDULE), doc_id_for(SMOKE_ORDER)
    for key in (f"schedule/{SMOKE_SCHEDULE}", f"orders/{SMOKE_ORDER}",
                f"processed/{sched_id}.extracted.json", f"processed/{sched_id}.text.json",
                f"processed/{order_id}.extracted.json", f"processed/{order_id}.text.json"):
        s3.delete_object(Bucket=s["bucket"], Key=key)
    from boto3.dynamodb.conditions import Key
    for item in table.query(KeyConditionExpression=Key("pk").eq("ORDER"))["Items"]:
        if item["sk"].endswith("#" + order_id):
            table.delete_item(Key={"pk": "ORDER", "sk": item["sk"]})
    table.delete_item(Key={"pk": "RULESET", "sk": sched_id})
    active = table.get_item(Key={"pk": "RULESET", "sk": "ACTIVE"}).get("Item")
    if active and json.loads(active["body"]).get("doc_id") == sched_id:
        if previous_active:
            table.put_item(Item=previous_active)  # put the real schedule back
        else:
            table.delete_item(Key={"pk": "RULESET", "sk": "ACTIVE"})
    say("Synthetic data removed." + ("" if previous_active else " Upload the real GRAP schedule next."), "ok")


# ---------------------------------------------------------------- frontend (Amplify)
def cmd_frontend(a) -> str:
    s = load_state()
    region = s.get("region", a.region)
    sess = session(region)
    amp = sess.client("amplify")
    say("Publishing the web app on AWS Amplify Hosting", "step")
    if not s.get("api"):
        say("No API deployed yet; the app will run on sample data. Run 'deploy' first for real data.", "bad")

    app_id = s.get("amplify_app_id")
    if app_id:
        try:
            amp.get_app(appId=app_id)
        except ClientError:
            app_id = None
    if not app_id:  # e.g. a fresh CI runner: reuse the app by name instead of creating a second one
        for app in amp.list_apps(maxResults=100).get("apps", []):
            if app["name"] == a.stack:
                app_id = app["appId"]
                break
    if not app_id:
        app_id = amp.create_app(name=a.stack, platform="WEB")["app"]["appId"]
        say(f"created Amplify app {app_id}", "ok")
    try:
        amp.get_branch(appId=app_id, branchName="main")
    except ClientError:
        amp.create_branch(appId=app_id, branchName="main", stage="PRODUCTION")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in (ROOT / "frontend").rglob("*"):
            if f.is_file() and not f.name.startswith("."):
                z.write(f, f.relative_to(ROOT / "frontend").as_posix())
    dep = amp.create_deployment(appId=app_id, branchName="main")
    req = urllib.request.Request(dep["zipUploadUrl"], data=buf.getvalue(), method="PUT")
    urllib.request.urlopen(req, timeout=120).read()
    job = amp.start_deployment(appId=app_id, branchName="main", jobId=dep["jobId"])["jobSummary"]["jobId"]

    for _ in range(60):
        status = amp.get_job(appId=app_id, branchName="main", jobId=job)["job"]["summary"]["status"]
        if status in ("SUCCEED", "FAILED", "CANCELLED"):
            break
        time.sleep(3)
    url = f"https://main.{app_id}.amplifyapp.com"
    save_state(amplify_app_id=app_id, app_url=url)
    say(f"Amplify deployment {status.lower()}: {url}", "ok" if status == "SUCCEED" else "bad")
    return url


# ---------------------------------------------------------------- status
def cmd_status(a) -> None:
    s = load_state()
    if not s.get("bucket"):
        say("Nothing deployed yet.")
        return
    sess = session(s["region"])
    say("StageWise on AWS", "step")
    for k in ("region", "stack", "model", "api", "bucket", "table", "app_url"):
        if s.get(k):
            say(f"{k:8} {s[k]}")
    try:
        st = http_get_json(f"{s['api']}/state")
        say(f"Stages now: {st['stages_now']}", "ok")
        rs = st.get("ruleset")
        say(f"Schedule: {rs['doc_id']} ({rs['report']['rules_after_dedupe']} rules)" if rs else "Schedule: none yet", "ok" if rs else "bad")
        say(f"Orders ingested: {st['orders_ingested']}", "ok")
        acc = (st.get("accuracy") or {}).get("headline")
        say(f"Accuracy: {acc['rules_exactly_right']}/{acc['rules_total']} rules" if acc else "Accuracy: not pushed yet (python eval/run_eval.py --push-table " + s["table"] + ")")
    except Exception as e:
        say(f"API didn't answer: {e}", "bad")
    keys = sess.client("s3").list_objects_v2(Bucket=s["bucket"]).get("Contents", [])
    say(f"Files in bucket: {len(keys)}")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Deploy StageWise to AWS")
    ap.add_argument("command", choices=["check", "deploy", "smoke", "frontend", "upload", "status", "all"])
    ap.add_argument("kind", nargs="?", choices=["schedule", "order"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--region", default=(os.environ.get("AWS_REGION") or load_state().get("region")
                                          or boto3.Session().region_name or "ap-south-1"),
                    help="defaults to the region you chose in 'aws configure'")
    ap.add_argument("--no-textract", action="store_true",
                    help="deploy without Textract (free-plan accounts; fine for digital PDFs)")
    ap.add_argument("--stack", default=load_state().get("stack", "stagewise"))
    ap.add_argument("--model", default=os.environ.get("BEDROCK_MODEL_ID"))
    a = ap.parse_args()

    if a.command == "upload":
        if not (a.kind and a.file):
            sys.exit("Usage: python scripts/aws_setup.py upload schedule|order <file.pdf>")
        cmd_upload(a)
    elif a.command == "check":
        sys.exit(0 if cmd_check(a) else 1)
    elif a.command == "deploy":
        cmd_deploy(a)
    elif a.command == "smoke":
        sys.exit(0 if cmd_smoke(a) else 1)
    elif a.command == "frontend":
        cmd_frontend(a)
    elif a.command == "status":
        cmd_status(a)
    elif a.command == "all":
        if not cmd_check(a):
            sys.exit("\nFix the [!!] items above, then run 'all' again.")
        cmd_deploy(a)
        cmd_smoke(a)
        url = cmd_frontend(a)
        say("Done", "step")
        say(f"Open {url}")
        say("Next: python scripts/aws_setup.py upload schedule data/grap_schedule.pdf")


if __name__ == "__main__":
    main()
