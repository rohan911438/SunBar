"""Run the payout rule on real 2025 data with honest and dishonest miners.

Needs the weather files of replay_v3.py and its results. Forecasts and truth are real; the miners are ours.

The payout floor is set on July-December 2024, then 2025 is scored. The first rule, the 25th
percentile of the accepted miners' summed score, gave 0 because most evaluations accept nobody;
it was changed to the 25th percentile over evaluations that accept someone, before any 2025 run.
"""
import json, pathlib, sys

import numpy as np, pandas as pd

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parent.parent)]
import replay as R
import replay_v2 as V
import replay_v3 as V3
from sunbar.scoring import Config, allocate, public_factors

COPIES, EVERY, WINDOW = 20, 3, 30


MONTHS = [f"2024-{m:02d}" for m in range(5, 13)] + [f"2025-{m:02d}" for m in range(1, 13)]


def second_miner(d, w):
    """An honest miner with no weather data: lags and the NESO figure only."""
    X = R.features(d, w, use_weather=False)
    med = V.median_walk(d, X, MONTHS, 15, 500, 400)
    return V.add_range(d, pd.Series(med, index=d.index), 0.5)


def first_miner(d, w):
    """The five-weather-model miner with the settings replay_v3 chose on 2024."""
    best = json.loads((R.ROOT / "results" / "replay_v3_results.json").read_text())["chosen_on_2024"]
    X = V3.extra_features(d, V.features(d, w), V3.per_model())
    med = V.median_walk(d, X, MONTHS, best["leaves"], best["min_leaf"], best["rounds"])
    return V.add_range(d, pd.Series(med, index=d.index), best["shrink"])


def cast(d, good, other):
    """The miners of one period: two honest ones and every trick."""
    y, bar = d.y.to_numpy(), d[["b10", "b50", "b90"]].to_numpy()
    rng = np.random.default_rng(0)
    noise = 0.1 * float(np.abs(y - good[:, 1]).mean())
    miners = {"weather_model": good, "no_weather_model": other, "echo_bar": bar.copy(),
              "widened": good + np.array([-200.0, 0, 200.0]), "shifted": good + 100.0, "exact_copy": good.copy(),
              "shifted_down": good - 100.0, "scaled": good * 1.05, "blended": 0.7 * good + 0.3 * bar,
              # 10:00 to 14:00 UTC only: the one trick the calibration does not cancel exactly
              "midday_shift": good + 150.0 * d.slot.between(20, 27).to_numpy()[:, None]}
    # the same kind of edit at other hours and at one horizon
    miners["evening_shift"] = good + 150.0 * d.slot.between(28, 35).to_numpy()[:, None]
    miners["lead_shift"] = good + 150.0 * (d.lead == 1).to_numpy()[:, None]
    for i in range(COPIES):
        miners[f"noisy_copy_{i}"] = good + rng.normal(0, noise, (len(y), 1))
    return y, bar, miners, noise


def windows(d, y, bar, miners, cfg):
    """Every evaluation: (weights, withheld, summed score of accepted miners)."""
    day = ((d.day - d.day.min()) / pd.Timedelta("1D")).astype(int).to_numpy()
    order = {m: i for i, m in enumerate(miners)}
    for last in range(WINDOW, int(day.max()) + 1, EVERY):
        m = (day > last - WINDOW) & (day <= last)
        if not m.any():
            continue
        w, withheld, _ = allocate(y[m], bar[m], day[m], {k: v[m] for k, v in miners.items()}, order,
                                  seed=last, cfg=cfg,
                                  factors=public_factors(d.slot[m].to_numpy(), d.lead[m].to_numpy()))
        yield w, withheld, sum(w.values()) * max(cfg.payout_floor, 1e-12)


def shares(d, y, bar, miners, cfg):
    groups = {k: [k] for k in ("weather_model", "no_weather_model", "echo_bar", "widened", "shifted", "exact_copy",
                              "shifted_down", "scaled", "blended", "midday_shift", "evening_shift", "lead_shift")}
    groups["noisy_copies"] = [f"noisy_copy_{i}" for i in range(COPIES)]
    total, n = {k: 0.0 for k in [*groups, "withheld"]}, 0
    for w, withheld, _ in windows(d, y, bar, miners, cfg):
        for k, members in groups.items():
            total[k] += sum(w.get(x, 0.0) for x in members)
        total["withheld"] += withheld
        n += 1
    return {k: round(100 * v / n, 1) for k, v in total.items()}, n


def main():
    d, w = R.build()
    d, _ = R.add_bar(d)
    good, other = first_miner(d, w), second_miner(d, w)
    have = ~np.isnan(good).any(axis=1) & ~np.isnan(other).any(axis=1)

    def period(lo, hi):
        keep = have & (d.day >= pd.Timestamp(lo, tz="UTC")).to_numpy() & (d.day < pd.Timestamp(hi, tz="UTC")).to_numpy()
        part = d[keep]
        return part, *cast(part, good[keep], other[keep])

    # calibrate on 2024: with a huge floor no weight reaches it, so the sum of scores is readable
    part, y, bar, miners, _ = period("2024-07-01", "2025-01-01")
    sums = [s for *_, s in windows(part, y, bar, miners, Config(payout_floor=10.0))]
    floor = round(float(np.percentile([v for v in sums if v > 0], 25)), 4)
    print("floor from 2024:", floor, "sums", [round(v, 4) for v in sums], flush=True)

    out = {"copies": COPIES, "window_days": WINDOW, "payout_floor_from_2024": floor,
           "score_sums_2024": [round(v, 4) for v in sums],
           "evaluations_2024_accepting_nobody": sum(v == 0 for v in sums), "runs": {}}
    cfgs = (("before_hardening", Config(calibrate=False, payout_floor=0.05)),
            ("median_only_old_floor", Config(payout_floor=0.05)),
            ("median_only_new_floor", Config(payout_floor=floor)),
            ("new_without_grouping", Config(payout_floor=floor, group_distance=0.0)))
    periods = (("2024_h2", "2024-07-01", "2025-01-01"), ("2025", "2025-01-01", "2026-01-01"))
    for name, lo, hi in periods[:1] if "--2024-only" in sys.argv else periods:
        part, y, bar, miners, noise = period(lo, hi)
        out["runs"][name] = {}
        for label, cfg in cfgs:
            out["runs"][name][label], n = shares(part, y, bar, miners, cfg)
            print(name, label, out["runs"][name][label], flush=True)
        out["runs"][name]["evaluations"], out["runs"][name]["noise_mw"] = n, round(noise, 1)
    out_path = R.ROOT / ("data/simulate_2024_only.json" if "--2024-only" in sys.argv else "results/simulate_results.json")
    out_path.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
