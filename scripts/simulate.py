"""Run the payout rule on real 2025 data with honest and dishonest miners.

Needs the files written by replay_v2.py. Forecasts and truth are real; the miners are ours.
"""
import json, pathlib, sys
from dataclasses import replace

import numpy as np, pandas as pd

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parent.parent)]
import replay as R
import replay_v2 as V
from sunbar.scoring import Config, allocate

COPIES, EVERY, WINDOW = 20, 3, 30


def second_miner(d):
    """An honest miner with no weather data: lags and the NESO figure only."""
    _, w = R.build()
    X = R.features(d, w, use_weather=False)
    months = [f"2024-{m:02d}" for m in (11, 12)] + [f"2025-{m:02d}" for m in range(1, 13)]
    med = V.median_walk(d, X, months, 15, 500, 400)
    return V.add_range(d, pd.Series(med, index=d.index), 0.5)


def main():
    d = pd.read_pickle(R.ROOT / "data" / "replay_items.pkl")
    good = np.load(R.ROOT / "data" / "q_model.npy")
    other = second_miner(d)
    keep = ((d.day.dt.year == 2025) & ~np.isnan(good).any(axis=1) & ~np.isnan(other).any(axis=1)).to_numpy()
    d, good, other = d[keep], good[keep], other[keep]
    y, bar = d.y.to_numpy(), d[["b10", "b50", "b90"]].to_numpy()
    day = ((d.day - d.day.min()) / pd.Timedelta("1D")).astype(int).to_numpy()

    rng = np.random.default_rng(0)
    noise = 0.1 * float(np.abs(y - good[:, 1]).mean())
    miners = {"weather_model": good, "no_weather_model": other, "echo_bar": bar.copy(),
              "widened": good + np.array([-200.0, 0, 200.0]), "exact_copy": good.copy()}
    for i in range(COPIES):
        miners[f"noisy_copy_{i}"] = good + rng.normal(0, noise, (len(y), 1))
    order = {m: i for i, m in enumerate(miners)}

    groups = {"weather_model": ["weather_model"], "no_weather_model": ["no_weather_model"], "echo_bar": ["echo_bar"],
              "widened": ["widened"], "exact_copy": ["exact_copy"], "noisy_copies": [f"noisy_copy_{i}" for i in range(COPIES)]}
    out = {"noise_mw": round(noise, 1), "copies": COPIES, "window_days": WINDOW, "runs": {}}
    for label, cfg in (("with_grouping", Config()), ("without_grouping", replace(Config(), group_distance=0.0))):
        shares, n = {k: 0.0 for k in [*groups, "withheld"]}, 0
        for last in range(WINDOW, int(day.max()) + 1, EVERY):
            m = (day > last - WINDOW) & (day <= last)
            if not m.any():
                continue
            w, withheld, _ = allocate(y[m], bar[m], day[m], {k: v[m] for k, v in miners.items()}, order, seed=last, cfg=cfg)
            for k, members in groups.items():
                shares[k] += sum(w.get(x, 0.0) for x in members)
            shares["withheld"] += withheld
            n += 1
        out["runs"][label] = {k: round(100 * v / n, 1) for k, v in shares.items()}
        out["evaluations"] = n
        print(label, out["runs"][label], flush=True)
    (R.ROOT / "results" / "simulate_results.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
