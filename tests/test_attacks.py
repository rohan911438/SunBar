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


if __name__ == "__main__":
    unittest.main()
