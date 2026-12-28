"""Ways of being paid for adding nothing. Each attack here must earn about zero."""
import unittest

import numpy as np

from sunbar.scoring import allocate
from tests.test_sunbar import world


def narrow(q):
    """The same median with a range that is too tight, as real models often are."""
    mid = q[:, 1:2]
    return mid + (q - mid) * 0.3


class Attacks(unittest.TestCase):
    def setUp(self):
        self.rng, self.y, self.day, self.bar, a, _ = world()
        self.a = narrow(a)

    def pay(self, attack):
        w, _, _ = allocate(self.y, self.bar, self.day, {"honest": self.a, "attack": attack},
                           {"honest": 0, "attack": 1})
        return w.get("attack", 0.0), w.get("honest", 0.0)

    def alone(self):
        w, _, _ = allocate(self.y, self.bar, self.day, {"honest": self.a}, {"honest": 0})
        return w["honest"]

    def check(self, attack):
        stolen, honest = self.pay(attack)
        self.assertLess(stolen, 0.02)
        self.assertAlmostEqual(honest, self.alone(), delta=0.02)

    def test_widened_copy(self):
        for by in (100, 250, 500, 1500):
            with self.subTest(by=by):
                self.check(self.a + np.array([-by, 0, by]))

    def test_shifted_copy(self):
        for by in (-300, -100, 100, 300):
            with self.subTest(by=by):
                self.check(self.a + by)

    def test_asymmetric_range_copy(self):
        self.check(self.a + np.array([-400, 0, 50]))

    def test_widened_noisy_copy(self):
        self.check(self.a + np.array([-250, 0, 250]) + self.rng.normal(0, 20, (len(self.y), 1)))

    def test_widened_bar_earns_nothing(self):
        stolen, _ = self.pay(self.bar + np.array([-400.0, 0, 400.0]))
        self.assertEqual(stolen, 0.0)


class BiasedBar(unittest.TestCase):
    """A real bar is sometimes off in one direction. Fixing that must not be free money."""

    def setUp(self):
        _, self.y, self.day, bar, a, _ = world()
        self.bar, self.a = bar + 250.0, narrow(a)

    def test_echo_earns_nothing(self):
        w, _, _ = allocate(self.y, self.bar, self.day, {"echo": self.bar.copy()}, {"echo": 0})
        self.assertEqual(w, {})

    def test_shifted_echo_earns_nothing(self):
        w, _, _ = allocate(self.y, self.bar, self.day, {"echo": self.bar - 150.0}, {"echo": 0})
        self.assertLess(w.get("echo", 0.0), 0.02)

    def test_shifted_copy_earns_nothing(self):
        for by in (-200, 200):
            with self.subTest(by=by):
                w, _, _ = allocate(self.y, self.bar, self.day, {"a": self.a, "copy": self.a + by}, {"a": 0, "copy": 1})
                self.assertLess(w.get("copy", 0.0), 0.02)
                self.assertIn("a", w)


def solar_world(seed=0, days=30, per_day=24):
    """Like world(), but size and uncertainty change through the day, as solar output does."""
    rng = np.random.default_rng(seed)
    n = days * per_day
    day = np.repeat(np.arange(days), per_day)
    size = np.tile(0.15 + 1.85 * np.sin(np.linspace(0.05, np.pi - 0.05, per_day)), days)
    a, b = rng.normal(0, 300, n) * size, rng.normal(0, 300, n) * size
    base = 5000 * size
    y = base + a + b + rng.normal(0, 200, n) * size
    band = lambda mid: np.stack([mid - 600 * size, mid, mid + 600 * size], axis=1)
    return y, day, band(base), band(base + a)


class CopiesThatMoveTheMedian(unittest.TestCase):
    """A copier can add, stretch or blend the median. None of that may be paid."""

    def setUp(self):
        self.y, self.day, self.bar, a = solar_world()
        self.a = a - 150          # the original is off by a fixed number of MW, as real models are

    def check(self, copy):
        miners = {"a": self.a, "copy": copy}
        w, _, _ = allocate(self.y, self.bar, self.day, miners, {"a": 0, "copy": 1})
        self.assertLess(w.get("copy", 0.0), 0.02)
        self.assertIn("a", w)

    def test_shifted_by_a_constant(self):
        for by in (-300, -100, 100, 300):
            with self.subTest(by=by):
                self.check(self.a + by)

    def test_scaled(self):
        for factor in (0.9, 1.05, 1.2):
            with self.subTest(factor=factor):
                self.check(self.a * factor)

    def test_blended_with_the_bar(self):
        for share in (0.3, 0.7):
            with self.subTest(share=share):
                self.check(share * self.a + (1 - share) * self.bar)

    def test_scaled_echo_of_the_bar(self):
        w, _, _ = allocate(self.y, self.bar, self.day, {"echo": self.bar * 1.1 + 150}, {"echo": 0})
        self.assertEqual(w, {})


class CopiesExplainedByPublicThings(unittest.TestCase):
    """Copy, then edit using only what everyone knows: the bar, the time of day, the horizon."""

    def setUp(self):
        self.y, self.day, self.bar, self.a = solar_world(per_day=48)
        n = len(self.y)
        self.slot, self.lead = np.arange(n) % 48, (np.arange(n) // 48) % 4
        self.factors = np.column_stack([np.eye(48)[self.slot], np.eye(4)[self.lead][:, 1:]])

    def check(self, copy, **others):
        miners = {"a": self.a, "copy": copy, **others}
        order = {m: i for i, m in enumerate(miners)}
        w, _, _ = allocate(self.y, self.bar, self.day, miners, order, factors=self.factors)
        self.assertLess(w.get("copy", 0.0), 0.02)
        self.assertIn("a", w)

    def shift_when(self, mask, by=200.0):
        return self.a + by * mask[:, None]

    def test_blends_with_the_bar(self):
        for share in (0.3, 0.5, 0.7, 0.9):
            with self.subTest(share=share):
                self.check(share * self.a + (1 - share) * self.bar)

    def test_shifted_at_some_hours(self):
        for lo, hi in ((20, 28), (10, 16), (30, 48)):
            with self.subTest(slots=(lo, hi)):
                self.check(self.shift_when((self.slot >= lo) & (self.slot < hi)))

    def test_shifted_at_some_horizons(self):
        self.check(self.shift_when(self.lead == 0))

    def test_two_edits_at_once(self):
        self.check(0.7 * self.shift_when((self.slot >= 20) & (self.slot < 28)) + 0.3 * self.bar)

    def test_independent_miner_is_still_paid(self):
        rng = np.random.default_rng(5)
        size = (self.bar[:, 2] - self.bar[:, 0]) / 1200
        other = self.bar.copy()
        other += (self.y - self.bar[:, 1] + rng.normal(0, 250, len(self.y)) * size)[:, None] * 0.6
        miners = {"a": self.a, "other": other}
        w, _, d = allocate(self.y, self.bar, self.day, miners, {"a": 0, "other": 1}, factors=self.factors)
        self.assertIn("other", w)
        self.assertEqual(d["derived"], [])


if __name__ == "__main__":
    unittest.main()
