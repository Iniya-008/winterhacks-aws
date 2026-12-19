# Submission checklist

Submissions open Sunday 20 Dec at 8 AM IST and close at midnight IST. The team locks after submitting, so check everything first.

## Eligibility
- [ ] Every team member is verified as a student on AWS Builder Center
- [ ] Every member is 18 or older and at a university in India
- [ ] Team registered, 1 to 4 members, names match the submission

## Repo
- [ ] Public (or shared as the form requires), with the README at the top level
- [ ] No secrets anywhere: no AWS keys, no `.stagewise.env`, no account IDs in screenshots you don't want public (`git log -p | grep -i -E "AKIA|secret"` returns nothing)
- [ ] `pytest -q` passes on a fresh clone
- [ ] `python scripts/local_server.py --sample` runs on a fresh clone
- [ ] README: live URL, video link and team names filled in
- [ ] README accuracy table filled from `eval/results.json`, with the number of documents
- [ ] Real PDFs are not committed; README links to their official source

## Live app
- [ ] Opens on a phone that has never visited it, over mobile data
- [ ] All three families load; no sample-data banner
- [ ] "Show the line that says so" opens a slip for every item that has a citation
- [ ] Rulebook tab loads
- [ ] Footer shows the accuracy line

## Video
- [ ] Under 3:00 (aim for 2:50)
- [ ] Says who it's for (Priya), what it does, and names the AWS services
- [ ] Uses real documents, not sample data
- [ ] Captions on
- [ ] Link opens in a private browser window without signing in

## Writeup
- [ ] Problem, solution, architecture, AWS usage, accuracy results, limitations, future work (the README sections, condensed)
- [ ] Same numbers as the README and the video

## After submitting
- [ ] Keep the stack running until judging ends; set an AWS Budget alert
- [ ] Screenshot the confirmation
