> **Not used for our hackathon submission.** We chose a zero-spend local route (see the README's Honest status). This guide is the plan for deploying later. Running these steps creates resources in your AWS account and can cost money.

# Putting StageWise on AWS

The AWS parts are already written: `template.yaml` describes every resource, and `scripts/aws_setup.py` deploys and tests them. You only need an AWS account and about 30 minutes. Do this on the laptop of the person doing backend and AWS.

What gets created in your account:

| Service | What it does in StageWise |
|---|---|
| Amazon S3 | Holds the PDFs you upload and the extracted JSON (audit trail) |
| AWS Lambda: ingest | Runs when a PDF lands in S3: text, then Bedrock, then code checks |
| Amazon Textract | Reads scanned pages only |
| Amazon Bedrock | Reads the schedule and orders into rules |
| Amazon DynamoDB | Stores rules, orders and accuracy results |
| AWS Lambda: api + Amazon API Gateway | Serves family answers to the web app; no model involved |
| AWS Amplify Hosting | Serves the web app |

## 0. Which account? (read this first)

- **AWS Builder ID** (what you used for Builder Center and student verification) is **not** an AWS account. It can't run Lambda or Bedrock.
- You need an **AWS account**: sign up at aws.amazon.com with an email, phone and a debit or credit card for verification. New accounts get free credits.
- At sign-up AWS may offer a quick sign-up ("new") and an advanced one:
  - **Quick sign-up, free plan**: your region is fixed by country. For India it is **Asia Pacific (Sydney), `ap-southeast-2`**. Textract needs the Paid plan, so deploy with `--no-textract` (most CAQM orders are digital PDFs and don't need it).
  - **Advanced sign-up**, or upgrading to the Paid plan: any region (use `ap-south-1`, Mumbai) and every service, including Textract. Charges beyond your credits are billed to your card, so set the budget alert in step 4.
- Check the hackathon page or Discord for AWS credit codes before you start.

Find your account's region: AWS console > **AWS Settings** > Project > Additional info > Region. Use that region everywhere below.

## 1. AWS account login for the project

Use an account you control. Don't use the root user for day-to-day work:

1. Sign in to the AWS console as root once.
2. Go to **IAM > Users > Create user**, name it `stagewise-dev`, attach the **AdministratorAccess** policy. (Fine for a 3-day hackathon account; delete the user afterwards.)
3. Open the user > **Security credentials > Create access key > Command Line Interface**. Keep the two values on screen for step 3.

Never put these keys in the repo, a screenshot, a chat or the video.

## 2. Install the tools (once)

| Tool | Windows | Mac | Linux |
|---|---|---|---|
| Python 3.12 | python.org installer, tick "Add to PATH" | `brew install python@3.12` | your package manager |
| AWS CLI v2 | MSI installer from the AWS CLI docs | `brew install awscli` | AWS CLI v2 zip installer |
| AWS SAM CLI | MSI installer from the SAM CLI docs | `brew install aws-sam-cli` | SAM CLI zip installer |

Then, in the repo folder:

```bash
pip install -r requirements-dev.txt
```

Check: `aws --version` and `sam --version` both print a version.

## 3. Sign in from your terminal

```bash
aws configure
```

Paste the access key ID and secret from step 1. Region: your account's region from step 0 (`ap-southeast-2` for a quick-sign-up free-plan account in India, otherwise `ap-south-1`). Output format: `json`. The scripts use this region automatically.

## 4. Set a budget alert (2 minutes, do it)

Console > **Billing and Cost Management > Budgets > Create budget > Use a template > Zero spend budget** (or a monthly budget of a few dollars), with your email. You'll get an email the moment anything costs money.

## 5. Deploy everything

```bash
python scripts/aws_setup.py all
```

On a free-plan account, use `python scripts/aws_setup.py all --no-textract` instead.

This runs four steps and stops at the first problem, telling you what to fix:

1. **check**: tools installed, signed in, and one tiny Bedrock call to find a model your account can use. If it fails on Bedrock, open the **Amazon Bedrock console** in your region, open the model catalog and try a model in the playground (some providers ask for a short use-case form first), then run `all` again. If it says Bedrock isn't allowed for the account at all, open a free "Account and billing" case in AWS Support.
2. **deploy**: `sam build` and `sam deploy`, then writes your API address into `frontend/config.js`.
3. **smoke**: uploads the synthetic test documents, waits for the ingest Lambda, calls your API for Priya and checks Stage III comes back. It then deletes the synthetic data so it never mixes with real orders.
4. **frontend**: publishes the web app on Amplify and prints its address, like `https://main.d1abc2def3.amplifyapp.com`.

The details are saved in `.stagewise.json` (git-ignored).

## 6. Feed it the real documents

```bash
python scripts/aws_setup.py upload schedule data/grap_schedule.pdf
python scripts/aws_setup.py upload order data/orders/2025-11-11_invoke_stage3.pdf
python scripts/aws_setup.py status
```

Each upload waits for the result and prints what was read, including any rule that code rejected because its quote wasn't in the PDF.

After the accuracy run (see `eval/README.md`), put the numbers in the app's footer:

```bash
python eval/run_eval.py --push-table <table name from status>
```

## 7. When you change something

| You changed | Run |
|---|---|
| Backend code, prompts, `template.yaml` | `python scripts/aws_setup.py deploy`, then upload the documents again |
| Anything in `frontend/` | `python scripts/aws_setup.py frontend` |

## 8. Optional: deploy from GitHub (no AWS keys in GitHub)

The repo has two workflows:

- **CI** (`.github/workflows/ci.yml`) runs on every push: all tests, a lint of the AWS templates, and a JavaScript check. It needs no AWS account.
- **Deploy to AWS** (`.github/workflows/deploy.yml`) is started by hand from the Actions tab. It signs in to AWS with GitHub's OpenID Connect, so no access keys are stored in GitHub.

One-time setup for the deploy workflow:

1. Let GitHub assume a role in your account :
   ```bash
   aws cloudformation deploy --template-file infra/github-oidc.yaml --stack-name stagewise-github \
     --capabilities CAPABILITY_IAM --parameter-overrides GitHubOwner=rubinisk RepoName=stagewise
   aws cloudformation describe-stacks --stack-name stagewise-github \
     --query "Stacks[0].Outputs[0].OutputValue" --output text
   ```
   If the first command fails because the GitHub provider already exists, add `CreateOidcProvider=false` to the overrides.
2. On GitHub: **Settings > Environments > New environment** named `production`.
3. In that environment, add the secret `AWS_DEPLOY_ROLE_ARN` (the ARN printed above) and the variables `BEDROCK_MODEL_ID` (from `aws_setup.py check`) and `AWS_REGION` (`ap-south-1`).
4. **Actions > Deploy to AWS > Run workflow.** The run summary shows the live web app address.

Only the `production` environment of your one repo can use the role. Delete the `stagewise-github` stack after judging.

## If something goes wrong

| Symptom | Fix |
|---|---|
| `sam build` fails on dependencies | `sam build --use-container` (needs Docker), or make sure Python 3.12 is on PATH |
| Upload never finishes | `aws logs tail /aws/lambda/<ingest function from status> --since 15m` shows the error |
| `AccessDeniedException` from Bedrock in the logs | The model isn't enabled in this region, or the model ID changed. Re-run `check`, then `deploy` |
| Web app says "Sample data" | `frontend/config.js` is empty. Run `deploy`, then `frontend` |
| API returns 503 "no GRAP schedule" | Upload the schedule first |

## After judging: shut it down

1. Console > S3 > your `stagewise-docs-...` bucket > **Empty** (the bucket keeps versions, so empty it from the console).
2. `sam delete --stack-name stagewise --region <your region>`
3. Console > Amplify > the `stagewise` app > **Delete app**.
4. IAM > Users > `stagewise-dev` > delete the access key and the user.
5. If you set up GitHub deploys: `aws cloudformation delete-stack --stack-name stagewise-github`.
