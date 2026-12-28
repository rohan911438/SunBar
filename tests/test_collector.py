import json
import tempfile
import unittest
from datetime import datetime, timezone

from sunbar import collector, sources

NESO = (b"DATE_GMT,TIME_GMT,EMBEDDED_SOLAR_FORECAST\n"
        b"2026-12-27T00:00:00,12:00,3000\n2026-12-27T00:00:00,12:30,3100\n")
PV = json.dumps({"meta": ["gsp_id", "datetime_gmt", "generation_mw", "capacity_mwp"],
                 "data": [[0, "2026-12-27T12:30:00Z", 3200.0, 23000.0],
                          [0, "2026-12-27T12:00:00Z", 3100.0, 23000.0]]}).encode()
PACKAGE = json.dumps({"result": {"resources": [
    {"name": "embedded_solar_and_wind_forecast", "path": "https://example.test/f.csv"}]}}).encode()


def fake(url):
    if url == sources.NESO_PACKAGE:
        return PACKAGE
    return NESO if url.endswith("f.csv") else PV


class Collector(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = collector.Store(self.tmp.name)

    def test_snapshot_is_recorded_with_hash_and_time(self):
        self.assertEqual(collector.collect_once(self.store, fake), {})
        entries = self.store.entries()
        self.assertEqual([e["kind"] for e in entries], ["pvlive", "neso"])
        self.assertTrue(all(len(e["sha256"]) == 64 and e["fetched_at"] for e in entries))
        self.assertEqual(self.store.verify(), [])

    def test_unchanged_file_keeps_its_first_seen_time(self):
        self.store.add("neso", NESO, "u", datetime(2026, 12, 27, 9, tzinfo=timezone.utc))
        self.store.add("neso", NESO, "u", datetime(2026, 12, 27, 11, tzinfo=timezone.utc))
        frames = list(self.store.neso_frames())
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].issued.iloc[0].hour, 9)

    def test_one_source_failing_does_not_stop_the_other(self):
        def broken(url):
            if "pvlive" in url:
                raise OSError("down")
            return fake(url)
        errors = collector.collect_once(self.store, broken)
        self.assertEqual(list(errors), ["pvlive"])
        self.assertEqual([e["kind"] for e in self.store.entries()], ["neso"])

    def test_error_page_is_not_stored(self):
        errors = collector.collect_once(self.store, lambda u: PACKAGE if u == sources.NESO_PACKAGE else b"<html>")
        self.assertEqual(sorted(errors), ["neso", "pvlive"])
        self.assertEqual(self.store.entries(), [])

    def test_tampering_is_detected(self):
        entry = self.store.add("neso", NESO, "u")
        (self.store.root / entry["file"]).write_bytes(NESO + b"x")
        self.assertEqual(self.store.verify(), [entry["file"]])

    def test_torn_index_line_is_skipped(self):
        self.store.add("neso", NESO, "u")
        with open(self.store.index, "a") as fh:
            fh.write('{"kind": "ne')
        self.assertEqual(len(self.store.entries()), 1)

    def test_back_off_then_give_up(self):
        waits = []

        def dead(*_a, **_k):
            raise OSError("no network")
        with self.assertRaises(OSError):
            sources.get("https://example.test", tries=3, wait=1, opener=dead, sleep=waits.append)
        self.assertEqual(waits, [1, 2])


if __name__ == "__main__":
    unittest.main()
