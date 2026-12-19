# Build plan: Friday 18 Dec, 7 PM to Sunday 20 Dec, midnight IST

The code skeleton is done and tested. The remaining work is: real documents in, real accuracy numbers out, deployed on your AWS account, and a video that sells it.

Roles: **F** frontend, **B** backend and AWS, **A** AI extraction and evaluation, **D** demo and docs.

Hard rules:
- Everyone sleeps at least 6 hours on Friday night. A tired team ships bugs on Sunday.
- **Prompt freeze: Saturday 6 PM.** Feature freeze: Saturday 10 PM. After that, only bug fixes.
- **Submit by Sunday 6 PM**, not midnight. Submissions open at 8 AM Sunday; the six hours after 6 PM are buffer.

## Friday

| Time | F | B | A | D |
|---|---|---|---|---|
| 7–8 PM | Run `python scripts/local_server.py --sample`, read `frontend/`, own it | Follow `docs/AWS_SETUP.md` steps 1 to 4; **run `python scripts/aws_setup.py check`** | Download the current GRAP schedule and 5 to 8 past orders into `data/` (see `data/README.md`) | **Student verification on AWS Builder Center for all four of you.** Register the team. |
| 8–10 PM | Test on two real phones; fix anything that breaks on small screens | `python scripts/aws_setup.py all` (deploys, runs the end-to-end smoke test, publishes on Amplify) | `ingest_local.py schedule ...`; read every unverified rule; first prompt fixes | Start labelling the schedule into `eval/gold/` **from the PDF, without looking at model output** |
| 10 PM–12 | Rulebook view polish | `python scripts/aws_setup.py upload schedule data/grap_schedule.pdf`; compare with A's local output | Run the orders; check invoke / revoke / relax | Keep labelling |

If `aws_setup.py check` fails on Bedrock at 7:30 PM: B and A stop everything else and fix it (model access, region, credits). Everything depends on it.

## Saturday

| Time | F | B | A | D |
|---|---|---|---|---|
| 9 AM–1 PM | Copy review with D; check every verdict reads right for all 3 families | `python scripts/aws_setup.py frontend` after any UI change; test the live URL on phones | `python eval/run_eval.py`; fix the top mismatches in the prompts | Finish gold for schedule + orders |
| 2–6 PM | Accessibility pass: keyboard, contrast, screen reader on the slips | Cost check in Billing; set a budget alert; tidy logs | Eval run 2. **6 PM: freeze prompts**, final run, push results to DynamoDB | Fill README accuracy table from `eval/results.json`; write the storyboard |
| 6–10 PM | Record screen captures (see `DEMO_SCRIPT.md`) | Record the S3 upload / logs / DynamoDB shots | Record the eval terminal output | Record the voiceover |
| 10 PM | **Feature freeze.** | | | |

## Sunday

| Time | Everyone |
|---|---|
| 9 AM–1 PM | D edits the video (under 3:00). F and B test the live URL on a phone that has never opened it. A re-reads the README numbers against `eval/results.json`. |
| 1–4 PM | Watch the video together once, fix only what's wrong. Upload it (YouTube unlisted or as the form asks). |
| 4–6 PM | **Submit.** Go through `SUBMISSION_CHECKLIST.md` line by line. |
| After 6 PM | Nothing. You're done. |

## What we cut, and why

- User-uploaded PDFs: Priya doesn't upload legal PDFs at 9 PM; the pipeline does.
- SNS notifications: listed as future work.
- Login (Cognito): three sample families instead.
- State and school notices: shown as "not decided yet" with a note, not read.
