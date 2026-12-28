"""The bar: NESO's forecast, corrected. One code path for the historical replay and for live rounds.

Times are period *end* times in UTC. For the round with boundary H the target
period of lead h starts at H + h hours, so it ends at H + h + 30 minutes.
"""
import numpy as np
import pandas as pd

LEADS = (1, 2, 4, 6)
TAUS = (0.1, 0.5, 0.9)
MIN_NESO_MW = 200        # below this an item is void (night)
H = pd.Timedelta("1h")
M = pd.Timedelta("1min")

# What a validator may use for the round with boundary B.
FORECAST_LAG = 45 * M    # NESO files fetched at or before B - 45 min (close minus 30 min)
ACTUAL_LAG = 60 * M      # PV_Live periods ending at or before B - 60 min
FORECAST_MAX_AGE = pd.Timedelta("12h")
RANGE_DAYS, MIN_RANGE_DAYS = 60, 20


def target_end(boundary, lead):
    return boundary + lead * H + 30 * M


def latest_issue(f, ends, cutoffs):
    """NESO value for each period from the newest file issued at or before its cutoff.

    f: columns end, issued, N, sorted by issued. Returns (N, age in hours).
    """
    q = pd.DataFrame({"end": ends, "cut": cutoffs, "i": np.arange(len(ends))})
    q = q.astype({"end": f.end.dtype, "cut": f.issued.dtype}).sort_values("cut")
    m = pd.merge_asof(q, f, left_on="cut", right_on="issued", by="end",
                      direction="backward", tolerance=FORECAST_MAX_AGE).sort_values("i")
    return m.N.to_numpy("float64"), ((m.cut - m.issued) / H).to_numpy("float64")


def items_for_lead(f, a, ends, h):
    """One row per target period at lead h. a: PV_Live indexed by end, columns y, cap."""
    cut = ends - h * H - 30 * M - FORECAST_LAG
    last = ends - h * H - 30 * M - ACTUAL_LAG
    N, age = latest_issue(f, ends, cut)
    Nl, _ = latest_issue(f, last, cut)
    d = pd.DataFrame({"end": ends, "lead": h, "N": N, "age": age,
                      "y": a.y.reindex(ends).to_numpy(), "cap": a.cap.reindex(ends).to_numpy(),
                      "y_last": a.y.reindex(last).to_numpy(), "N_last": Nl})
    d["day"] = d.end.dt.floor("D")
    d["slot"] = d.end.dt.hour * 2 + d.end.dt.minute // 30
    light = d[(d.N >= MIN_NESO_MW) & d.y.notna()]
    g = light.groupby("day")[["y", "N"]].sum()
    if len(g):
        g = g.reindex(pd.date_range(g.index[0], d.day.max(), freq="D"))
        roll = g.rolling(14, min_periods=7).sum().shift(1)
        d["r14"] = d.day.map(roll.y / roll.N)
    else:
        d["r14"] = np.nan
    d["delta"] = (d.y_last - d.r14 * d.N_last).fillna(0.0)
    return d


def build_items(f, a, ends):
    return pd.concat([items_for_lead(f, a, ends, h) for h in LEADS], ignore_index=True)


def fit_alphas(d, train):
    """Share of the latest error to carry forward, one per lead, fitted on rows where train is true."""
    d = d[(d.N >= MIN_NESO_MW) & d.y.notna() & d.r14.notna() & train]
    grid = np.linspace(0, 1.2, 61)
    out = {}
    for h in LEADS:
        tr = d[d.lead == h]
        out[h] = float(grid[np.argmin([np.abs(tr.y - tr.r14 * tr.N - al * tr.delta).mean() for al in grid])])
    return out


def _errors(d, alphas, keep):
    """Rows that can carry a bar, with the point forecast p and its scaled error e."""
    d = d[(d.N >= MIN_NESO_MW) & d.r14.notna() & (d.y.notna() | keep)].copy()
    d["p"] = d.r14 * d.N + d.lead.map(alphas).astype("float64") * d.delta
    d["e"] = (d.y - d.p) / d.N
    return d.sort_values(["lead", "slot", "day"])


def _finish(d):
    d = d.dropna(subset=["eq10", "eq50", "eq90"]).copy()
    for t in TAUS:
        k = int(t * 100)
        d[f"b{k}"] = d.p + d.N * d[f"eq{k}"]
    return d.sort_values(["end", "lead"]).reset_index(drop=True)


def add_bar(d, alphas):
    """Add p and the quantiles b10, b50, b90 to every row (historical replay).

    The range of a row uses only errors from earlier days at the same lead and slot.
    """
    d = _errors(d, alphas, pd.Series(False, index=d.index))
    for t in TAUS:
        d[f"eq{int(t * 100)}"] = d.groupby(["lead", "slot"]).e.transform(
            lambda s: s.rolling(RANGE_DAYS, min_periods=MIN_RANGE_DAYS).quantile(t).shift(1))
    return _finish(d)


def live_items(f, a, boundary, alphas, history_days=400):
    """Bar items for one round, using nothing that was not available for it.

    Returns (targets, history): targets is one row per lead that has a bar.
    """
    f = f[f.issued <= boundary - FORECAST_LAG]
    a = a[a.index <= boundary - ACTUAL_LAG]
    start = (boundary - pd.Timedelta(days=history_days)).floor("D")
    ends = pd.date_range(start, target_end(boundary, max(LEADS)), freq="30min")
    d = build_items(f, a, ends)
    if len(a):                     # capacity of a period that has not happened yet: the latest known
        d["cap"] = d.cap.fillna(a.cap.iloc[-1])
    wanted = pd.Series(False, index=d.index)
    for h in LEADS:
        wanted |= (d.lead == h) & (d.end == target_end(boundary, h))
    past = d.end <= boundary - ACTUAL_LAG
    d = _errors(d[past | wanted], alphas, wanted[past | wanted])
    is_target = wanted.loc[d.index]
    history, targets = d[~is_target], d[is_target].copy()
    quantiles = []
    for row in targets.itertuples():
        same = (history.lead == row.lead) & (history.slot == row.slot) & (history.day < row.day)
        e = history.e[same].to_numpy()[-RANGE_DAYS:]
        quantiles.append(np.quantile(e, TAUS) if len(e) >= MIN_RANGE_DAYS else [np.nan] * 3)
    quantiles = np.asarray(quantiles, dtype="float64").reshape(len(targets), 3)
    for j, t in enumerate(TAUS):
        targets[f"eq{int(t * 100)}"] = quantiles[:, j]
    return _finish(targets), history
