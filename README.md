# outcome-ledger

**Did the AI rollout work? Prove it to the CFO, not the dashboard.**

Enterprise AI assistants and agents (Glean, Microsoft Copilot, ChatGPT Enterprise, Claude and the rest) roll out team by team. Six months later someone asks whether it paid for itself, and the usual answer is a vendor dashboard: queries run, hours "saved", adoption up. None of that shows the AI *caused* a change, or that the saved hours reached the accounts.

`outcome-ledger` turns a rollout you're already doing into the evidence:

1. **Lock the pass line before rollout.** `ledger register plan.json` hashes the plan and timestamps it. Move the line after seeing data and the report says so.
2. **Use the staged rollout as the experiment.** Teams that don't have the tool yet are the comparison for teams that do (difference in differences, people-weighted, bootstrap range over teams). A shared trend, a busy season, a reorg: the comparison removes them.
3. **Check the comparison was fair.** An event-study chart: flat before rollout, change after.
4. **Put it in money honestly.** Only the share of freed hours spent on named work counts, against the full cost (seats, usage credits, build and run).
5. **Walk the evidence ladder** (baseline, locked pass line, comparison, an existing number, a checker, not measured by the seller, checked against the money, a decision) and get one verdict: *Proven, Close, Plausible* or *Not shown yet*, with the single next step.

![report](docs/report.png)

## Try it (Python 3.10+, no dependencies)

```bash
python -m ledger demo            # synthetic support team, report in ./report/index.html
python -m unittest discover -s tests -t .
```

The demo plants a true 20% cut in hours on a team that is also getting faster on its own. The ledger finds **-19.6% (90% range -23.8% to -16.9%)**. A plain before/after would have claimed **-24.3%**, crediting the tool with a trend it didn't cause.

## Your own data

`weekly.csv`, one row per team per week:

| week | team | people | rollout_week | metric |
|---|---|---|---|---|
| 2027-01-04 | Support East | 18 | 2027-02-01 | 9.8 |

`rollout_week` is blank for teams that never get the tool. `metric` is a number the function already tracks, per person per week (hours on the task, tickets resolved, days to close).

`plan.json` (every key is optional; see `ledger/plan.py` for defaults):

```json
{
  "workflow": "Answering customer questions from internal docs",
  "metric": "hours spent searching and drafting, per person per week",
  "metric_unit": "hours", "better": "lower", "pass_line_pct": 15,
  "skip_ramp_weeks": 2, "loaded_hourly_cost": 75,
  "hours_destination": {"named_work": 0.45, "queue_or_review": 0.25, "more_of_the_same": 0.15, "personal": 0.15},
  "annual_cost": {"seats": 60000, "usage": 18000, "build_and_run": 25000},
  "checker": "second_source", "measured_by": "own_team", "money_checked": true, "decision": ""
}
```

```bash
python -m ledger register plan.json          # before the first team starts
python -m ledger run weekly.csv plan.json    # report/index.html + report/summary.md for the business review
```

## What it won't do

- It can't make a rollout with no comparison into proof. One team, all at once: it reports a plain before/after and says so.
- It doesn't read vendor usage logs. Adoption isn't the outcome; bring the number the function already tracks.
- It trusts the hours-destination split you write down. Writing it down before rollout is the point.

## Where the method comes from

*Did It Work? AI in 2027. Escaping the Adoption Trap: An ROI Playbook for Business Leaders* by Angshuman Rudra (Chapters 2 and 5): baseline first, write the pass line before you start, keep a comparison group, use the numbers the function already has, check it against the money, end with a decision. A browser version for a single project is at [did-it-work.vercel.app](https://did-it-work.vercel.app).

MIT licence.
