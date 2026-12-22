"""The plan: what counts as working, written down and locked before the rollout.

`register` writes plan.lock: the plan's SHA-256 and the time it was locked. At report time
the ledger checks that the plan still matches the lock and that the lock predates the first
rollout. Change the pass line after seeing data and the ledger says so.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os

DEFAULTS = {
    "workflow": "One workflow",
    "metric": "hours on the task, per person per week",
    "metric_unit": "hours",          # "hours" lets the ledger put the result in money
    "better": "lower",               # or "higher"
    "metric_existing": True,          # a number the function already tracked
    "pass_line_pct": 15,              # % improvement that counts as working
    "pre_weeks": 4, "post_weeks": 6, "skip_ramp_weeks": 0,
    "loaded_hourly_cost": 75,
    "working_weeks": 46,
    "hours_destination": {"named_work": 0.3, "queue_or_review": 0.3,
                          "more_of_the_same": 0.2, "personal": 0.2},
    "annual_cost": {"seats": 0, "usage": 0, "build_and_run": 0},
    "checker": "",                    # test | second_source | person | customer | nobody
    "measured_by": "own_team",        # independent | own_team | vendor
    "money_checked": False,           # did invoices or the ledger move?
    "decision": "",                   # expand | fix | stop
}


def load(path: str) -> dict:
    with open(path) as f:
        p = json.load(f)
    unknown = set(p) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"{path}: unknown keys {sorted(unknown)}")
    return {**DEFAULTS, **p}


def _hash(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def register(path: str, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now(dt.timezone.utc)
    lock = path.rsplit(".", 1)[0] + ".lock"
    with open(lock, "w") as f:
        json.dump({"sha256": _hash(path), "locked_at": now.isoformat()}, f, indent=2)
    return lock


def check_lock(path: str, first_rollout: dt.date | None) -> tuple[bool, str]:
    lock = path.rsplit(".", 1)[0] + ".lock"
    if not os.path.exists(lock):
        return False, "No plan.lock: the pass line was never locked."
    with open(lock) as f:
        L = json.load(f)
    if L.get("sha256") != _hash(path):
        return False, "The plan changed after it was locked."
    locked = dt.datetime.fromisoformat(L["locked_at"]).date()
    if first_rollout and locked > first_rollout:
        return False, f"Locked on {locked}, after the first rollout ({first_rollout})."
    return True, f"Locked on {locked}, before the first rollout ({first_rollout})."
