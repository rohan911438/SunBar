"""Historical replay: does a simple model beat the bar? Train 2024, test 2025 (one run, fixed settings)."""
import json, pathlib
import numpy as np, pandas as pd, lightgbm as lgb

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "data"
LEADS = (1, 2, 4, 6)
TAUS = (0.1, 0.5, 0.9)
H = pd.Timedelta("1h")
M = pd.Timedelta("1min")


def neso():
    cols = ["DATE_GMT", "TIME_GMT", "EMBEDDED_SOLAR_FORECAST", "Forecast_Datetime"]
    f = pd.concat(pd.read_csv(D / f"neso_embedded_archive_{y}.csv", usecols=cols) for y in (2024, 2025))
    hm = f.TIME_GMT.str[:5]
    f["end"] = pd.to_datetime(f.DATE_GMT.str[:10], utc=True) + pd.to_timedelta(hm + ":00")
    f["issued"] = pd.to_datetime(f.Forecast_Datetime, utc=True, format="mixed")
    f = f.rename(columns={"EMBEDDED_SOLAR_FORECAST": "N"})[["end", "issued", "N"]]
    return f.drop_duplicates(["end", "issued"]).sort_values("issued").astype({"N": "float32"})


def pvlive():
    rows = []
    for y in (2024, 2025, 2026):
        rows += json.load(open(D / f"pvlive_{y}.json"))["data"]
    a = pd.DataFrame(rows, columns=["gsp", "end", "y", "cap", "updated"])
    a["end"] = pd.to_datetime(a.end, utc=True)
    return a.drop_duplicates("end").set_index("end").sort_index()[["y", "cap"]]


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


def latest_issue(f, ends, cutoffs):
    """NESO value for each period from the newest file issued at or before its cutoff."""
    q = pd.DataFrame({"end": ends, "cut": cutoffs, "i": np.arange(len(ends))}).sort_values("cut")
    m = pd.merge_asof(q, f, left_on="cut", right_on="issued", by="end",
                      direction="backward", tolerance=pd.Timedelta("12h")).sort_values("i")
    return m.N.to_numpy("float64"), ((m.cut - m.issued) / H).to_numpy("float64")


def build():
    f, a, w = neso(), pvlive(), weather()
    ends = pd.date_range("2024-01-02", "2025-12-31 23:30", freq="30min", tz="UTC")
    out = []
    for h in LEADS:
        cut = ends - h * H - 75 * M          # round close (H-15m) minus 30 min publication delay
        last = ends - h * H - 90 * M         # newest actual a miner could rely on
        N, age = latest_issue(f, ends, cut)
        Nl, _ = latest_issue(f, last, cut)
        d = pd.DataFrame({"end": ends, "lead": h, "N": N, "age": age,
                          "y": a.y.reindex(ends).to_numpy(), "cap": a.cap.reindex(ends).to_numpy(),
                          "y_last": a.y.reindex(last).to_numpy(), "N_last": Nl})
        d["day"] = d.end.dt.floor("D")
        d["slot"] = d.end.dt.hour * 2 + d.end.dt.minute // 30
        light = d[(d.N >= 200) & d.y.notna()]
        g = light.groupby("day")[["y", "N"]].sum()
        g = g.reindex(pd.date_range(g.index[0], g.index[-1], freq="D", tz="UTC"))
        roll = g.rolling(14, min_periods=7).sum().shift(1)
        d["r14"] = d.day.map(roll.y / roll.N)
        d["delta"] = (d.y_last - d.r14 * d.N_last).fillna(0.0)
        out.append(d)
    return pd.concat(out, ignore_index=True), w


def add_bar(d):
    d = d[(d.N >= 200) & d.y.notna() & d.r14.notna()].copy()
    d["p"], alphas = np.nan, {}
    for h in LEADS:
        m = d.lead == h
        tr = d[m & (d.day.dt.year == 2024)]
        grid = np.linspace(0, 1.2, 61)
        alphas[h] = float(grid[np.argmin([np.abs(tr.y - tr.r14 * tr.N - al * tr.delta).mean() for al in grid])])
        d.loc[m, "p"] = d.r14[m] * d.N[m] + alphas[h] * d.delta[m]
    d["e"] = (d.y - d.p) / d.N
    d = d.sort_values(["lead", "slot", "day"])
    for t in TAUS:
        d[f"eq{int(t*100)}"] = d.groupby(["lead", "slot"]).e.transform(
            lambda s: s.rolling(60, min_periods=20).quantile(t).shift(1))
    d = d.dropna(subset=["eq10", "eq50", "eq90"]).copy()
    for t in TAUS:
        k = int(t * 100)
        d[f"b{k}"] = d.p + d.N * d[f"eq{k}"]
    return d.sort_values(["end", "lead"]).reset_index(drop=True), alphas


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
