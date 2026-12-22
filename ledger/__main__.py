"""Command line.

    python -m ledger demo                       # synthetic data, report in ./report
    python -m ledger register plan.json         # lock the pass line before rollout
    python -m ledger run weekly.csv plan.json   # report in ./report
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

from . import data, plan as P
from .analyze import estimate
from .report import to_html, to_markdown
from .verdict import judge


def run(csv_path: str, plan_path: str, out: str) -> dict:
    rows = data.load_csv(csv_path)
    plan = P.load(plan_path)
    res = estimate(rows, plan["pre_weeks"], plan["post_weeks"], plan["skip_ramp_weeks"])
    rollouts = [r.rollout for r in rows if r.rollout]
    lock_ok, lock_msg = P.check_lock(plan_path, min(rollouts) if rollouts else None)
    people = {r.team: r.people for r in rows if r.rollout}
    v = judge(res, plan, lock_ok, sum(people.values()))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "index.html"), "w") as f:
        f.write(to_html(res, v, plan, lock_msg))
    with open(os.path.join(out, "summary.md"), "w") as f:
        f.write(to_markdown(res, v, plan, lock_msg))
    summary = {"verdict": v.label, "result": v.result, "effect_pct": res.pct,
               "ci_pct": res.ci_pct, "naive": res.naive, "next_step": v.next_step}
    if v.money:
        summary["net"] = round(v.money.net)
    return summary


def demo(out: str) -> dict:
    ex = os.path.join(os.path.dirname(__file__), "..", "examples")
    os.makedirs(ex, exist_ok=True)
    csv_path, plan_path = os.path.join(ex, "weekly.csv"), os.path.join(ex, "plan.json")
    data.save_csv(data.generate(), csv_path)
    with open(plan_path, "w") as f:
        json.dump({
            "workflow": "Answering customer questions from internal docs, support team (synthetic)",
            "metric": "hours spent searching and drafting, per person per week",
            "pass_line_pct": 15, "skip_ramp_weeks": 2,
            "annual_cost": {"seats": 60000, "usage": 18000, "build_and_run": 25000},
            "hours_destination": {"named_work": 0.45, "queue_or_review": 0.25,
                                  "more_of_the_same": 0.15, "personal": 0.15},
            "checker": "second_source", "measured_by": "own_team",
            "money_checked": True, "decision": "",
        }, f, indent=2)
    # the demo plan is locked before its synthetic rollout; real plans use `register`
    P.register(plan_path, now=dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc))
    return run(csv_path, plan_path, out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ledger", description="Did the AI rollout work? A staged-rollout outcome ledger.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo").add_argument("--out", default="report")
    r = sub.add_parser("register"); r.add_argument("plan")
    u = sub.add_parser("run"); u.add_argument("csv"); u.add_argument("plan"); u.add_argument("--out", default="report")
    a = ap.parse_args(argv)
    if a.cmd == "register":
        print("Locked:", P.register(a.plan))
        return 0
    try:
        s = demo(a.out) if a.cmd == "demo" else run(a.csv, a.plan, a.out)
    except (ValueError, FileNotFoundError) as e:
        print("Error:", e, file=sys.stderr)
        return 1
    print(json.dumps(s, indent=2, default=str))
    print(f"Report: {os.path.join(a.out, 'index.html')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
