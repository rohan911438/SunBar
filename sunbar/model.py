"""The reference miner: a small correction of the bar's median, with a range from its own errors."""
import json
import pathlib

import numpy as np
import pandas as pd

from . import bar as B
from . import sources

SITES = ("50.8,-3.8", "51.3,-0.5", "51.5,-2.5", "52.4,0.5", "52.5,-1.8", "53.6,-1.0", "54.8,-1.6", "56.0,-3.8")
VARIABLES = ("shortwave_radiation_previous_day1", "cloud_cover_previous_day1", "temperature_2m_previous_day1")
# Radiation from each of these separately, on top of the blend above.
MODELS = ("ecmwf_ifs025", "icon_seamless", "gfs_seamless", "ukmo_seamless", "meteofrance_seamless")
WEATHER_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
PARAMS = dict(objective="mae", num_leaves=15, learning_rate=0.02, min_data_in_leaf=500,
              feature_fraction=0.8, lambda_l2=5.0, verbosity=-1, seed=0)
ROUNDS = 800      # settings chosen on Jul-Dec 2024, see scripts/replay_v3.py
SHRINK = 0.5       # share of the model's correction that is applied
M = pd.Timedelta("1min")


def weather_frame(docs):
    """Mean over the sites on a 15 minute grid. docs: one Open-Meteo 'hourly' block per site, holding the
    blend's variables and the radiation of each of MODELS."""
    frames, docs = [], list(docs)
    for h in docs:
        t = pd.to_datetime(h["time"], utc=True)
        frames.append(pd.DataFrame({"rad": h[VARIABLES[0]], "cloud": h[VARIABLES[1]], "temp": h[VARIABLES[2]]},
                                   index=t, dtype="float64"))
    n = len(frames)
    w = pd.DataFrame({"rad": sum(f.rad for f in frames) / n,
                      "rad_sd": pd.concat([f.rad for f in frames], axis=1).std(axis=1),
                      "cloud": sum(f.cloud for f in frames) / n, "temp": sum(f.temp for f in frames) / n})
    for name in MODELS:
        key = f"{VARIABLES[0]}_{name}"
        w[name] = pd.DataFrame([h[key] for h in docs], dtype="float64").mean(axis=0).to_numpy()
    return w.reindex(pd.date_range(w.index[0], w.index[-1], freq="15min")).interpolate(limit=4)


def fetch_weather(fetch=sources.get):
    docs = []
    for site in SITES:
        lat, lon = site.split(",")
        base = f"{WEATHER_URL}?latitude={lat}&longitude={lon}&past_days=2&forecast_days=2&timezone=GMT&hourly="
        blend = json.loads(fetch(base + ",".join(VARIABLES)))["hourly"]
        each = json.loads(fetch(base + VARIABLES[0] + "&models=" + ",".join(MODELS)))["hourly"]
        docs.append({**blend, **each})
    return weather_frame(docs)


def features(d, w):
    """d: bar items. Uses weather forecasts made a day ahead, so they exist before any close."""
    X = pd.DataFrame({
        "lead": d.lead, "slot": d.slot, "doy_s": np.sin(2 * np.pi * d.end.dt.dayofyear / 365),
        "doy_c": np.cos(2 * np.pi * d.end.dt.dayofyear / 365), "N": d.N / d.cap, "r14": d.r14,
        "delta": d.delta / d.cap, "last": d.y_last / d.cap, "age": d.age,
        "width": (d.b90 - d.b10) / d.N})
    v = w.reindex(d.end - 15 * M)
    for c in ("rad", "rad_sd", "cloud", "temp"):
        X[c] = v[c].to_numpy()
    X["rad_vs_N"] = X.rad / 1000 - X.N
    last = d.end - pd.to_timedelta(d.lead * 60 + 90, unit="min")
    X["rad2"] = w.reindex(d.end + 15 * M).rad.to_numpy()
    X["rad_last"] = w.reindex(last + 15 * M).rad.to_numpy()
    X["clear_gap"] = (d.y_last / d.cap).to_numpy() - X.rad_last / 1000
    X["expected"] = (d.y_last / d.cap).to_numpy() * X.rad2 / (X.rad_last + 20) - (d.b50 / d.cap).to_numpy()
    X["b50"] = d.b50 / d.cap
    now = w.reindex(d.end - 15 * M)
    then = w.reindex(last + 15 * M)
    for m in MODELS:                             # a model with no data for a period stays NaN
        X[m] = now[m].to_numpy() / 1000 - X.N.to_numpy()
        X[m + "_change"] = (now[m].to_numpy() - then[m].to_numpy()) / 1000
    X["model_spread"] = now[list(MODELS)].std(axis=1).to_numpy() / 1000
    return X


def train(d, w, holdout_days=60):
    """(booster, error quantiles by 'lead:slot').

    The range is measured on the last `holdout_days`, which the measuring model did not see.
    """
    import lightgbm as lgb
    X = features(d, w)
    z = (d.y - d.b50) / d.N

    def fit(mask):
        return lgb.train(PARAMS, lgb.Dataset(X[mask], z[mask]), ROUNDS)

    cut = d.day.max() - pd.Timedelta(days=holdout_days)
    held = (d.day > cut).to_numpy()
    probe = fit((d.day <= cut - pd.Timedelta("5D")).to_numpy())
    q50 = d.b50[held] + SHRINK * d.N[held] * probe.predict(X[held])
    errors = pd.DataFrame({"key": d.lead[held].astype(str), "slot": d.slot[held],
                           "e": (d.y[held] - q50) / d.N[held]})
    spread = {f"{lead}": [float(v) for v in np.quantile(g.e, B.TAUS)] for lead, g in errors.groupby("key")}
    for (lead, slot), g in errors.groupby(["key", "slot"]):
        if len(g) >= 20:
            spread[f"{lead}:{slot}"] = [float(v) for v in np.quantile(g.e, B.TAUS)]
    return fit(np.ones(len(d), dtype=bool)), spread


class Reference:
    def __init__(self, folder="models"):
        import lightgbm as lgb
        folder = pathlib.Path(folder)
        self.booster = lgb.Booster(model_file=str(folder / "median.txt"))
        self.spread = json.loads((folder / "range.json").read_text())

    def predict(self, targets, w):
        """{lead: (q10, q50, q90)} in MW for the bar items of one round."""
        X = features(targets, w)
        if X.rad2.isna().any():
            raise ValueError("weather does not cover the target periods")
        med = targets.b50.to_numpy() + SHRINK * targets.N.to_numpy() * self.booster.predict(X)
        out = {}
        for row, m in zip(targets.itertuples(), med):
            e = self.spread.get(f"{row.lead}:{row.slot}") or self.spread[str(row.lead)]
            q = sorted(float(np.clip(m + row.N * (v - e[1]), 0, row.cap)) for v in e)
            out[int(row.lead)] = tuple(q)
        return out


def bar_as_forecast(targets):
    """Fallback when the model cannot run: the bar itself. Earns nothing, but keeps the miner answering."""
    return {int(r.lead): (max(0.0, r.b10), max(0.0, r.b50), max(0.0, r.b90)) for r in targets.itertuples()}
