"""Second attempt, disclosed as such. Settings are chosen on Jul-Dec 2024 only; 2025 is then scored once.

Model: a small LightGBM corrects the bar's median (walk-forward, retrained monthly); the range comes
from the model's own recent errors, so it cannot be narrower than what it has actually achieved.
"""
import json, pathlib
import numpy as np, pandas as pd, lightgbm as lgb
import replay as R

ROOT = R.ROOT


def features(d, w):
    X = R.features(d, w)
    last = d.end - pd.to_timedelta(d.lead * 60 + 90, unit="min")
    X["rad2"] = w.reindex(d.end + pd.Timedelta(minutes=15)).rad.to_numpy()
    X["rad_last"] = w.reindex(last + pd.Timedelta(minutes=15)).rad.to_numpy()
    X["clear_gap"] = (d.y_last / d.cap).to_numpy() - X.rad_last / 1000
    X["expected"] = (d.y_last / d.cap).to_numpy() * X.rad2 / (X.rad_last + 20) - (d.b50 / d.cap).to_numpy()
    X["b50"] = d.b50 / d.cap
    return X


def median_walk(d, X, months, leaves, min_leaf, rounds):
    """Walk-forward median correction, expressed relative to the NESO figure."""
    out = np.full(len(d), np.nan)
    z = (d.y - d.b50) / d.N
    key = d.day.dt.strftime("%Y-%m")
    for mon in months:
        start = pd.Timestamp(mon + "-01", tz="UTC")
        tr, te = (d.day < start - pd.Timedelta("5D")).to_numpy(), (key == mon).to_numpy()
        m = lgb.train(dict(objective="mae", num_leaves=leaves, learning_rate=0.02, min_data_in_leaf=min_leaf,
                           feature_fraction=0.8, lambda_l2=5.0, verbosity=-1, seed=0), lgb.Dataset(X[tr], z[tr]), rounds)
        out[te] = d.b50[te] + d.N[te] * m.predict(X[te])
    return out


def add_range(d, med, shrink):
    """q50 = bar + shrink*(model - bar); q10/q90 from that forecast's past 60 days of errors."""
    f = d[["lead", "slot", "day", "N", "y", "cap"]].copy()
    f["q50"] = d.b50 + shrink * (med - d.b50)
    f["e"] = (f.y - f.q50) / f.N
    f = f.sort_values(["lead", "slot", "day"])
    g = f.groupby(["lead", "slot"]).e
    for t in R.TAUS:
        f[t] = g.transform(lambda s: s.rolling(60, min_periods=15).quantile(t).shift(1))
    f = f.sort_index()
    q = np.stack([f.q50 + f.N * f[t] for t in R.TAUS], axis=1)
    return np.clip(np.sort(q, axis=1), 0, f.cap.to_numpy()[:, None])


def main():
    d, w = R.build()
    d, _ = R.add_bar(d)
    X = features(d, w)
    y, bar = d.y.to_numpy(), d[["b10", "b50", "b90"]].to_numpy()
    lb = R.pinball(y, bar)
    month = d.day.dt.strftime("%Y-%m")
    val_months = [f"2024-{m:02d}" for m in range(5, 13)]
    scored = month.isin([f"2024-{m:02d}" for m in range(7, 13)]).to_numpy()

    trials = []
    for leaves, min_leaf, rounds in ((7, 800, 500), (15, 500, 400), (15, 500, 800)):
        med = median_walk(d, X, val_months, leaves, min_leaf, rounds)
        for shrink in (0.5, 0.75, 1.0):
            q = add_range(d, pd.Series(med, index=d.index), shrink)
            ok = scored & ~np.isnan(q).any(axis=1)
            s = [float(1 - R.pinball(y[m], q[m]).mean() / lb[m].mean()) for h in R.LEADS
                 for m in [ok & (d.lead == h).to_numpy()]]
            trials.append({"leaves": leaves, "min_leaf": min_leaf, "rounds": rounds, "shrink": shrink,
                           "val_skill_by_lead": [round(100 * v, 2) for v in s], "val_mean": round(100 * float(np.mean(s)), 2)})
            print(trials[-1], flush=True)
    best = max(trials, key=lambda t: t["val_mean"])
    print("chosen on 2024:", best, flush=True)

    months25 = [f"2024-{m:02d}" for m in (11, 12)] + [f"2025-{m:02d}" for m in range(1, 13)]
    med = median_walk(d, X, months25, best["leaves"], best["min_leaf"], best["rounds"])
    q = add_range(d, pd.Series(med, index=d.index), best["shrink"])
    test = (d.day.dt.year == 2025).to_numpy() & ~np.isnan(q).any(axis=1)
    winter = d.day.dt.month.isin([11, 12, 1, 2]).to_numpy()
    lm = R.pinball(y, np.nan_to_num(q))
    rng = np.random.default_rng(1)
    res = {"trials": trials, "chosen": best, "leads": {}}
    for h in R.LEADS:
        m = test & (d.lead == h).to_numpy()
        S, lo = R.skill(lb[m], lm[m], d.day[m].to_numpy(), rng)
        Sw, low = R.skill(lb[m & winter], lm[m & winter], d.day[m & winter].to_numpy(), rng)
        mae = lambda p: round(float(np.abs(y[m] - p[m]).mean()), 1)
        res["leads"][h] = {"n": int(m.sum()), "mae_neso": mae(d.N.to_numpy()), "mae_bar": mae(bar[:, 1]), "mae_model": mae(q[:, 1]),
                           "pin_bar": round(float(lb[m].mean()), 1), "pin_model": round(float(lm[m].mean()), 1),
                           "skill": round(100 * S, 2), "skill_lo": round(100 * lo, 2),
                           "winter_skill": round(100 * Sw, 2), "winter_lo": round(100 * low, 2),
                           "cover_bar": round(100 * float(((y[m] >= bar[m, 0]) & (y[m] <= bar[m, 2])).mean()), 1),
                           "cover_model": round(100 * float(((y[m] >= q[m, 0]) & (y[m] <= q[m, 2])).mean()), 1)}
        print(h, res["leads"][h], flush=True)
    (ROOT / "results" / "replay_v2_results.json").write_text(json.dumps(res, indent=1))
    np.save(ROOT / "data" / "q_model.npy", q)
    d.to_pickle(ROOT / "data" / "replay_items.pkl")


if __name__ == "__main__":
    main()
