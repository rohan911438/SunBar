"""History from data/ plus the collector's live snapshots, as the two tables the bar needs."""
import json
import os
import pathlib

import pandas as pd

from . import data
from .collector import Store


def cached_archive(path):
    """read_neso_recent, remembered in data/cache/ until the source file changes."""
    stat = path.stat()
    cache = path.parent / "cache" / f"{path.stem}-{stat.st_size}-{int(stat.st_mtime)}.pkl"
    if cache.exists():
        return pd.read_pickle(cache)          # our own file, written below
    f = data.read_neso_recent(path)
    cache.parent.mkdir(exist_ok=True)
    tmp = cache.with_name(f"{cache.name}.{os.getpid()}")
    f.to_pickle(tmp)
    tmp.replace(cache)
    return f


class Inputs:
    def __init__(self, data_dir="data", live_root=None, since="2025-06-01"):
        self.data_dir = pathlib.Path(data_dir)
        self.store = Store(live_root or self.data_dir / "live")
        since = pd.Timestamp(since, tz="UTC")
        archives = sorted(self.data_dir.glob("neso_embedded_archive_20*.csv"))
        frames = [cached_archive(p) for p in archives if int(p.stem[-4:]) >= since.year]
        self._history = [f[f.end >= since] for f in frames]
        self._rows = []
        for p in sorted(self.data_dir.glob("pvlive_20*.json")):
            if int(p.stem[-4:]) >= since.year:
                self._rows += data.pvlive_rows(json.loads(p.read_text()))[::-1]
        if not self._history or not self._rows:
            raise FileNotFoundError(f"no history in {self.data_dir}; run scripts/download_data.sh")

    def load(self):
        """(forecasts, actuals) including everything collected so far."""
        live = list(self.store.neso_frames())
        forecasts = data.join_neso(self._history + live)
        actuals = data.pvlive_frame(self._rows + self.store.pvlive_rows())
        return forecasts, actuals
