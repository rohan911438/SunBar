"""Historical replay: does a simple model beat the bar? Train 2024, test 2025 (one run, fixed settings)."""
import json, pathlib, sys
import numpy as np, pandas as pd, lightgbm as lgb

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sunbar import bar as B, data

D = ROOT / "data"
LEADS = B.LEADS
TAUS = B.TAUS
M = pd.Timedelta("1min")


def neso():
    return data.join_neso(data.read_neso(D / f"neso_embedded_archive_{y}.csv") for y in (2024, 2025))


def pvlive():
    return data.read_pvlive(D / f"pvlive_{y}.json" for y in (2024, 2025, 2026))


def weather():
    frames = []
    for i in range(1, 9):
        h = json.load(open(D / f"weather_{i}.json"))["hourly"]
        t = pd.to_datetime(h["time"], utc=True)
        frames.append(pd.DataFrame({"rad": h["shortwave_radiation_previous_day1"],
                                    "cloud": h["cloud_cover_previous_day1"],
                                    "temp": h["temperature_2m_previous_day1"]}, index=t, dtype="float64"))
    w = pd.DataFrame({
        "rad": sum(f.rad for f in frames) / 8, "rad_sd": pd.concat([f.rad for f in frames], axis=1).std(axis=1),
        "cloud": sum(f.cloud for f in frames) / 8, "temp": sum(f.temp for f in frames) / 8})
    half = pd.date_range(w.index[0], w.index[-1], freq="15min")
    return w.reindex(half).interpolate(limit=4)


def build():
    f, a, w = neso(), pvlive(), weather()
    ends = pd.date_range("2024-01-02", "2025-12-31 23:30", freq="30min", tz="UTC")
    return B.build_items(f, a, ends), w


def add_bar(d):
    alphas = B.fit_alphas(d, d.day.dt.year == 2024)
    return B.add_bar(d, alphas), alphas


def features(d, w, use_weather=True):
    mid = d.end - 15 * M
    X = pd.DataFrame({
        "lead": d.lead, "slot": d.slot, "doy_s": np.sin(2 * np.pi * d.end.dt.dayofyear / 365),
        "doy_c": np.cos(2 * np.pi * d.end.dt.dayofyear / 365), "N": d.N / d.cap, "r14": d.r14,
        "delta": d.delta / d.cap, "last": d.y_last / d.cap, "age": d.age,
        "width": (d.b90 - d.b10) / d.N})
    if use_weather:
        v = w.reindex(mid)
        for c in ("rad", "rad_sd", "cloud", "temp"):
            X[c] = v[c].to_numpy()
        X["rad_vs_N"] = X.rad / 1000 - X.N
    return X


def fit_predict(d, X, train, seed=0, objective_rounds=600):
    z = (d.y - d.b50) / d.N
    q = np.zeros((len(d), 3))
    for j, t in enumerate(TAUS):
        model = lgb.train(dict(objective="quantile", alpha=t, num_leaves=31, learning_rate=0.03,
                               min_data_in_leaf=200, feature_fraction=0.9, seed=seed, verbosity=-1),
                          lgb.Dataset(X[train], z[train]), objective_rounds)
        q[:, j] = d.b50 + d.N * model.predict(X)
    q = np.clip(np.sort(q, axis=1), 0, d.cap.to_numpy()[:, None])
    return q


def pinball(y, q):
    e = y[:, None] - q
    t = np.array(TAUS)
    return np.maximum(t * e, (t - 1) * e).mean(axis=1)


def skill(lb, lm, day, rng):
    g = pd.DataFrame({"day": day, "g": lb - lm, "b": lb}).groupby("day").sum()
    idx = rng.integers(0, len(g), (1000, len(g)))
    boot = g.g.to_numpy()[idx].sum(1) / g.b.to_numpy()[idx].sum(1)
    return float(g.g.sum() / g.b.sum()), float(np.percentile(boot, 20))


def main():
    d, w = build()
    d, alphas = add_bar(d)
    train = (d.day.dt.year == 2024).to_numpy()
    test = (d.day.dt.year == 2025).to_numpy()
    q = fit_predict(d, features(d, w), train)
    bar = d[["b10", "b50", "b90"]].to_numpy()
    y = d.y.to_numpy()
    lb, lm = pinball(y, bar), pinball(y, q)
    winter = d.day.dt.month.isin([11, 12, 1, 2]).to_numpy()
    rng = np.random.default_rng(1)
    res = {"alphas": alphas, "train_items": int(train.sum()), "test_items": int(test.sum()),
           "test_days": int(d.day[test].nunique()), "leads": {}}
    for h in LEADS:
        m = test & (d.lead == h).to_numpy()
        S, lo = skill(lb[m], lm[m], d.day[m].to_numpy(), rng)
        Sw, low = skill(lb[m & winter], lm[m & winter], d.day[m & winter].to_numpy(), rng)
        mae = lambda pred: round(float(np.abs(y[m] - pred[m]).mean()), 1)
        res["leads"][h] = {
            "n": int(m.sum()), "mae_neso": mae(d.N.to_numpy()), "mae_ratio": mae((d.r14 * d.N).to_numpy()),
            "mae_bar": mae(bar[:, 1]), "mae_model": mae(q[:, 1]),
            "pin_bar": round(float(lb[m].mean()), 1), "pin_model": round(float(lm[m].mean()), 1),
            "skill": round(100 * S, 1), "skill_lo": round(100 * lo, 1),
            "winter_skill": round(100 * Sw, 1), "winter_lo": round(100 * low, 1),
            "cover_bar": round(100 * float(((y[m] >= bar[m, 0]) & (y[m] <= bar[m, 2])).mean()), 1),
            "cover_model": round(100 * float(((y[m] >= q[m, 0]) & (y[m] <= q[m, 2])).mean()), 1)}
    cap = d.groupby(d.end.dt.year).cap.max()
    res["capacity_mwp"] = {int(k): round(float(v)) for k, v in cap.items()}
    res["items_per_day_dec"] = float(d[(d.lead == 1) & (d.day.dt.month == 12)].groupby("day").size().mean())
    res["items_per_day_jun"] = float(d[(d.lead == 1) & (d.day.dt.month == 6)].groupby("day").size().mean())
    res["weather_missing_pct"] = round(100 * float(features(d, w).rad.isna().mean()), 1)
    (ROOT / "results" / "replay_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
