"""The live bar must equal the replay bar and must not use anything from the future."""
import unittest

import numpy as np
import pandas as pd

from sunbar import bar as B, data

ALPHAS = {1: 0.5, 2: 0.34, 4: 0.18, 6: 0.08}
BOUNDARY = pd.Timestamp("2025-03-20 10:00", tz="UTC")


def inputs(seed=0):
    rng = np.random.default_rng(seed)
    ends = pd.date_range("2025-01-01 00:30", "2025-03-25", freq="30min", tz="UTC")
    hour = ends.hour + ends.minute / 60
    clear = np.clip(np.sin((hour - 6) / 12 * np.pi), 0, None) * 6000
    y = clear * rng.uniform(0.5, 1.1, len(ends))
    act = data.pvlive_frame([(e, v, 20000.0) for e, v in zip(ends, y)])
    frames = []
    for lag_hours in (30, 12, 6, 2):          # several NESO issues per period
        frames.append(pd.DataFrame({"end": ends, "issued": ends - pd.Timedelta(hours=lag_hours),
                                    "N": clear * rng.uniform(0.7, 1.2, len(ends))}))
    return data.join_neso(frames), act


class Bar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f, cls.a = inputs()
        cls.targets, cls.history = B.live_items(cls.f, cls.a, BOUNDARY, ALPHAS)

    def test_every_lead_gets_a_bar(self):
        self.assertEqual(sorted(self.targets.lead), [1, 2, 4, 6])
        t = self.targets
        self.assertTrue(((t.b10 <= t.b50) & (t.b50 <= t.b90)).all())

    def test_target_periods(self):
        for lead, end in zip(self.targets.lead, self.targets.end):
            self.assertEqual(end, BOUNDARY + pd.Timedelta(hours=int(lead), minutes=30))

    def test_nothing_after_the_close_is_used(self):
        f, a = self.f.copy(), self.a.copy()
        f.loc[f.issued > BOUNDARY - B.FORECAST_LAG, "N"] = 12345.0
        a.loc[a.index > BOUNDARY - B.ACTUAL_LAG, "y"] = 12345.0
        targets, _ = B.live_items(f, a, BOUNDARY, ALPHAS)
        pd.testing.assert_frame_equal(targets[["lead", "b10", "b50", "b90"]],
                                      self.targets[["lead", "b10", "b50", "b90"]])

    def test_live_equals_replay(self):
        ends = pd.date_range("2025-01-02", "2025-03-24", freq="30min", tz="UTC")
        replay = B.add_bar(B.build_items(self.f, self.a, ends), ALPHAS)
        for row in self.targets.itertuples():
            same = replay[(replay.lead == row.lead) & (replay.end == row.end)].iloc[0]
            for c in ("b10", "b50", "b90"):
                self.assertAlmostEqual(getattr(row, c), same[c], places=6)

    def test_future_periods_get_the_latest_capacity(self):
        a = self.a[self.a.index <= BOUNDARY]          # live: no outturn or capacity for the future
        targets, _ = B.live_items(self.f, a, BOUNDARY, ALPHAS)
        self.assertEqual(len(targets), 4)
        self.assertTrue(np.isfinite(targets.cap).all())

    def test_night_has_no_bar(self):
        targets, _ = B.live_items(self.f, self.a, pd.Timestamp("2025-03-20 22:00", tz="UTC"), ALPHAS)
        self.assertEqual(len(targets), 0)


if __name__ == "__main__":
    unittest.main()
