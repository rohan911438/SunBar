"""Compare calibration variants on Jul-Dec 2024 ONLY.
Rule fixed before running: lowest total share to copies, then highest share to honest miners."""
import pathlib, pickle, sys, time
sys.path[:0] = ["scripts", "."]
import numpy as np, pandas as pd
import replay as R, simulate as S
from sunbar import scoring
from sunbar.scoring import Config

cache = pathlib.Path("data/sim_2024.pkl")
if cache.exists():
    part, y, bar, miners = pickle.load(open(cache, "rb"))
else:
    d, w = R.build(); d, _ = R.add_bar(d)
    good, other = S.first_miner(d, w), S.second_miner(d, w)
    keep = (~np.isnan(good).any(axis=1) & ~np.isnan(other).any(axis=1)
            & (d.day >= pd.Timestamp("2024-07-01", tz="UTC")).to_numpy() & (d.day < pd.Timestamp("2025-01-01", tz="UTC")).to_numpy())
    part = d[keep]
    y, bar, miners, _ = S.cast(part, good[keep], other[keep])
    pickle.dump((part, y, bar, miners), open(cache, "wb"))
    print("miners cached", flush=True)

def width(b): return np.maximum(b[:, 2] - b[:, 0], 1.0)
def both(m, b): return np.stack([np.ones(len(m)), m / 1000, b[:, 1] / 1000, width(b) / 1000], axis=1)
DESIGNS = {
    "mid+bar+width": both,
    "mid+bar": lambda m, b: np.stack([np.ones(len(m)), m / 1000, b[:, 1] / 1000], axis=1),
    "mid+width": lambda m, b: np.stack([np.ones(len(m)), m / 1000, width(b) / 1000], axis=1),
    "mid": scoring._design,            # the one in use
}
HONEST = ("weather_model", "no_weather_model")
for name in (sys.argv[1:] or DESIGNS):
    for dist, marg in ((0.08, 0.003), (0.08, 0.006)):
        t = time.time()
        scoring._design = DESIGNS[name]
        base = dict(group_distance=dist, marginal_floor=marg)
        sums = [s for *_, s in S.windows(part, y, bar, miners, Config(payout_floor=10.0, **base))]
        pos = [v for v in sums if v > 0]
        floor = round(float(np.percentile(pos, 25)), 4) if pos else 0.013
        sh, _ = S.shares(part, y, bar, miners, Config(payout_floor=floor, **base))
        copies = sum(v for k, v in sh.items() if k not in (*HONEST, "withheld"))
        honest = sum(sh[k] for k in HONEST)
        print(f"{name:14s} dist={dist} marg={marg} floor={floor} copies={copies:.1f} honest={honest:.1f} "
              + str({k: v for k, v in sh.items() if v and k != 'withheld'}), f"[{time.time()-t:.0f}s]", flush=True)
