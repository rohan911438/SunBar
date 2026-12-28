import sys
import tempfile
import unittest
from pathlib import Path

from sunbar import rounds, runtime, validator as V
from sunbar.collector import Store
from sunbar.ledger import Ledger
from tests.test_validator import play
from tests.world import ALPHAS, START, World

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from replay_day import replay  # noqa: E402


class FakeInputs:
    def __init__(self, world, folder):
        self.world, self.store = world, Store(folder)

    def load(self):
        return self.world.forecasts, self.world.actuals


class Broken:
    def predict(self, *_):
        raise RuntimeError("weather is down")


class Runtime(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.world = World()

    def miner(self):
        neuron = self.world.chain.register("m")
        loop = runtime.MinerLoop(self.world.chain, FakeInputs(self.world, self.tmp.name), "m", 1, ALPHAS,
                                 Broken(), weather=lambda: None)
        loop.collect = lambda now: None
        return neuron, loop

    def test_miner_waits_then_commits_once_before_the_close(self):
        _, loop = self.miner()
        r = rounds.Round(START + 10 * 3600)
        self.world.clock.t = r.close - runtime.COMMIT_BEFORE_CLOSE - 60
        self.assertIsNone(loop.tick(self.world.clock.t))
        self.world.clock.t = r.close - 120
        self.assertEqual(loop.tick(self.world.clock.t), "bar")      # model failed: still answers
        self.assertIsNone(loop.tick(self.world.clock.t + 10))
        entry = self.world.chain.entries_at(self.world.chain.current_block())["m"]
        self.assertEqual(entry.reveal_round, r.reveal_round)

    def test_model_output_that_is_not_a_number_falls_back(self):
        class Nan:
            def predict(self, targets, _w):
                return {int(lead): (float("nan"),) * 3 for lead in targets.lead}
        _, loop = self.miner()
        loop.predictor = Nan()
        self.world.clock.t = rounds.Round(START + 10 * 3600).close - 120
        self.assertEqual(loop.tick(self.world.clock.t), "bar")

    def test_validator_loop_takes_and_opens_the_miners_round(self):
        _, miner = self.miner()
        ledger = Ledger(f"{self.tmp.name}/l.db")
        self.addCleanup(ledger.close)
        loop = runtime.ValidatorLoop(V.Validator(self.world.chain, ledger, 1, ALPHAS), miner.inputs)
        loop.collect = lambda now: None
        r = rounds.Round(START + 10 * 3600)
        for now in (r.close - 120, r.close + 30, r.reveal + 30):
            self.world.clock.t = now
            miner.tick(now) if now < r.close else loop.tick(now)
        self.assertEqual(ledger.round_status(r.boundary), "taken")
        self.assertGreater(ledger.db.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0], 0)

    def test_one_days_weights_replay_from_the_ledger(self):
        ledger = Ledger(f"{self.tmp.name}/l.db")
        self.addCleanup(ledger.close)
        val = V.Validator(self.world.chain, ledger, 1, ALPHAS)
        n = self.world.chain.register("good")
        import numpy as np
        rng = np.random.default_rng(1)
        now = play(self.world, val, {n: lambda b: self.world.answer(b, 100, rng)})
        val.set_weights(now)
        from datetime import datetime, timezone
        day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
        self.assertEqual([same for _, same in replay(ledger, day)], [True])


if __name__ == "__main__":
    unittest.main()
