# Measuring accuracy

The accuracy figure is only worth something if the answer key is honest. Follow these rules.

## Who labels

One person labels **from the PDF only**, without opening the model's output. In our team that is the demo and docs person, while the AI person runs extractions. If you label by correcting the model's output, you will agree with its mistakes.

## Gold file format

One file per document: `eval/gold/<doc_id>.gold.json`. The `doc_id` is the PDF file name, lower-cased, without `.pdf`, with spaces turned into `-`.

### Schedule

```json
{
  "doc_id": "grap_schedule",
  "kind": "schedule",
  "labelled_by": "name",
  "rules": [
    { "stage": 3, "clause": "11", "category": "school", "obligation": "mandatory",
      "school": { "classes": [0, 1, 2, 3, 4, 5], "mode": "hybrid" } },
    { "stage": 3, "clause": "5", "category": "vehicle", "obligation": "mandatory",
      "vehicle": { "restricted": [ { "fuel": "petrol", "bs_at_or_below": "BS3" },
                                   { "fuel": "diesel", "bs_at_or_below": "BS4" } ] } },
    { "stage": 3, "clause": "12", "category": "work", "obligation": "state_decides",
      "work": { "sectors": ["public", "municipal", "private"], "onsite_cap_pct": 50 } },
    { "stage": 2, "clause": "3", "category": "other", "obligation": "mandatory" }
  ]
}
```

The values above show the format. Label what **your** PDF says; clause numbers change between revisions.

Label every numbered action in every stage. For `category`, `obligation` and the detail fields, use the same definitions as `backend/src/stagewise/resources/prompts/extract_schedule.md`. The key judgement:

- `mandatory`: shall, will, ban, stop, to ensure, mandatorily
- `state_decides`: may, to take a decision, may consider, if required
- `advisory`: citizens are advised or urged

### Order

```json
{
  "doc_id": "2025-11-11_invoke_stage3",
  "kind": "order",
  "labelled_by": "name",
  "issued_on": "2025-11-11",
  "actions": [ { "type": "invoke", "stage": 3 } ]
}
```

Only what this order itself does. Background lines like "Stage II was invoked on ..." are not actions.

## Run it

```bash
python scripts/ingest_local.py schedule data/grap_schedule.pdf
python scripts/ingest_local.py order data/orders/*.pdf
python eval/run_eval.py
```

It prints every mismatch. Fix prompts, re-run, re-score. **Freeze the prompts on Saturday at 6 PM** and report the score from the frozen run, even if it's lower than your best experiment.

## What goes in the README

Copy the numbers from `eval/results.json`. Say how many documents. Say who labelled them. Don't round up.
