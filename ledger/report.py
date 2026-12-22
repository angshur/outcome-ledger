"""Write the result as a one-page HTML report and a Markdown summary for a business review."""
from __future__ import annotations

import html

from .analyze import Result
from .verdict import Verdict

E = html.escape


def _money(x: float) -> str:
    a = abs(x)
    s = f"{a / 1e6:.1f}M" if a >= 1e6 else f"{a / 1e3:.0f}K" if a >= 1e3 else f"{a:.0f}"
    return ("-$" if x < 0 else "$") + s


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:+.1f}%"


def _chart(event: list[tuple[int, float]], unit: str) -> str:
    if not event:
        return ""
    W, H, P = 640, 240, 40
    xs = [e for e, _ in event]
    ys = [v for _, v in event] + [0.0]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    pad = (y1 - y0) * 0.15 or 1
    y0, y1 = y0 - pad, y1 + pad
    X = lambda e: P + (e - x0) / ((x1 - x0) or 1) * (W - 2 * P)
    Y = lambda v: H - P - (v - y0) / (y1 - y0) * (H - 2 * P)
    pts = " ".join(f"{X(e):.1f},{Y(v):.1f}" for e, v in event)
    dots = "".join(f'<circle cx="{X(e):.1f}" cy="{Y(v):.1f}" r="3.5" class="{"pre" if e < 0 else "post"}"><title>week {e}: {v:+.2f}</title></circle>' for e, v in event)
    return f"""<svg viewBox="0 0 {W} {H}" role="img" aria-label="Gap between teams with the tool and comparison teams, by week from rollout">
<line x1="{P}" x2="{W - P}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" class="zero"/>
<line x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{P / 2}" y2="{H - P}" class="roll"/>
<text x="{X(0) + 6:.1f}" y="{P / 2 + 10}" class="lbl">rollout</text>
<polyline points="{pts}" class="ln"/>{dots}
<text x="{P}" y="{H - 10}" class="lbl">weeks from rollout: {x0} to +{x1}</text>
<text x="{W - P}" y="{H - 10}" class="lbl" text-anchor="end">gap vs comparison, {E(unit)}</text>
</svg>"""


CSS = """body{margin:0;background:#E6EBE3;color:#121513;font:16px/1.55 -apple-system,"Segoe UI",sans-serif}
.w{max-width:960px;margin:0 auto;padding:32px 20px 48px}
h1{font:800 44px/1 "Arial Narrow",sans-serif;text-transform:uppercase;margin:6px 0}
.lab{font:600 12px ui-monospace,Menlo,monospace;text-transform:uppercase;letter-spacing:.06em;color:#7A847C}
.panel{background:#131614;color:#EEF1EA;border-radius:8px;padding:22px;margin:20px 0}
.v{font:800 40px/1 "Arial Narrow",sans-serif;text-transform:uppercase}
.Proven,.Close{color:#9fd8a9}.Plausible{color:#e9c46a}.Not{color:#f08a74}
.nums{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:16px}
.nums b{display:block;font:800 26px/1 "Arial Narrow",sans-serif}.nums span{font-size:12.5px;color:#9EA89F}
.card{background:#fff;border:1px solid #C9D2C3;border-radius:8px;padding:18px;margin:16px 0}
table{width:100%;border-collapse:collapse;font-size:14px}td:first-child{width:28px}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid #F2F5EF}
.ok{color:#2F6B4A;font-weight:700}.no{color:#A33B2A;font-weight:700}
.next{background:#CFE3A8;border-radius:6px;padding:12px 14px;margin-top:14px;color:#121513}
svg{width:100%;height:auto}.zero{stroke:#7A847C;stroke-dasharray:3 3}.roll{stroke:#2F5D46}
.ln{fill:none;stroke:#2F5D46;stroke-width:2}.pre{fill:#7A847C}.post{fill:#2F5D46}.lbl{font-size:11px;fill:#4A524C}
@media(max-width:640px){.nums{grid-template-columns:1fr 1fr}}"""


