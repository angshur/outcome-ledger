import datetime as dt
import json
import os
import tempfile
import unittest

from ledger import data, plan as P
from ledger.analyze import estimate
from ledger.verdict import judge
from ledger.__main__ import run


class Recovery(unittest.TestCase):
    """The method must find a planted effect, and must not find one that isn't there."""

    def test_recovers_true_effect_across_seeds(self):
        hits = 0
        for seed in range(20):
            res = estimate(data.generate(seed=seed, true_effect=-2.0), skip_ramp=2, boot=300)
            if res.ci[0] <= -2.0 <= res.ci[1]:
                hits += 1
            self.assertLess(abs(res.effect - -2.0), 0.6)
        self.assertGreaterEqual(hits, 14)  # 90% intervals: most should cover the truth

    def test_no_effect_is_not_a_pass(self):
        for seed in range(10):
            res = estimate(data.generate(seed=seed, true_effect=0.0), skip_ramp=2, boot=300)
            v = judge(res, {**P.DEFAULTS, "checker": "test", "measured_by": "independent",
                            "money_checked": True, "decision": "stop"}, True, 100)
            self.assertNotEqual(v.result, "passed")

    def test_comparison_removes_shared_trend(self):
        res = estimate(data.generate(seed=3, true_effect=-2.0), skip_ramp=2, boot=200)
        # every team speeds up anyway; the plain before/after overstates the tool
        self.assertLess(res.naive, res.effect)

    def test_flags_missing_comparison(self):
        rows = [r for r in data.generate(seed=1, never_treated=0) if r.team == "Team A"]
        res = estimate(rows, boot=50)
        self.assertFalse(res.has_comparison)
        self.assertTrue(res.notes)


class Lock(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.plan = os.path.join(self.d, "plan.json")
        with open(self.plan, "w") as f:
            json.dump({"pass_line_pct": 15}, f)

    def test_lock_before_rollout_passes(self):
        P.register(self.plan, now=dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc))
        ok, _ = P.check_lock(self.plan, dt.date(2027, 2, 1))
        self.assertTrue(ok)

    def test_lock_after_rollout_fails(self):
        P.register(self.plan, now=dt.datetime(2027, 3, 1, tzinfo=dt.timezone.utc))
        ok, msg = P.check_lock(self.plan, dt.date(2027, 2, 1))
        self.assertFalse(ok)
        self.assertIn("after the first rollout", msg)

    def test_moving_the_pass_line_is_caught(self):
        P.register(self.plan, now=dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc))
        with open(self.plan, "w") as f:
            json.dump({"pass_line_pct": 5}, f)
        ok, msg = P.check_lock(self.plan, dt.date(2027, 2, 1))
        self.assertFalse(ok)
        self.assertIn("changed", msg)

    def test_unknown_plan_key_rejected(self):
        with open(self.plan, "w") as f:
            json.dump({"pass_lin_pct": 15}, f)
        with self.assertRaises(ValueError):
            P.load(self.plan)


class EndToEnd(unittest.TestCase):
    def test_run_writes_report(self):
        d = tempfile.mkdtemp()
        csv_path, plan_path = os.path.join(d, "w.csv"), os.path.join(d, "plan.json")
        data.save_csv(data.generate(seed=5), csv_path)
        with open(plan_path, "w") as f:
            json.dump({"skip_ramp_weeks": 2, "annual_cost": {"seats": 10000, "usage": 0, "build_and_run": 0}}, f)
        s = run(csv_path, plan_path, os.path.join(d, "out"))
        self.assertIn(s["verdict"], ("Proven", "Close", "Plausible", "Not shown yet"))
        self.assertTrue(os.path.exists(os.path.join(d, "out", "index.html")))
        self.assertTrue(os.path.exists(os.path.join(d, "out", "summary.md")))


if __name__ == "__main__":
    unittest.main()
