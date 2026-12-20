# StageWise

[![CI](https://github.com/Iniya-008/winterhacks-aws/actions/workflows/ci.yml/badge.svg)](https://github.com/Iniya-008/winterhacks-aws/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-3776ab)
![AWS SAM](https://img.shields.io/badge/AWS%20SAM-template-ff9900)
![Zero cloud spend](https://img.shields.io/badge/cloud%20spend-zero-2f7d4f)
![License](https://img.shields.io/badge/license-MIT-blue)

**Tomorrow's air, explained today.**

A new smog order drops at night. StageWise tells each family what changes tomorrow, with the exact line of the order that says so.

Built for AWS Winter Hacks 2026 (WeMakeDevs x AWS Builder Center). Theme: make winter easier for someone.

> Demo video: `<link>` · Team: Rubini S K, Iniya Srilekha B, Vishanth K, Sruthica Sathishkumar

> ### Judge this in 90 seconds
>
> 1. **Watch it play:** `pip install -r requirements-dev.txt`, then `python scripts/local_server.py --sample`. Open http://localhost:8000 in Chrome and press **Play the 1-minute guided demo**. Eight captioned steps run on their own; **Stop demo** or Esc interrupts at any point.
> 2. **Read it in a terminal instead:** `python scripts/judge.py` prints the night: what the extraction returned, the invented rule code rejected, the "may" it downgraded, Priya's answers before and after the order, and the exact line behind each change. No AWS account, no browser, no model call.
> 3. **Try to break the trust:** in the app, open the **Trust Loop** and tap **Verify**, or press **Share** and see that nothing leaves the page until you confirm the exact lines.
> 4. **Check the claims:** `pytest -q` (40 tests) and `node --test tests/js/ask.test.cjs` (12 tests) cover the rejected quotes, contradictory orders, unreadable dates, AI failure and speech interruption.

![StageWise, dark theme](docs/screenshot-desktop.png)

*Screenshots use the synthetic test documents in `tests/fixtures`, not a real CAQM order. The app shows a "Sample data" banner in this mode.*

---

## Honest status

| Part | Status |
|---|---|
| Rules engine, quote verification, change detection, Trust Loop, web app, voice briefing | **Implemented and running locally** |
| Bedrock extraction | **Simulated locally**: recorded model outputs replayed through the real verification code. The Bedrock adapter is written and unit-tested with a fake client, but no paid model was called. |
| S3, Lambda, DynamoDB, API Gateway, Amplify, Textract, CloudWatch | **Designed for AWS**: defined in `template.yaml` (AWS SAM), validated and built with the SAM CLI, and tested against simulated AWS (moto). |
| Deployed to AWS | **No.** We chose a zero-spend local route for the hackathon. Nothing is running in an AWS account. |
| Accuracy on real CAQM orders | **Not measured.** We have no hand-labelled real orders yet, so we report no accuracy figure. |

## The person and the moment

Priya lives in Gurugram with two children, one in Class III and one in Class VII. She drives a BS-IV diesel SUV and works at a private firm.

It is 9 PM in December. The Commission for Air Quality Management (CAQM) has just put a new stage of GRAP (the Graded Response Action Plan for Delhi-NCR air pollution) in force. Priya needs three answers before she sleeps: is school on for each child, can she drive, and does she go to the office?

The order doesn't answer these directly. It points to a schedule of dozens of actions written for government agencies. Some actions are mandatory; others say a state government "may" decide. News summaries and WhatsApp forwards blur the two.

## What StageWise does

- **Answer board:** one line per child, car and job: *Changes*, *Not decided yet*, or *No change*.
- **Exact source:** every answer opens the line of the GRAP schedule or order behind it, word for word, with page and line numbers.
- **What changed since yesterday:** each change names the order that caused it and links to both the order and the rule. A rule only stops applying when an order revokes or relaxes it; StageWise never treats a missing rule as withdrawn.
- **Trust Loop:** Source → Extract → Verify → Interpret → Personalise → Confirm, each step with its real status. Rejected claims are shown with the reason.
- **Voice briefing:** *Listen* reads the answers aloud and highlights each row; *Stop* or Esc interrupts it. Ask by voice (Chrome, Edge) or by typing. Answers repeat what code decided; no AI writes them.
- **What we couldn't check:** each answer lists what it doesn't know, such as whether the Haryana government has issued its own work-from-home notice.
- **Consent before sharing:** Share opens a preview of exactly what will be sent. Untick any family member's line to keep it private. Nothing leaves the page until you press Share or Copy, and sample data is always labelled as sample in the shared text.
- **Guided demo:** a captioned, interruptible walkthrough of the whole story, for judges and first-time visitors.

For Priya at Stage III: Class III goes hybrid (required), Class VII has no GRAP change, the BS-IV diesel car is restricted (required), and work from home is *not decided yet*, because the schedule leaves that to the Haryana government. **StageWise never turns a "may" into a "will".**

## The model reads. Code decides. Evidence earns trust.

| Step | Who does it | Why |
|---|---|---|
| Turn the PDF into numbered lines | pypdf (Textract for scanned pages, in the AWS design) | Every line gets a page and line number the model can cite |
| Read the schedule and the order into JSON | Amazon Bedrock (Converse API, forced tool call, temperature 0) | Reading messy legal text is what models are good at |
| Check every quote exists in the document | Code (`verify.py`) | A rule whose quote can't be found is rejected and never used |
| Downgrade "required" to "not decided yet" when the quote says "may" | Code | Overstating a rule hurts families more than understating it |
| Work out the stage, conflicts, and what applies to whom | Code (`engine.py`), no model calls | Deterministic, testable, same answer every time |
| Write the sentences | Templates (`messages.py`) | Wording can't claim more than the rule says |
| Answer questions | Topic matching over the engine's output (`frontend/ask.js`) | No free-text generation, so nothing can be invented |

**Safety rules enforced in code:**
- Unverified quotes, and order actions with unreadable dates, are ignored and reported.
- Two orders that take effect at the same moment but disagree are flagged, and the stricter stage is shown.
- If the extraction model fails, ingestion stops with an error. Nothing is invented in its place.
- Document text reaches the model only inside a delimited block with instructions to treat it as data. Even if a document tried to inject instructions, the model's output can only become rules whose quotes are found in the document, and the decisions are made by code.

## Architecture (AWS design)

```mermaid
flowchart LR
  subgraph Ingest["Ingest (when an order drops)"]
    U[Upload PDF] --> S3[(Amazon S3)]
    S3 -- ObjectCreated --> IL[AWS Lambda: ingest]
    IL -- scanned pages --> TX[Amazon Textract]
    IL -- numbered text --> BR[Amazon Bedrock]
    IL -- verify quotes in code --> IL
    IL --> DDB[(Amazon DynamoDB)]
  end
  subgraph Serve["Serve (when a family asks)"]
    W[Web app on AWS Amplify] --> AG[Amazon API Gateway]
    AG --> LA[AWS Lambda: api, no model]
    LA --> DDB
  end
  IL & LA --> CW[Amazon CloudWatch Logs]
```

**What runs locally instead:** `scripts/local_server.py` serves the same API handler (`handlers/api.py`) and the web app from your laptop, with an in-memory store in place of DynamoDB and recorded extractions in place of Bedrock. The code paths after extraction are the same ones the Lambda functions run.

### AWS service mapping

| Service | Role in the design | Local stand-in |
|---|---|---|
| AWS SAM CLI (open source) | Infrastructure as code: `template.yaml`, `sam validate`, `sam build` | Used for real |
| Amazon S3 | Stores uploaded PDFs and extracted JSON | Files in `tests/fixtures` and `out/` |
| AWS Lambda | `ingest` (S3 event) and `api` (HTTP) handlers | Same handler code, run by `local_server.py` and the tests |
| Amazon Bedrock | Reads documents into structured rules | Recorded outputs via `stagewise/fake.py` |
| Amazon Textract | Scanned pages only (paid plan) | Not used; the sample PDFs have text |
| Amazon DynamoDB | Rules, orders, evaluation results | `MemoryStore`; also tested against moto |
| Amazon API Gateway | Public GET endpoints | Python `http.server` |
| AWS Amplify Hosting | Serves the web app | Python `http.server` |
| Amazon CloudWatch | Logs, 14-day retention | Terminal output |

## Run it locally (no AWS account needed)

Requires Python 3.12 and, for the JavaScript tests, Node 18+.

```bash
pip install -r requirements-dev.txt
python scripts/local_server.py --sample      # open http://localhost:8000
```

Or open `frontend/index.html` through any static server (`cd frontend && python -m http.server`). It then reads `frontend/sample-data.json`.

## Demo in 3 minutes

The quickest way is **Play the 1-minute guided demo** in the app. To present it yourself:

1. Open the app and pick **Priya's family**.
2. Press **‹** to go to Friday 18 Dec: no stage, everything green.
3. Press **›** to go to Saturday 19 Dec: Stage III. Three answers change.
4. Open **What changed since Friday** → *Why: see the order and the rule*. The paper slips show the exact lines.
5. In the **Trust Loop**, tap **Verify**: 10 quotes found, 1 invented rule rejected, 1 "required" claim downgraded to "may".
6. Press **Listen**, then **Stop** halfway through.
7. Ask "Can I drive?" by voice or text → **Show where this comes from**.
8. Press **›** to go to Sunday 20 Dec: a relaxation order changes Aarav's school answer, and it cites that order.

The full script is in `docs/DEMO_SCRIPT.md`.

## Tests

```bash
pytest -q                          # 40 Python tests
node --test tests/js/ask.test.cjs  # 12 JavaScript tests
python scripts/judge.py            # the whole story in the terminal
```

They cover PDF extraction, schema validation, quote verification (found, relocated, invented), "may" downgrades, incomplete claims, stage replay, revocations, relaxations, contradictory orders, unreadable dates, change detection, AI service failure, missing documents, API errors, speech interruption, speech being unavailable, and sharing only the lines the person ticked. CI runs all of them on every push.

## Security and privacy

- **No accounts, no personal data stored.** The three families are fixed sample profiles. Questions you type are answered inside your browser and aren't sent to any server.
- **Consent before sharing.** Sharing always shows the exact text first, line by line, and needs an explicit press. Unticked lines are never included.
- **Voice** uses the browser's built-in speech features. In Chrome, speech recognition may be processed by the browser vendor's service.
- **Every string from a document or a model is HTML-escaped** before it reaches the page.
- **No secrets in the repo.** `scripts/aws_setup.py` and `.github/workflows/deploy.yml` would deploy to AWS **only** if someone runs them with their own AWS credentials. We didn't, and they aren't needed for the local demo.

## Limitations

- Not deployed to AWS. Bedrock extraction is simulated with recorded outputs.
- No accuracy figure: there are no hand-labelled real CAQM orders in `eval/gold/` yet.
- Reads CAQM orders only, not state government or school notices. Those appear as "not decided yet".
- Three fixed sample families; profiles can't be edited.
- English only. Voice input needs Chrome or Edge.

## Future work (AWS deployment plan)

1. `python scripts/aws_setup.py check` and `deploy` (see `docs/AWS_SETUP.md`) to run the same template on AWS, with a budget alert first.
2. Label 5 to 8 real CAQM orders in `eval/gold/` and publish the measured accuracy.
3. Poll the CAQM orders page and notify families at 9 PM (Amazon SNS).
4. Read Delhi Directorate of Education and Haryana notices so "not decided yet" can become a confirmed answer.
5. Hindi output (the wording comes from templates in `messages.py`).

## Repo map

```
template.yaml                     AWS SAM: S3, Lambda, DynamoDB, API Gateway (design)
backend/src/handlers/             ingest.py (S3 event), api.py (HTTP API)
backend/src/stagewise/
  doctext.py                      PDF -> numbered lines
  extractor.py                    Bedrock Converse with a forced tool call
  verify.py                       code checks every quote
  engine.py                       stage replay, conflicts, answers, Trust Loop, change detection
  messages.py                     plain-language templates
  resources/                      prompts, JSON schemas, sample families
frontend/                         web app; ask.js answers questions and handles speech
scripts/local_server.py           local API + web app
scripts/judge.py                  the whole story in the terminal, no AWS
scripts/build_sample.py           builds frontend/sample-data.json from the synthetic fixtures
eval/                             accuracy scoring and labelling guide (no real labels yet)
tests/                            Python tests; tests/js for the web app
docs/                             demo script, AWS setup guide, submission checklist
```

## Team

| Name | Role |
|---|---|
| S K Rubini | AI extraction and verification: Bedrock prompts, JSON schemas, quote checking, evaluation |
| Iniya Srilekha Balasubramaniam | Backend and AWS architecture: rules engine, change detection, Lambda handlers, SAM template, CI |
| Vishanth K | Frontend and UX: web app, Trust Loop, voice briefing, consent-first sharing, themes |
| Sruthica M S | Product, demo and docs: user story, guided demo, demo video, README and writeup |

## Inspiration

We studied two earlier hackathon projects for product ideas, not code: **Beacon** (a "judge this in 90 seconds" path, a scripted demo you can interrupt, safety rules enforced in code, honest labelling of what's simulated) and **Suraksha** (designing for one family, consent before anything is shared, evidence-only answers). StageWise's code is our own.

## How we built it

We used AI coding assistants (Claude) to help write code, tests and documentation, and we reviewed, ran and tested everything ourselves. The product idea, the decisions about what to build and what to leave out, and the choice to stay local and honest about it are ours.

StageWise is not legal advice. Always check the official order.
