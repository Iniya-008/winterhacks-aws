# Demo video script: 2 minutes 50 seconds

Judges only see this. Every scene answers one of: who it's for, what it does, where AWS fits.

Recording tips: phone-sized browser window (400 px wide) for the app; 1080p screen recording; one voice, calm and slow; no music under speech. Use the **real** schedule and a **real** past order. Never show the sample-data banner.

| # | Time | On screen | Voiceover (word for word) |
|---|---|---|---|
| 1 | 0:00–0:15 | A phone at night. A news alert: "GRAP Stage III invoked in Delhi-NCR." Then a WhatsApp group with three contradicting forwards. | "It's nine at night in Gurugram. A new smog order has just dropped. Priya has two kids, a diesel car and an office job, and she has three questions before she sleeps." |
| 2 | 0:15–0:25 | Three lines appear: *Is school on? Can I drive? Do I go in to work?* | "Is school on tomorrow? Can I drive? Do I go to work? The order doesn't say. It points to a schedule of dozens of actions written for government agencies." |
| 3 | 0:25–0:35 | Title: **StageWise**. Subtitle: the one-line pitch. | "StageWise tells each family what changes tomorrow, with the exact line of the order that says so." |
| 4 | 0:35–0:55 | The real order PDF is dragged into the S3 console under `orders/`. Cut to CloudWatch logs scrolling: "ingesting ...", "done ... invoke S3 verified". | "When an order drops, it lands in Amazon S3. A Lambda function reads it. Amazon Textract handles scanned pages, and Amazon Bedrock turns the legal text into structured rules." |
| 5 | 0:55–1:30 | The web app. Select **Priya's family**. Slowly scroll: stage bar on III, the headline, School: Class III *Changes*, Class VII *No change*. Tap **Show the line that says so**. The paper slip opens with the highlighted quote. | "Priya picks her family. Class Three goes hybrid, and here's the exact line of the schedule that requires it: page two, clause eleven. Class Seven: no change at this stage. Every answer shows its source, word for word." |
| 6 | 1:30–1:50 | Car: *Changes*, "Don't drive the diesel SUV." Work: *Not decided yet*. Open "What we couldn't check". | "Her BS-IV diesel car is restricted. Work from home? The schedule says the Haryana government *may* decide. So StageWise says exactly that: not decided yet. It never turns a 'may' into a 'will'." |
| 7 | 1:50–2:15 | Rulebook tab. Show the counts. Scroll to a crossed-out rule or a "downgraded" note (use one from your real run if there is one; otherwise show the verified list). | "Here's how we keep it honest. The model reads. Code decides. Code searches the document for every quote the model returns. If a quote isn't there, the rule is thrown out and never used." |
| 8 | 2:15–2:35 | Terminal: `python eval/run_eval.py` output. Then the README accuracy table. | "We tested it on the real GRAP schedule and `<N>` past orders, labelled by hand. It read `<x>` of `<y>` rules exactly right. We publish what we couldn't verify too." |
| 9 | 2:35–2:50 | The architecture diagram from the README, each box lighting up in order: S3, Lambda, Textract, Bedrock, DynamoDB, API Gateway, Amplify. End on the app with Priya's answer. | "S3, Lambda, Textract, Bedrock, DynamoDB, API Gateway and Amplify, deployed with the SAM CLI. Priya gets her answer in ten seconds, and the line that proves it. That's StageWise." |

Total spoken words: about 330, which fits 2:50 at a calm pace. Time each scene with a stopwatch while reading aloud before recording.

Fill in `<N>`, `<x>` and `<y>` from `eval/results.json` only.
