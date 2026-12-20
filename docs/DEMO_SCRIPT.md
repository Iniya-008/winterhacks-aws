# Demo video script: 2 minutes 50 seconds (local demo)

**Easiest option:** press **Play the 1-minute guided demo** and record the screen while it runs, reading the voiceover below over it (the demo's captions follow the same order). Steps 1 to 8 below match its steps. Add the title (scene 1) and the architecture (scene 9) in editing.

Record the app running locally: `python scripts/local_server.py --sample`, open http://localhost:8000, browser window about 1366 × 900, dark theme. Use Chrome so voice works. Keep the "Sample data" banner visible: it's honest, and the voiceover mentions it.

| # | Time | On screen | Voiceover (word for word) |
|---|---|---|---|
| 1 | 0:00–0:15 | Title card: **StageWise: Tomorrow's air, explained today.** | "It's nine at night in Gurugram. A new smog order has just dropped. Priya has two kids, a diesel car and an office job, and three questions before she sleeps." |
| 2 | 0:15–0:25 | The app. Pick **Priya's family**. Press **‹** to Friday 18 Dec: everything green. | "Here's Friday, before the order. No stage in force, nothing changes. This demo uses a synthetic test order, clearly marked as sample data." |
| 3 | 0:25–0:50 | Press **›** to Saturday 19 Dec. The stage bar fills to III; three answers turn amber. | "Saturday: Stage Three. Class Three goes hybrid. Class Seven doesn't change. The diesel car is restricted. Work from home? The order says the Haryana government *may* decide, so StageWise says exactly that: not decided yet." |
| 4 | 0:50–1:15 | **What changed since Friday** → open *Why: see the order and the rule*. The paper slips unroll and the highlighter sweeps. | "Every change names the order that caused it, and shows the exact words from that order and from the GRAP schedule, with page and line." |
| 5 | 1:15–1:45 | **Trust Loop**: tap **Verify**. Point at "1 rejected" and the downgraded claim. | "Here's how we keep it honest. The model reads. Code decides. Code searched the document for every quote. One rule the model returned isn't in the document, so it's thrown out. Another said 'required' where the text says 'may', so code downgraded it." |
| 6 | 1:45–2:05 | Press **Listen**; the rows highlight as it reads. Press **Stop** halfway. | "Priya can just listen, and stop it any time." |
| 7 | 2:05–2:25 | Click the mic, say "Can I drive?" Then **Show where this comes from**. | "Or ask. The answer repeats what code already decided, so it can't make anything up, and one tap shows the source." |
| 8 | 2:25–2:35 | Press **›** to Sunday 20 Dec. Aarav's answer becomes *Relaxed*, citing the relaxation order. | "And when a later order relaxes a rule, StageWise shows that too, with its source." |
| 9 | 2:35–2:50 | The architecture diagram from the README. | "It runs locally today with zero cloud spend. The same code is laid out for AWS with a SAM template: S3, Lambda, Bedrock, DynamoDB, API Gateway and Amplify. StageWise: tomorrow's air, explained today." |

Rehearse once with a stopwatch before recording. If the mic doesn't work in step 7, type the question instead; say "or type it" in the voiceover.

Don't claim it's deployed to AWS or give an accuracy number. Neither is true yet.
