import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

import numpy as np

from sunbar import feed, rounds, validator as V
from sunbar.ledger import Ledger
from tests.test_validator import play
from tests.world import ALPHAS, World


class Feed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = f"{cls.tmp.name}/l.db"
        world = World()
        ledger = Ledger(cls.path)
        val = V.Validator(world.chain, ledger, 1, ALPHAS)
        n = world.chain.register("good")
        rng = np.random.default_rng(1)
        cls.now = play(world, val, {n: lambda b: world.answer(b, 100, rng)})
        val.set_weights(cls.now)
        # one more round after the weights exist, so miners are served
        cls.boundary = (cls.now // 86400 + 1) * 86400 + 10 * 3600
        world.clock.t = cls.boundary - 20 * 60
        world.commit(n, cls.boundary, world.answer(cls.boundary, 100, rng))
        world.clock.t = cls.boundary - 14 * 60
        val.take_round(cls.boundary, world.clock.t, world.forecasts, world.actuals)
        world.clock.t = cls.boundary - 9 * 60
        val.open_entries(world.clock.t)
        ledger.close()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, fn, *args):
        db = feed.connect(self.path)
        try:
            return fn(db, *args)
        finally:
            db.close()

    def test_serves_miners_when_one_qualifies(self):
        out = self.read(feed.solar, self.boundary)
        self.assertEqual(out["boundary"], feed.iso(self.boundary))
        self.assertTrue(all(h["source"] == "miners" and h["miners_used"] == 1 for h in out["horizons"]))

    def test_sealed_round_is_not_shown(self):
        out = self.read(feed.solar, rounds.Round(self.boundary).reveal - 1)
        self.assertNotEqual(out["round"], rounds.Round(self.boundary).id)

    def test_says_so_when_no_miner_qualifies(self):
        out = self.read(feed.solar, rounds.Round(self.boundary - 6 * 86400).reveal + 1)
        first = self.read(lambda db: db.execute("SELECT MIN(run_at) FROM runs").fetchone()[0])
        self.assertLess(0, first)
        db = feed.connect(self.path)
        item = db.execute("SELECT * FROM items ORDER BY boundary LIMIT 1").fetchone()
        *_, used = feed.served(db, item["boundary"], item["lead"], (item["b10"], item["b50"], item["b90"]))
        db.close()
        self.assertEqual(used, 0)
        self.assertIn("credits", out)

    def test_scorecard_matches_the_ledger(self):
        card = self.read(feed.scorecard)
        n, neso = self.read(lambda db: db.execute(
            "SELECT COUNT(*), AVG(ABS(y-neso)) FROM items WHERE y IS NOT NULL").fetchone()[:])
        self.assertEqual(sum(d["items"] for d in card["days"]), n)
        total = sum(d["mae_neso_mw"] * d["items"] for d in card["days"]) / n
        self.assertAlmostEqual(total, neso, delta=1)

    def test_http_is_read_only_and_hides_directories(self):
        web = tempfile.TemporaryDirectory()
        self.addCleanup(web.cleanup)
        srv = feed.server(self.path, port=0, web=web.name, live=f"{self.tmp.name}/live")
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        with urllib.request.urlopen(f"{base}/scorecard", timeout=10) as r:
            self.assertIn("days", json.load(r))
        for request in (urllib.request.Request(f"{base}/solar", data=b"x", method="POST"),
                        urllib.request.Request(f"{base}/")):
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(request, timeout=10)


class NeverNegative(unittest.TestCase):
    def test_a_low_quantile_below_zero_is_served_as_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(f"{tmp}/l.db")
            ledger.close()
            db = feed.connect(f"{tmp}/l.db")
            self.assertEqual(feed.served(db, 1800 * 1000, 1, (-109.0, 579.0, 908.0))[:3], (0.0, 579.0, 908.0))
            db.close()


class Corrected(unittest.TestCase):
    """What is served must be what was scored, not the raw numbers a miner sent."""

    def test_a_miner_sending_a_tenth_is_served_corrected(self):
        with tempfile.TemporaryDirectory() as tmp:
            world = World()
            ledger = Ledger(f"{tmp}/l.db")
            val = V.Validator(world.chain, ledger, 1, ALPHAS)
            n = world.chain.register("tenth")
            rng = np.random.default_rng(1)

            def tenth(b):
                return {lead: tuple(v / 10 for v in q) for lead, q in world.answer(b, 100, rng).items()}

            run = val.set_weights(play(world, val, {n: tenth}))
            self.assertIn("tenth", run["weights"])
            ledger.close()
            db = feed.connect(f"{tmp}/l.db")
            when = run["run_at"]
            row = db.execute("SELECT i.*, f.q50 raw FROM items i JOIN forecasts f ON f.boundary=i.boundary"
                             " AND f.lead=i.lead ORDER BY i.boundary DESC LIMIT 1").fetchone()
            db.execute("SELECT 1")
            served = feed.served(db, row["boundary"], row["lead"], (row["b10"], row["b50"], row["b90"]), at=when)
            db.close()
            self.assertEqual(served[3], 1)
            self.assertLess(abs(served[1] - row["y"]), 0.2 * row["y"])
            self.assertGreater(abs(row["raw"] - row["y"]), 0.8 * row["y"])


if __name__ == "__main__":
    unittest.main()
