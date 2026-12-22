"""Estimate what the AI tool changed, net of everything else that changed.

Method: a staged-rollout comparison (difference in differences).
For each team that got the tool, compare its change from before to after with the change,
over the same weeks, in teams that did not have the tool yet. Average across teams,
weighted by people. A bootstrap over teams gives the uncertainty.
"""
from __future__ import annotations

import random
import statistics as st
from collections import defaultdict
from dataclasses import dataclass, field

from .data import Row


@dataclass
class TeamEffect:
    team: str
    people: int
    pre_weeks: int
    post_weeks: int
    controls: int
    effect: float          # change in metric per person, net of the comparison
    pre_mean: float


@dataclass
class Result:
    effect: float | None             # people-weighted, metric units per person per week
    pct: float | None                # effect as % of the treated teams' baseline
    ci: tuple[float, float] | None   # 90% interval on effect
    ci_pct: tuple[float, float] | None
    naive: float | None              # plain before/after, for contrast
    teams: list[TeamEffect] = field(default_factory=list)
    has_comparison: bool = False
    min_pre_weeks: int = 0
    event: list[tuple[int, float]] = field(default_factory=list)  # (weeks from rollout, gap)
    notes: list[str] = field(default_factory=list)


def _by_team(rows: list[Row]):
    t = defaultdict(dict)
    meta = {}
    for r in rows:
        t[r.team][r.week] = r.metric
        meta[r.team] = (r.people, r.rollout)
    return t, meta


def _team_effects(series, meta, pre: int, post: int, skip_ramp: int):
    weeks = sorted({w for s in series.values() for w in s})
    out = []
    for team, (people, rollout) in meta.items():
        if rollout is None:
            continue
        pre_w = [w for w in weeks if w < rollout][-pre:]
        post_all = [w for w in weeks if w >= rollout]
        post_w = post_all[skip_ramp:skip_ramp + post]
        if not pre_w or not post_w:
            continue
        last = max(post_w)
        ctrl = [c for c, (_, r) in meta.items()
                if c.split('#')[0] != team.split('#')[0] and (r is None or r > last)]
        s = series[team]
        d_t = st.mean(s[w] for w in post_w if w in s) - st.mean(s[w] for w in pre_w if w in s)
        if ctrl:
            d_c = st.mean(
                st.mean(series[c][w] for w in post_w if w in series[c])
                - st.mean(series[c][w] for w in pre_w if w in series[c]) for c in ctrl)
        else:
            d_c = 0.0
        out.append(TeamEffect(team, people, len(pre_w), len(post_w), len(ctrl),
                              d_t - d_c, st.mean(s[w] for w in pre_w if w in s)))
    return out


def _weighted(effs):
    n = sum(e.people for e in effs)
    return (sum(e.effect * e.people for e in effs) / n,
            sum(e.pre_mean * e.people for e in effs) / n)


def _event_study(series, meta, window=(-4, 8)):
    """Average gap between each treated team and its not-yet-treated comparison,
    by weeks from rollout, centred on the pre-rollout gap. Flat before 0 is the check
    that the comparison is fair."""
    weeks = sorted({w for s in series.values() for w in s})
    gaps = defaultdict(list)
    for team, (_, rollout) in meta.items():
        if rollout is None:
            continue
        rel = {}
        for w in weeks:
            e = (w - rollout).days // 7
            if not window[0] <= e <= window[1]:
                continue
            ctrl = [c for c, (_, r) in meta.items() if c != team and (r is None or r > w)
                    and w in series[c]]
            if ctrl and w in series[team]:
                rel[e] = series[team][w] - st.mean(series[c][w] for c in ctrl)
        base = [v for e, v in rel.items() if e < 0]
        if not base:
            continue
        b = st.mean(base)
        for e, v in rel.items():
            gaps[e].append(v - b)
    return [(e, st.mean(v)) for e, v in sorted(gaps.items())]


def estimate(rows: list[Row], pre: int = 4, post: int = 6, skip_ramp: int = 0,
             boot: int = 1000, seed: int = 1) -> Result:
    series, meta = _by_team(rows)
    effs = _team_effects(series, meta, pre, post, skip_ramp)
    res = Result(None, None, None, None, None)
    if not effs:
        res.notes.append("No team has weeks both before and after its rollout.")
        return res
    res.teams = effs
    res.has_comparison = all(e.controls > 0 for e in effs)
    res.min_pre_weeks = min(e.pre_weeks for e in effs)
    res.effect, base = _weighted(effs)
    res.pct = 100 * res.effect / base if base else None
    # plain before/after with no comparison, to show what it would have claimed
    naive = []
    weeks = sorted({w for s in series.values() for w in s})
    for team, (people, rollout) in meta.items():
        if rollout is None:
            continue
        s = series[team]
        pre_w = [w for w in weeks if w < rollout][-pre:]
        post_w = [w for w in weeks if w >= rollout][skip_ramp:skip_ramp + post]
        if pre_w and post_w:
            naive.append((st.mean(s[w] for w in post_w) - st.mean(s[w] for w in pre_w), people))
    res.naive = sum(a * p for a, p in naive) / sum(p for _, p in naive)
    # bootstrap: resample teams with replacement, recompute everything
    rng = random.Random(seed)
    teams = list(meta)
    draws = []
    for _ in range(boot):
        pick = [rng.choice(teams) for _ in teams]
        s2, m2 = {}, {}
        for i, t in enumerate(pick):
            k = f"{t}#{i}"
            s2[k], m2[k] = series[t], meta[t]
        e2 = _team_effects(s2, m2, pre, post, skip_ramp)
        if e2:
            draws.append(_weighted(e2))
    if len(draws) > boot // 2:
        eff = sorted(d[0] for d in draws)
        pct = sorted(100 * d[0] / d[1] for d in draws if d[1])
        q = lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))]
        res.ci = (q(eff, 0.05), q(eff, 0.95))
        res.ci_pct = (q(pct, 0.05), q(pct, 0.95))
    if not res.has_comparison:
        res.notes.append("Some teams had no comparison team for their weeks: their number "
                         "is a plain before/after and includes everything else that changed.")
    res.event = _event_study(series, meta)
    return res