def to_html(res: Result, v: Verdict, plan: dict, lock_msg: str) -> str:
    m = v.money
    nums = [
        (_pct(res.pct), "change in the metric, net of comparison teams"),
        (f"{_pct(res.ci_pct[0])} to {_pct(res.ci_pct[1])}" if res.ci_pct else "n/a", "90% range"),
        (_pct(100 * res.naive / (res.effect / res.pct * 100)) if res.naive is not None and res.pct else "n/a",
         "what a plain before/after would have claimed"),
        (f"{plan['pass_line_pct']}%", "pass line, locked in advance"),
    ]
    if m:
        nums += [(f"{m.hours_per_year:,.0f}", "hours freed a year"), (_money(m.value), "value of those hours"),
                 (_money(m.net), "reaches the accounts, after cost"),
                 (f"{m.payback_months:.1f} mo" if m.payback_months and m.payback_months < 60 else "never", "payback")]
    ladder = "".join(f'<tr><td class="{"ok" if ok else "no"}">{"✓" if ok else "·"}</td><td>{E(t)}</td></tr>' for t, ok, _ in v.ladder)
    teams = "".join(f"<tr><td>{E(t.team)}</td><td>{t.people}</td><td>{t.pre_weeks}</td><td>{t.post_weeks}</td><td>{t.controls}</td><td>{t.effect:+.2f}</td></tr>" for t in res.teams)
    notes = "".join(f"<p>{E(n)}</p>" for n in res.notes)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Outcome ledger: {E(plan['workflow'])}</title><style>{CSS}</style></head><body><div class="w">
<div class="lab">Outcome ledger</div><h1>Did it work?</h1>
<p>{E(plan['workflow'])}. Metric: {E(plan['metric'])} ({E(plan['better'])} is better).</p>
<div class="panel"><div class="lab">Verdict</div><div class="v {v.label.split()[0]}">{E(v.label)}</div>
<p>Result: <b>{E(v.result)}</b>. {E(v.line)}</p>
<div class="nums">{''.join(f'<div><b>{E(a)}</b><span>{E(b)}</span></div>' for a, b in nums)}</div>
<div class="next"><b>Next step:</b> {E(v.next_step)}</div></div>
<div class="card"><div class="lab">Was the comparison fair?</div>
<p>Gap between each team and the teams that didn't have the tool yet, by week from its rollout. Flat before the line means the comparison is fair; the drop after it is the tool.</p>
{_chart(res.event, plan['metric_unit'])}</div>
<div class="card"><div class="lab">Evidence ladder</div><table>{ladder}</table><p>{E(lock_msg)}</p>{notes}</div>
<div class="card"><div class="lab">By team</div><table><tr><th>Team</th><th>People</th><th>Weeks before</th><th>Weeks after</th><th>Comparison teams</th><th>Effect</th></tr>{teams}</table></div>
<p class="lab">Method: staged-rollout difference in differences, people-weighted, 90% bootstrap range over teams. Money uses only the share of freed hours spent on named work.</p>
</div></body></html>"""


def to_markdown(res: Result, v: Verdict, plan: dict, lock_msg: str) -> str:
    m = v.money
    lines = [f"# Did it work? {plan['workflow']}", "",
             f"**Verdict: {v.label}.** Result: {v.result}. {v.line}", "",
             f"- Change in {plan['metric']}: **{_pct(res.pct)}** net of comparison teams "
             f"(90% range {_pct(res.ci_pct[0]) if res.ci_pct else 'n/a'} to {_pct(res.ci_pct[1]) if res.ci_pct else 'n/a'}); "
             f"pass line {plan['pass_line_pct']}%."]
    if m:
        lines += [f"- {m.hours_per_year:,.0f} hours freed a year, worth {_money(m.value)}; "
                  f"{_money(m.reaches)} reaches named work; after {_money(m.cost)} cost, **{_money(m.net)}**."]
    lines += [f"- {lock_msg}", "", "| Evidence | |", "|---|---|"]
    lines += [f"| {t} | {'yes' if ok else 'no'} |" for t, ok, _ in v.ladder]
    lines += ["", f"**Next step:** {v.next_step}", ""]
    return "\n".join(lines)
