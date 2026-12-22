"""Turn the estimate and the plan into money, an evidence ladder and one verdict."""
from __future__ import annotations

from dataclasses import dataclass, field

from .analyze import Result


@dataclass
class Money:
    hours_per_year: float
    value: float          # value of all freed hours
    reaches: float        # the part spent on named work
    cost: float
    net: float
    payback_months: float | None


@dataclass
class Verdict:
    label: str                 # Proven | Close | Plausible | Not shown yet
    result: str                # passed | real, below the bar | not shown
    line: str
    ladder: list[tuple[str, bool, str]] = field(default_factory=list)
    next_step: str = ""
    money: Money | None = None


def money(res: Result, plan: dict, treated_people: int) -> Money | None:
    if res.effect is None or plan["metric_unit"] != "hours":
        return None
    saved = -res.effect if plan["better"] == "lower" else res.effect
    hours = max(0.0, saved) * treated_people * plan["working_weeks"]
    value = hours * plan["loaded_hourly_cost"]
    dest = plan["hours_destination"]
    share = dest.get("named_work", 0) / (sum(dest.values()) or 1)
    reaches = value * share
    cost = sum(plan["annual_cost"].values())
    pay = (cost / reaches * 12) if reaches > 0 else None
    return Money(hours, value, reaches, cost, reaches - cost, pay)


def judge(res: Result, plan: dict, lock_ok: bool, treated_people: int) -> Verdict:
    good = (lambda x: -x) if plan["better"] == "lower" else (lambda x: x)
    if res.pct is None or res.ci_pct is None:
        result = "not shown"
    else:
        lo = min(good(res.ci_pct[0]), good(res.ci_pct[1]))
        result = ("passed" if good(res.pct) >= plan["pass_line_pct"] and lo > 0
                  else "real, below the bar" if lo > 0 else "not shown")
    L = [
        ("Baseline: 2+ weeks before rollout", res.min_pre_weeks >= 2,
         "Measure the old way for at least two weeks before changing anything."),
        ("Pass line locked before rollout", lock_ok,
         "Lock the plan (ledger register plan.json) before the next team starts."),
        ("Comparison teams", res.has_comparison,
         "Hold one team back, or start teams a few weeks apart."),
        ("An existing number", bool(plan["metric_existing"]),
         "Use a number the function already tracks, not one made for the project."),
        ("Something checks the AI's work", plan["checker"] in ("test", "second_source", "person"),
         "Name the checker: a test, a second source, or a named person on a schedule."),
        ("Not measured by the seller", plan["measured_by"] in ("independent", "own_team"),
         "Measure it yourself; don't use the vendor's dashboard as the result."),
        ("Checked against the money", bool(plan["money_checked"]),
         "Check the invoices or the ledger, not only the dashboard."),
        ("Ended in a decision", plan["decision"] in ("expand", "fix", "stop"),
         "Decide: expand, fix or stop."),
    ]
    core = all(ok for _, ok, _ in (L[0], L[1], L[2], L[4], L[5], L[6]))
    strong = core and plan["checker"] in ("test", "second_source") and plan["measured_by"] == "independent"
    if result == "passed" and strong:
        label, line = "Proven", "It passed a line locked in advance, against comparison teams, checked by someone independent."
    elif result == "passed" and core:
        label, line = "Close", "It passed, with the evidence in place. Only the independence of the checker or measurer is missing."
    elif result != "not shown" and L[0][1] and L[2][1]:
        label, line = "Plausible", "There is a real change against comparison teams. The rest of the ladder isn't complete."
    else:
        label, line = "Not shown yet", "It may well be working. Nothing here would show it to a sceptic."
    miss = next((l for l in L if not l[1]), None)
    m = money(res, plan, treated_people)
    if miss:
        nxt = miss[2]
    elif m and m.reaches < 0.5 * m.value:
        nxt = "Decide in writing where the saved hours go: most of them aren't reaching named work."
    else:
        nxt = "Repeat it on a second workflow. A result has to be repeated before it counts as a method."
    return Verdict(label, result, line, L, nxt, m)
