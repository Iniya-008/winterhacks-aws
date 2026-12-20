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
- [ ] README: video link, team names and roles filled in
- [ ] README says accuracy is not measured (unless you've labelled real orders)
- [ ] Real PDFs are not committed; README links to their official source

## App (local demo)
- [ ] `python scripts/local_server.py --sample` starts on a fresh clone
- [ ] All three families load; the sample-data banner is visible (it must be, in local mode)
- [ ] "Show the line that says so" opens a slip for every item that has a citation
- [ ] Rulebook tab loads
- [ ] Footer shows the accuracy line

## Video
- [ ] Under 3:00 (aim for 2:50)
- [ ] Says who it's for (Priya), what it does, and names the AWS services
- [ ] Says clearly that the demo uses a synthetic test order
- [ ] Doesn't claim AWS deployment or an accuracy figure
- [ ] Captions on
- [ ] Link opens in a private browser window without signing in

## Writeup
- [ ] Problem, solution, architecture, AWS usage, accuracy results, limitations, future work (the README sections, condensed)
- [ ] Same numbers as the README and the video

## After submitting
- [ ] Nothing to keep running: no AWS resources were created
- [ ] Screenshot the confirmation
