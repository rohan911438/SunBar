"""Run from the repository root:  python -m unittest discover -s tests -v"""
import unittest

import numpy as np

from sunbar import protocol as P
from sunbar.scoring import Config, allocate, pinball

HOTKEY, OTHER = bytes(range(32)), bytes(32)
GOOD = {1: (900, 1000, 1100), 2: (800, 950, 1200), 4: (0, 10, 20), 6: (5, 5, 5)}


class Protocol(unittest.TestCase):
    def test_round_trip(self):
        msg = P.encode(7, HOTKEY, 100, GOOD)
        self.assertEqual(len(msg), 63)
        self.assertEqual(P.decode(msg, 7, HOTKEY, 100, 20000), GOOD)

    def test_skipped_lead(self):
        msg = P.encode(7, HOTKEY, 100, {1: (1, 2, 3)})
        self.assertIsNone(P.decode(msg, 7, HOTKEY, 100, 20000)[6])

    def test_crossed_quantiles_are_sorted(self):
        msg = P.encode(7, HOTKEY, 100, {1: (30, 10, 20)})
        self.assertEqual(P.decode(msg, 7, HOTKEY, 100, 20000)[1], (10, 20, 30))

    def test_rejections(self):
        msg = P.encode(7, HOTKEY, 100, GOOD)
        for args in [(msg, 7, OTHER, 100, 20000), (msg, 8, HOTKEY, 100, 20000),
                     (msg, 7, HOTKEY, 101, 20000), (msg, 7, HOTKEY, 100, 500),
                     (msg[:-1], 7, HOTKEY, 100, 20000)]:
            with self.assertRaises(P.Rejected):
                P.decode(*args)

    def test_round_id(self):
        self.assertEqual(P.round_id(3600), 2)
        with self.assertRaises(ValueError):
            P.round_id(3601)


def world(seed=0, days=30, per_day=24):
    """Synthetic truth with two independent signals a good miner can use."""
    rng = np.random.default_rng(seed)
    n = days * per_day
    day = np.repeat(np.arange(days), per_day)
    a, b = rng.normal(0, 300, n), rng.normal(0, 300, n)
    y = 5000 + a + b + rng.normal(0, 200, n)
    band = lambda mid, half: np.stack([mid - half, mid, mid + half], axis=1)
    bar = band(np.full(n, 5000.0), 600)
    return rng, y, day, bar, band(5000 + a, 450), band(5000 + b, 450)


class Allocation(unittest.TestCase):
    def test_pinball_zero_for_perfect_forecast(self):
        y = np.array([10.0])
        self.assertEqual(float(pinball(y, np.array([[10.0, 10.0, 10.0]]))[0]), 0.0)

    def test_echoing_the_bar_earns_nothing(self):
        _, y, day, bar, a, _b = world()
        w, _, _ = allocate(y, bar, day, {"echo": bar.copy(), "a": a}, {"echo": 0, "a": 1})
        self.assertNotIn("echo", w)
        self.assertIn("a", w)

    def test_exact_copy_is_not_paid_twice(self):
        _, y, day, bar, a, _b = world()
        w, _, _ = allocate(y, bar, day, {"a": a, "copy": a.copy()}, {"a": 0, "copy": 1})
        self.assertEqual(set(w), {"a"})

    def test_noisy_copies_share_one_place(self):
        rng, y, day, bar, a, b = world()
        miners = {"a": a, "b": b}
        order = {"a": 0, "b": 1}
        for i in range(20):
            miners[f"c{i}"] = a + rng.normal(0, 30, (len(y), 1))
            order[f"c{i}"] = 2 + i
        w, _, _ = allocate(y, bar, day, miners, order)
        self.assertEqual(set(w), {"a", "b"})

    def test_owner_is_never_paid(self):
        _, y, day, bar, a, b = world()
        w, _, _ = allocate(y, bar, day, {"mine": a, "b": b}, {"mine": 0, "b": 1}, owner={"mine"})
        self.assertNotIn("mine", w)

    def test_newcomer_waits_five_days(self):
        _, y, day, bar, a, _b = world()
        late = np.where((day >= 27)[:, None], a, np.nan)
        w, _, _ = allocate(y, bar, day, {"late": late}, {"late": 0})
        self.assertEqual(w, {})

    def test_nobody_skilled_means_everything_withheld(self):
        _, y, day, bar, _a, _b = world()
        w, withheld, _ = allocate(y, bar, day, {"echo": bar.copy()}, {"echo": 0})
        self.assertEqual((w, withheld), ({}, 1.0))

    def test_weights_and_withheld_sum_to_one(self):
        _, y, day, bar, a, b = world()
        w, withheld, _ = allocate(y, bar, day, {"a": a, "b": b}, {"a": 0, "b": 1})
        self.assertAlmostEqual(sum(w.values()) + withheld, 1.0)


if __name__ == "__main__":
    unittest.main()
