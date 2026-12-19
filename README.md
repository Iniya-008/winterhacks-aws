# StageWise

[![CI](https://github.com/rubinisk/stagewise/actions/workflows/ci.yml/badge.svg)](https://github.com/rubinisk/stagewise/actions/workflows/ci.yml)

**A new smog order drops at night. StageWise tells each family what changes tomorrow, with the exact line of the order that says so.**

Built for AWS Winter Hacks 2026 (WeMakeDevs x AWS Builder Center). Theme: make winter easier for someone.

![StageWise, dark theme](docs/screenshot-desktop.png)
![StageWise, light theme](docs/screenshot-desktop-light.png)

*Screenshots use the synthetic test document in `tests/fixtures`, not a real CAQM order. Replace them once real orders are ingested.*

> Demo video: `<link>` · Live app: `<https://main.APPID.amplifyapp.com>` · Team: `<names>`

---

## The person and the moment

Priya lives in Gurugram with two children, one in Class III and one in Class VII. She drives a BS-IV diesel SUV and works at a private firm.

It is 9 PM in December. The Commission for Air Quality Management (CAQM) has just put a new stage of GRAP (the Graded Response Action Plan for Delhi-NCR air pollution) in force. The news says "Stage III invoked". Priya needs three answers before she sleeps:

1. Is school on tomorrow, for each child?
2. Can she drive her car?
3. Does she go to the office?

The order itself doesn't answer these. It says which stage is in force and points to a schedule of dozens of actions written for government agencies. Some actions are mandatory; others say a state government "may" decide. News summaries blur the two. WhatsApp forwards make it worse.

## What StageWise does

Pick a family, and StageWise shows, for the next morning:

- **One answer per child, car and job**: *Changes*, *Not decided yet*, or *No change*.
- **The exact line** of the GRAP schedule or order behind each answer, shown word for word on a paper slip, with page and line numbers.
- **What we couldn't check**: for example, whether the Haryana government has issued its own work-from-home notice.

For Priya at Stage III: Class III goes hybrid (required), Class VII has no GRAP change, the BS-IV diesel car is restricted (required), and work from home is *not decided yet*, because the schedule leaves that to the Haryana government.

That last answer is the point. **StageWise never turns a "may" into a "will".**

## The model reads. Code decides.

| Step | Who does it | Why |
|---|---|---|
| Turn the PDF into numbered lines | pypdf, or **Amazon Textract** for scanned pages | Every line gets a page and line number the model can cite |
| Read the schedule and the order into JSON | **Amazon Bedrock** (Converse API, forced tool call, temperature 0) | Reading messy legal text is what models are good at |
| Check every quote exists in the document | Code (`verify.py`) | A rule whose quote can't be found is rejected, never used |
| Downgrade "required" to "not decided yet" when the quote says "may" | Code | Overstating a rule hurts families more than understating it |
| Work out which stage is in force, and what applies to each child, car and job | Code (`engine.py`), no model calls | Deterministic, testable, same answer every time |
| Write the sentence the family reads | Templates (`messages.py`) | Wording can't claim more than the rule says |

Two documents, not one:

- **The GRAP schedule** (the rulebook) is read once. Each action becomes a rule with stage, clause, category, obligation and a verified quote.
- **Each new order** is read when it drops. StageWise extracts only what the order does: invoke a stage, revoke a stage, or relax specific clauses (for example, the Supreme Court-directed relaxation of the school clauses).

## Architecture

```mermaid
flowchart LR
  subgraph Ingest["Ingest (when an order drops)"]
    U[Upload PDF] --> S3[(Amazon S3<br/>schedule/ and orders/)]
    S3 -- ObjectCreated --> IL[AWS Lambda<br/>ingest]
    IL -- scanned pages --> TX[Amazon Textract]
    IL -- numbered text --> BR[Amazon Bedrock<br/>Converse + tool schema]
    BR -- JSON --> IL
    IL -- verify quotes in code --> IL
    IL --> DDB[(Amazon DynamoDB<br/>rules, orders, eval)]
    IL --> S3P[(S3 processed/<br/>audit trail)]
  end
  subgraph Serve["Serve (when a family asks)"]
    W[Web app<br/>AWS Amplify Hosting] --> AG[Amazon API Gateway<br/>HTTP API]
    AG --> LA[AWS Lambda<br/>api: rules engine, no model]
    LA --> DDB
  end
```

Text version for drawing the diagram: the upload goes to an S3 bucket; an S3 event triggers the ingest Lambda; the Lambda extracts text (Textract only for scanned pages), calls Bedrock with a JSON tool schema, verifies every quote in code, and writes rules and orders to DynamoDB plus an audit copy to S3. The web app on Amplify calls API Gateway, which calls the API Lambda; that Lambda runs the deterministic engine over DynamoDB data. No model is called when a family asks.

Infrastructure is one AWS SAM template (`template.yaml`), deployed with the SAM CLI from a laptop (`scripts/aws_setup.py`) or from GitHub Actions using short-lived OIDC credentials (`.github/workflows/deploy.yml`, `infra/github-oidc.yaml`). Every push runs the test suite in CI.

## AWS services and why each is there

| Service | Role | Cost notes (check the pricing pages for your account and region) |
|---|---|---|
| Amazon Bedrock | Reads the schedule and orders into structured JSON | Pay per token. A full schedule run is a few model calls; an order is one call. Every call's token usage is logged in the extraction JSON. |
| AWS Lambda | Ingest pipeline and the API | Well inside typical free-tier request volumes for a hackathon |
| Amazon API Gateway (HTTP API) | Public GET endpoints with CORS and throttling | Same |
| Amazon S3 | Raw PDFs in, extracted JSON out (versioned audit trail) | Kilobytes to megabytes |
| Amazon DynamoDB | Rules, orders and accuracy results (on-demand, single table) | Tiny |
| Amazon Textract | Only for pages with no text layer (scans) | Per page, and only when needed; most CAQM orders are digital PDFs |
| AWS Amplify Hosting | Serves the web app | Static files, no build step |
| AWS SAM CLI (open source) | Infrastructure as code and deploys | Free |
| AWS X-Ray, CloudWatch Logs | Tracing and logs, 14-day retention | Small |

## Accuracy

> **Fill this from `eval/results.json` after running `python eval/run_eval.py`. Do not round up.**

Tested on the current GRAP schedule and `<N>` real past CAQM orders, labelled by hand from the PDFs by a team member who did not see the model's output.

| What we measured | Result |
|---|---|
| Schedule rules read exactly right (stage, clause, category, obligation and details all correct) | `<x> of <y>` |
| Quotes found word for word in the document | `<rate>` |
| Rules where the model overstated a "may" as "required" (after code's check) | `<n>` |
| Orders read exactly right (date, and every invoke/revoke/relax action) | `<x> of <n>` |

What "exactly right" means is defined in `backend/src/stagewise/eval_score.py`. The gold labels are in `eval/gold/`.

## Limitations (what we could not do in 4 days)

- StageWise reads CAQM orders only. State governments and school boards issue their own notices; we flag those as "not decided yet" instead of reading them.
- Three sample families and no login. Profiles are not stored.
- The vehicle answer depends on the emission norm in the profile. If a family gets that wrong, the answer is wrong.
- English only.
- Tested on `<N>` past orders. That is a small sample.
- Orders are uploaded by hand. We did not build automatic polling of the CAQM website.

## Future work

- Poll the CAQM orders page and ingest new orders automatically; send a push or SMS (Amazon SNS) at 9 PM.
- Read Delhi Directorate of Education and Haryana district orders, so "not decided yet" can become a confirmed answer.
- Hindi output (the engine is template-based, so this is a translation of `messages.py`, not a model change).
- Let families save their own profile (Amazon Cognito).

## Run it

Everything below assumes Python 3.12 and, for deploying, the AWS CLI and SAM CLI.

```bash
# 1. Offline, no AWS: the web app on synthetic sample data
python scripts/local_server.py --sample          # http://localhost:8000

# 2. Tests
pip install -r requirements-dev.txt
pytest -q

# 3. First hour: can this account call Bedrock, and which model?
python scripts/bedrock_check.py --region ap-south-1

# 4. Extract real documents on your laptop (needs AWS credentials)
export BEDROCK_MODEL_ID=<from step 3>
python scripts/ingest_local.py schedule data/grap_schedule.pdf
python scripts/ingest_local.py order data/orders/*.pdf
python eval/run_eval.py
python scripts/local_server.py                   # the web app on your real extractions

# 5. Deploy to AWS (full guide: docs/AWS_SETUP.md)
python scripts/aws_setup.py all                  # check, deploy, smoke test, Amplify
python scripts/aws_setup.py upload schedule data/grap_schedule.pdf
python scripts/aws_setup.py upload order data/orders/<order>.pdf
python scripts/aws_setup.py status
```

## Repo map

```
template.yaml                     AWS SAM: S3, DynamoDB, 2 Lambdas, HTTP API
backend/src/handlers/             ingest.py (S3 event), api.py (HTTP API)
backend/src/stagewise/
  doctext.py                      PDF -> numbered lines (pypdf, Textract fallback)
  extractor.py                    Bedrock Converse with a forced tool call
  verify.py                       quote and schema checks: code checks the model
  engine.py                       which stage is in force, what applies to whom
  messages.py                     plain-language templates
  eval_score.py                   accuracy scoring against gold labels
  resources/prompts/              the two extraction prompts
  resources/schemas/              JSON schemas for rules and orders
  resources/families.json         the three sample families
frontend/                         static web app (no build step)
eval/                             gold labels, scoring script, labelling guide
scripts/                          aws_setup.py (deploy, upload, smoke test), local server, Bedrock check
tests/                            pytest suite on synthetic documents and fake AWS (moto)
infra/github-oidc.yaml            lets GitHub Actions deploy without stored AWS keys
.github/workflows/                CI on every push; manual deploy to AWS
docs/                             build plan, demo script, submission checklist
```

## Team

| Name | Role |
|---|---|
| `<name>` | Frontend |
| `<name>` | Backend and AWS |
| `<name>` | AI extraction and evaluation |
| `<name>` | Demo and docs |

StageWise is not legal advice. Always check the official order.
