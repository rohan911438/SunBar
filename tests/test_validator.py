import tempfile
import unittest

import numpy as np

from sunbar import rounds, validator as V
from sunbar.ledger import Ledger
from tests.world import ALPHAS, START, World

HOUR = 3600


def play(world, val, miners, days=7, first_hour=8, per_day=8):
    """Run `days` of daylight rounds. miners: {neuron: fn(boundary) -> forecasts}."""
    last = START
    for day in range(days):
        for k in range(per_day):
            boundary = START + day * 86400 + first_hour * HOUR + k * 1800
            world.clock.t = boundary - 20 * 60
            for neuron, fn in miners.items():
                world.commit(neuron, boundary, fn(boundary))
            world.clock.t = boundary - 14 * 60
            val.take_round(boundary, world.clock.t, world.forecasts, world.actuals)
            world.clock.t = boundary - 9 * 60
            val.open_entries(world.clock.t)
            last = boundary
    world.clock.t = last + 14 * HOUR
    val.settle(world.clock.t, world.actuals)
    return world.clock.t


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.world = World()
        self.ledger = Ledger(f"{self.tmp.name}/ledger.db")
        self.addCleanup(self.ledger.close)
        self.val = V.Validator(self.world.chain, self.ledger, 1, ALPHAS)

    def miners(self):
        out = {}
        for name, noise, seed in (("good", 100, 1), ("poor", 2500, 2)):
            n = self.world.chain.register(name)
            rng = np.random.default_rng(seed)
            out[n] = lambda b, noise=noise, rng=rng: self.world.answer(b, noise, rng)
        return out

    def test_sealed_rounds_scored_end_to_end(self):
        now = play(self.world, self.val, self.miners())
        run = self.val.set_weights(now)
        self.assertIn("good", run["weights"])
        self.assertNotIn("poor", run["weights"])
        _, uids, values = self.world.chain.weights[-1]
        self.assertAlmostEqual(sum(values), 1.0)
        self.assertIn(1, uids)

    def test_running_again_changes_nothing(self):
        now = play(self.world, self.val, self.miners())
        first = self.val.set_weights(now)
        counts = lambda: [self.ledger.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                          for t in ("rounds", "items", "sealed", "forecasts", "runs")]
        before = counts()
        again = V.Validator(self.world.chain, Ledger(f"{self.tmp.name}/ledger.db"), 1, ALPHAS)
        play(self.world, again, {})
        again.open_entries(now)
        again.settle(now, self.world.actuals)
        second = again.set_weights(now)
        self.assertEqual(before, counts())
        self.assertEqual(first["weights"], second["weights"])
        again.ledger.close()

    def test_missed_close_voids_the_round_for_everyone(self):
        b = START + 10 * HOUR
        self.assertEqual(self.val.take_round(b, b + HOUR, self.world.forecasts, self.world.actuals), "void")

    def test_late_commit_is_not_read(self):
        miner = self.world.chain.register("late")
        b = START + 10 * HOUR
        self.world.clock.t = rounds.Round(b).close + 60      # after the close block
        self.world.commit(miner, b, self.world.answer(b, 10, np.random.default_rng(0)))
        self.world.clock.t += 60
        self.val.take_round(b, self.world.clock.t, self.world.forecasts, self.world.actuals)
        self.assertEqual(self.ledger.unopened(), [])

    def test_owner_entry_is_ignored(self):
        owner = self.world.chain.neurons()[0]
        b = START + 10 * HOUR
        self.world.clock.t = b - 20 * 60
        self.world.commit(owner, b, self.world.answer(b, 10, np.random.default_rng(0)))
        self.world.clock.t = b - 14 * 60
        self.val.take_round(b, self.world.clock.t, self.world.forecasts, self.world.actuals)
        self.assertEqual(self.ledger.unopened(), [])

    def test_nothing_is_opened_before_the_reveal(self):
        miner = self.world.chain.register("m")
        b = START + 10 * HOUR
        self.world.clock.t = b - 20 * 60
        self.world.commit(miner, b, self.world.answer(b, 10, np.random.default_rng(0)))
        self.world.clock.t = b - 14 * 60
        self.val.take_round(b, self.world.clock.t, self.world.forecasts, self.world.actuals)
        self.assertEqual(self.val.open_entries(self.world.clock.t), 0)
        self.world.clock.t = b - 9 * 60
        self.assertEqual(self.val.open_entries(self.world.clock.t), 1)


if __name__ == "__main__":
    unittest.main()
