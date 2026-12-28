import os
import tempfile
import unittest
from pathlib import Path

from sunbar.inputs import cached_archive

CSV = ("DATE_GMT,TIME_GMT,EMBEDDED_SOLAR_FORECAST,Forecast_Datetime\n"
       "2026-12-27T00:00:00,12:00:00,3000,2026-12-27T08:00:00\n"
       "2026-12-30T00:00:00,12:00:00,2000,2026-12-27T08:00:00\n")


class ArchiveCache(unittest.TestCase):
    def test_far_ahead_issues_are_dropped_and_the_cache_follows_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "neso_embedded_archive_2026.csv"
            path.write_text(CSV)
            self.assertEqual(list(cached_archive(path).N), [3000])
            self.assertEqual(list(cached_archive(path).N), [3000])
            path.write_text(CSV.replace("3000", "3100"))
            os.utime(path, (1, 1))
            self.assertEqual(list(cached_archive(path).N), [3100])


if __name__ == "__main__":
    unittest.main()
