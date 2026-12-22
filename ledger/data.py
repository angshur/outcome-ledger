"""Load weekly team data, and generate synthetic data with a known true effect.

Data shape (CSV, one row per team per week):
    week          ISO date of the week's Monday, e.g. 2027-01-04
    team          team name
    people        people on the team that week
    rollout_week  ISO date the AI tool reached this team; blank if it never did
    metric        the team's number that week, per person (e.g. hours on the task)
"""
from __future__ import annotations

import csv
import datetime as dt
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Row:
    week: dt.date
    team: str
    people: int
    rollout: dt.date | None
    metric: float


def _date(s: str) -> dt.date | None:
    s = (s or "").strip()
    return dt.date.fromisoformat(s) if s else None


def load_csv(path: str) -> list[Row]:
    rows = []
    with open(path, newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            try:
                rows.append(Row(_date(r["week"]), r["team"].strip(), int(r["people"]),
                                _date(r.get("rollout_week", "")), float(r["metric"])))
            except (KeyError, ValueError) as e:
                raise ValueError(f"{path}, line {i}: {e}") from None
    if not rows:
        raise ValueError(f"{path} has no rows")
    return rows


def save_csv(rows: list[Row], path: str) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["week", "team", "people", "rollout_week", "metric"])
        for r in rows:
            w.writerow([r.week.isoformat(), r.team, r.people,
                        r.rollout.isoformat() if r.rollout else "", f"{r.metric:.3f}"])


def generate(seed: int = 7, teams: int = 8, weeks: int = 20, start: str = "2027-01-04",
             baseline: float = 10.0, true_effect: float = -2.0, noise: float = 0.6,
             never_treated: int = 2, ramp_weeks: int = 3) -> list[Row]:
    """Synthetic staged rollout. `true_effect` is the change in the metric per person
    once the tool is fully in use (negative = fewer hours). Teams start in waves two weeks
    apart; `never_treated` teams keep the old way. A shared trend hits every team, so a
    plain before/after would be wrong and the comparison has to remove it."""
    rng = random.Random(seed)
    d0 = dt.date.fromisoformat(start)
    names = [f"Team {chr(65 + i)}" for i in range(teams)]
    rows = []
    for i, name in enumerate(names):
        people = rng.randint(8, 30)
        level = baseline * rng.uniform(0.85, 1.15)
        treated = i < teams - never_treated
        rollout = d0 + dt.timedelta(weeks=4 + 2 * i) if treated else None
        for w in range(weeks):
            week = d0 + dt.timedelta(weeks=w)
            trend = -0.05 * w            # everyone gets a little faster anyway
            season = 0.4 if 8 <= w <= 10 else 0.0  # a busy patch for all teams
            effect = 0.0
            if rollout and week >= rollout:
                k = (week - rollout).days // 7 + 1
                effect = true_effect * min(1.0, k / ramp_weeks)  # the dip comes first
            rows.append(Row(week, name, people, rollout,
                            level + trend + season + effect + rng.gauss(0, noise)))
    return rows
