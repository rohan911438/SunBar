import gzip
import sqlite3
import tempfile
import unittest

import pandas as pd

from deploy import node, seed
from sunbar import data
from sunbar.ledger import Ledger
from tests.test_deploy import Memory

NOW = 1_800_000_000


def tables():
    end = pd.date_range(pd.Timestamp(NOW, unit="s", tz="UTC") - pd.Timedelta(days=200), periods=200, freq="D")
    f = data.join_neso([pd.DataFrame({"end": end, "issued": end - pd.Timedelta("2h"), "N": range(200)})])
    a = data.pvlive_frame([(t.isoformat(), i, 20000) for i, t in enumerate(end)])
    return f, a


class State(unittest.TestCase):
    def test_history_survives_packing_and_is_trimmed(self):
        f, a = tables()
        g, b = node.unpack_history(node.pack_history(f, a, now=NOW))
        cut = pd.Timestamp(NOW, unit="s", tz="UTC") - pd.Timedelta(days=node.KEEP_DAYS)
        pd.testing.assert_frame_equal(g.reset_index(drop=True), f[f.end >= cut].reset_index(drop=True))
        pd.testing.assert_frame_equal(b, a[a.index >= cut], check_freq=False, check_index_type=False)

    def test_new_snapshots_are_kept_after_compacting(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = pd.Timestamp.now(tz="UTC").floor("30min")
            f = data.join_neso([pd.DataFrame({"end": [now], "issued": [now - pd.Timedelta("1h")], "N": [5.0]})])
            a = data.pvlive_frame([(now.isoformat(), 1.0, 20000.0)])
            inputs = node.History(node.pack_history(f, a), f"{tmp}/live")
            inputs.base = (f, pd.concat([a, data.pvlive_frame([(now.isoformat(), 2.0, 20000.0)])])
                           .loc[lambda x: ~x.index.duplicated(keep="last")])
            blob = inputs.compact()
            self.assertEqual(node.unpack_history(blob)[1].y.tolist(), [2.0])
            self.assertEqual(len(inputs.load()[0]), 1)

    def test_ledger_comes_back_after_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(f"{tmp}/a.db")
            ledger.add_round(1800, 5, "taken", items=[(1, 3600, 1.0, 1.0, 2.0, 3.0, 9.0)])
            store = Memory()
            node.save_ledger(f"{tmp}/a.db", store)
            ledger.close()
            node.restore_ledger(f"{tmp}/b.db", store.get_state("ledger"))
            back = Ledger(f"{tmp}/b.db")
            self.assertEqual(back.round_status(1800), "taken")
            back.close()
            db = sqlite3.connect(f"{tmp}/c.db")
            db.close()
            self.assertTrue(gzip.decompress(seed.ledger_blob(f"{tmp}/a.db")).startswith(b"SQLite format 3"))

    def test_seeding_never_overwrites(self):
        store = Memory()
        self.assertTrue(store.put_state("ledger", b"first", only_new=True))
        self.assertFalse(store.put_state("ledger", b"second", only_new=True))


if __name__ == "__main__":
    unittest.main()
