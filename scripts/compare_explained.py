"""How close to "earlier miners plus public facts" counts as explained? Jul-Dec 2024 ONLY.
Rule fixed before running: lowest total share to copies, then highest share to honest miners."""
import pickle
import sys
import time

sys.path[:0] = ["scripts", "."]
import numpy as np
import pandas as pd

import replay as R
import simulate as S
from sunbar.scoring import Config

cache = R.ROOT / "data" / "sim_2024_v2.pkl"
if cache.exists():
    part, y, bar, miners = pickle.load(open(cache, "rb"))
else:
    d, w = R.build()
    d, _ = R.add_bar(d)
    good, other = S.first_miner(d, w), S.second_miner(d, w)
    keep = (~np.isnan(good).any(axis=1) & ~np.isnan(other).any(axis=1)
            & (d.day >= pd.Timestamp("2024-07-01", tz="UTC")).to_numpy()
            & (d.day < pd.Timestamp("2025-01-01", tz="UTC")).to_numpy())
    part = d[keep]
    y, bar, miners, _ = S.cast(part, good[keep], other[keep])
    pickle.dump((part, y, bar, miners), open(cache, "wb"))
    print("miners cached", flush=True)

HONEST = ("weather_model", "no_weather_model")
for distance in (float(a) for a in (sys.argv[1:] or ("0", "0.01", "0.02", "0.04"))):
    t = time.time()
    sums = [s for *_, s in S.windows(part, y, bar, miners, Config(payout_floor=10.0, explained_distance=distance))]
    floor = round(float(np.percentile([v for v in sums if v > 0], 25)), 4)
    share = S.shares(part, y, bar, miners, Config(payout_floor=floor, explained_distance=distance))[0]
    copies = sum(v for k, v in share.items() if k not in (*HONEST, "withheld"))
    print(f"distance={distance} floor={floor} copies={copies:.1f} honest={sum(share[k] for k in HONEST):.1f}",
          {k: v for k, v in share.items() if v and k != "withheld"}, f"[{time.time() - t:.0f}s]", flush=True)
