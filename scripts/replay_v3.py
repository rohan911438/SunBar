"""Third attempt: radiation from several weather models instead of one blend.

Settings, and whether the extra inputs are used at all, are decided on Jul-Dec 2024 only. 2025 is scored
only if 2024 improves. 2025 has been looked at before, so treat any 2025 figure as not out of sample.
Weather: Open-Meteo previous-runs API (CC BY 4.0, free for non-commercial use), one-day-old forecasts.
"""
import json, time, urllib.request
import numpy as np, pandas as pd
import replay as R
import replay_v2 as V

ROOT, D = R.ROOT, R.D
MODELS = ("ecmwf_ifs025", "icon_seamless", "gfs_seamless", "ukmo_seamless", "meteofrance_seamless")
SITES = ("50.8,-3.8", "51.3,-0.5", "51.5,-2.5", "52.4,0.5", "52.5,-1.8", "53.6,-1.0", "54.8,-1.6", "56.0,-3.8")
VAR = "shortwave_radiation_previous_day1"


def download(i, site):
    path = D / f"weather_models_{i}.json"
    if not path.exists():
        lat, lon = site.split(",")
        url = (f"https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly={VAR}"
               f"&models={','.join(MODELS)}&start_date=2024-01-01&end_date=2025-12-31&timezone=GMT")
        for attempt in range(5):
            try:
                body = urllib.request.urlopen(url, timeout=120).read()
                break
            except Exception as e:                   # noqa: BLE001  free API, back off and retry
                print("retry", i, e, flush=True)
                time.sleep(30 * (attempt + 1))
        else:
            raise SystemExit("weather download failed")
        path.write_bytes(body)
    return json.loads(path.read_text())["hourly"]


def per_model():
    docs = [download(i, s) for i, s in enumerate(SITES, 1)]
    t = pd.to_datetime(docs[0]["time"], utc=True)
    w = pd.DataFrame({m: pd.DataFrame([h[f"{VAR}_{m}"] for h in docs], dtype="float64").mean(axis=0).to_numpy()
                      for m in MODELS}, index=t)
    print("share of hours present:", w.notna().mean().round(3).to_dict(), flush=True)
    return w.reindex(pd.date_range(t[0], t[-1], freq="15min")).interpolate(limit=4)


def extra_features(d, X, w):
    X = X.copy()
    last = d.end - pd.to_timedelta(d.lead * 60 + 90, unit="min")
    now = w.reindex(d.end - pd.Timedelta("15min"))
    then = w.reindex(last + pd.Timedelta("15min"))
    for m in MODELS:
        X[m] = now[m].to_numpy() / 1000 - X.N.to_numpy()
        X[m + "_change"] = (now[m].to_numpy() - then[m].to_numpy()) / 1000
    X["model_spread"] = now.std(axis=1).to_numpy() / 1000
    return X


def main():
    d, w = R.build()
    d, _ = R.add_bar(d)
    base = V.features(d, w)
    X = {"one_blend": base, "several_models": extra_features(d, base, per_model())}
    y, bar = d.y.to_numpy(), d[["b10", "b50", "b90"]].to_numpy()
    lb = R.pinball(y, bar)
    month = d.day.dt.strftime("%Y-%m")
    val = month.isin([f"2024-{m:02d}" for m in range(7, 13)]).to_numpy()

    def by_lead(q, window):
        ok = window & ~np.isnan(q).any(axis=1)
        return [round(100 * float(1 - R.pinball(y[m], q[m]).mean() / lb[m].mean()), 2)
                for h in R.LEADS for m in [ok & (d.lead == h).to_numpy()]]

    trials = []
    for inputs, x in X.items():
        for leaves, min_leaf, rounds in ((7, 800, 500), (15, 500, 400), (15, 500, 800)):
            med = pd.Series(V.median_walk(d, x, [f"2024-{m:02d}" for m in range(5, 13)], leaves, min_leaf, rounds),
                            index=d.index)
            for shrink in (0.5, 0.75, 1.0):
                s = by_lead(V.add_range(d, med, shrink), val)
                trials.append({"inputs": inputs, "leaves": leaves, "min_leaf": min_leaf, "rounds": rounds,
                               "shrink": shrink, "val_skill_by_lead": s, "val_mean": round(float(np.mean(s)), 2)})
                print(trials[-1], flush=True)
    best = max(trials, key=lambda t: t["val_mean"])
    blend = max((t for t in trials if t["inputs"] == "one_blend"), key=lambda t: t["val_mean"])
    res = {"trials": trials, "chosen_on_2024": best, "best_one_blend_on_2024": blend}
    print("chosen on 2024:", best, flush=True)

    if best["inputs"] == "several_models":
        months = ["2024-11", "2024-12"] + [f"2025-{m:02d}" for m in range(1, 13)]
        med = V.median_walk(d, X[best["inputs"]], months, best["leaves"], best["min_leaf"], best["rounds"])
        q = V.add_range(d, pd.Series(med, index=d.index), best["shrink"])
        test = (d.day.dt.year == 2025).to_numpy() & ~np.isnan(q).any(axis=1)
        winter = d.day.dt.month.isin([11, 12, 1, 2]).to_numpy()
        lm = R.pinball(y, np.nan_to_num(q))
        rng = np.random.default_rng(1)
        res["leads_2025"] = {}
        for h in R.LEADS:
            m = test & (d.lead == h).to_numpy()
            S, lo = R.skill(lb[m], lm[m], d.day[m].to_numpy(), rng)
            Sw, low = R.skill(lb[m & winter], lm[m & winter], d.day[m & winter].to_numpy(), rng)
            mae = lambda v: round(float(np.abs(y[m] - v[m]).mean()), 1)
            cover = lambda v: round(100 * float(((y[m] >= v[m, 0]) & (y[m] <= v[m, 2])).mean()), 1)
            res["leads_2025"][h] = {"n": int(m.sum()), "skill": round(100 * S, 2), "skill_lo": round(100 * lo, 2),
                                    "winter_skill": round(100 * Sw, 2), "winter_lo": round(100 * low, 2),
                                    "mae_neso": mae(d.N.to_numpy()), "mae_bar": mae(bar[:, 1]), "mae_model": mae(q[:, 1]),
                                    "cover_bar": cover(bar), "cover_model": cover(q)}
            print(h, res["leads_2025"][h], flush=True)
    (ROOT / "results" / "replay_v3_results.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
