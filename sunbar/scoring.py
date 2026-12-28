"""Scoring and reward assignment (Algorithm 1 of the whitepaper).

Arrays: y (n,), bar (n, 3), day (n,) integers, forecasts {miner: (n, 3)} with
NaN where the miner sent nothing. The three columns are q10, q50, q90.
"""
from dataclasses import dataclass

import numpy as np

TAUS = np.array([0.1, 0.5, 0.9])


@dataclass(frozen=True)
class Config:
    half_life_days: float = 4.0
    resamples: int = 1000
    lower_pct: float = 20.0
    eligibility_floor: float = 0.005
    min_days: int = 5
    min_daily_coverage: float = 0.8
    group_distance: float = 0.08     # share of the bar's mean q10-q90 width
    representative_tolerance: float = 0.01
    marginal_floor: float = 0.006  # chosen on Jul-Dec 2024
    payout_floor: float = 0.0128    # set on Jul-Dec 2024, see scripts/simulate.py
    calibrate: bool = True         # pay for the median's information; the validator builds every quantile
    min_calibration_items: int = 50
    explained_distance: float = 0.02  # later miner this close to "earlier miners + public facts": not paid


def public_factors(slot, lead):
    """Columns a copier can use without knowing anything: half-hour of day and hours ahead."""
    return np.column_stack([np.eye(48)[np.asarray(slot)]] +
                           [(np.asarray(lead) == h).astype(float) for h in (2, 4, 6)])


def unexplained(q, founders, bar, factors):
    """What is left of q's median after the best mix of earlier medians, the bar and public facts (MW).

    A copy edited by any linear rule over those leaves nothing; its own information leaves a rest.
    """
    mid = q[:, 1]
    known = ~np.isnan(mid)
    columns = [np.where(np.isnan(f[:, 1]), bar[:, 1], f[:, 1]) / 1000 for f in founders]
    x = np.column_stack([np.ones(len(mid)), bar[:, 1] / 1000, _width(bar) / 1000, *columns, factors])[known]
    w = 1 / _width(bar)[known]
    beta = np.linalg.lstsq(x * w[:, None], mid[known] * w, rcond=None)[0]
    return float(np.abs(mid[known] - x @ beta).mean())


def pinball(y, q):
    """Loss per item, averaged over the three quantile levels."""
    e = y[:, None] - q
    return np.maximum(TAUS * e, (TAUS - 1) * e).mean(axis=1)


class _Window:
    """Per-day sums, recency weights and a shared day-resampling draw."""

    def __init__(self, day, cfg, seed):
        self.days, self.index = np.unique(day, return_inverse=True)
        self.w = 2.0 ** (-(self.days[-1] - self.days) / cfg.half_life_days)
        rng = np.random.default_rng(seed)
        self.draw = rng.integers(0, len(self.days), (cfg.resamples, len(self.days)))
        self.pct = cfg.lower_pct

    def daily(self, values):
        return np.bincount(self.index, weights=values, minlength=len(self.days))

    def ratio(self, gain, base, keep=None):
        """(point estimate, lower bound) of sum(w*gain) / sum(w*base)."""
        g, b = self.daily(gain) * self.w, self.daily(base) * self.w
        if keep is not None:
            g, b = g * keep, b * keep
        point = g.sum() / b.sum() if b.sum() else 0.0
        num, den = g[self.draw].sum(1), b[self.draw].sum(1)
        boot = np.divide(num, den, out=np.zeros_like(num), where=den > 0)
        return float(point), float(np.percentile(boot, self.pct))


def _design(mid, bar):
    """What a median is corrected from: itself and a constant. Adding to or rescaling `mid` spans the
    same columns, so it is corrected back to exactly the same forecast. Using the bar as a column too
    would also cancel blends, but on late 2024 it fitted noise and paid more to noisy copies
    (results/calibration_variants_2024.txt)."""
    return np.stack([np.ones(len(mid)), mid / 1000], axis=1)


def _width(bar):
    return np.maximum(bar[:, 2] - bar[:, 0], 1.0)


def fit_calibration(y, bar, mid):
    """(coefficients, error quantiles in units of the bar's width) from the items given."""
    x, width = _design(mid, bar), _width(bar)
    beta = np.linalg.lstsq(x / width[:, None], y / width, rcond=None)[0]
    return beta, np.quantile((y - x @ beta) / width, TAUS)


def apply_calibration(beta, errors, bar, mid):
    """Quantiles for new items. Sorted, never below zero, NaN where the miner sent nothing."""
    out = (_design(mid, bar) @ beta)[:, None] + _width(bar)[:, None] * errors
    out[np.isnan(mid)] = np.nan
    return np.sort(np.clip(out, 0, None), axis=1)


def calibrate(y, bar, day, q, min_items=50):
    """Replace a miner's quantiles with the validator's own, built from its median.

    Only q50 is taken from the miner. Each day is corrected using earlier days alone; until there
    are enough of them everyone is scored as the bar.
    """
    mid = q[:, 1]
    out = bar.astype("float64").copy()
    out[np.isnan(mid)] = np.nan
    known = ~np.isnan(mid)
    for d in np.unique(day):
        past = known & (day < d)
        if past.sum() >= min_items:
            today = day == d
            out[today] = apply_calibration(*fit_calibration(y[past], bar[past], mid[past]), bar[today], mid[today])
    return out


def _filled(q, bar):
    """A missing answer counts as the bar."""
    return np.where(np.isnan(q), bar, q)


def _combine(members, forecasts, bar):
    """Mean of the accepted forecasts, item by item; the bar where none answered."""
    if not members:
        return bar
    stack = np.stack([forecasts[m] for m in members])
    count = (~np.isnan(stack)).sum(axis=0)
    total = np.nansum(stack, axis=0)
    return np.where(count > 0, total / np.maximum(count, 1), bar)


def allocate(y, bar, day, forecasts, registered, seed=0, cfg=Config(), owner=(), factors=None):
    """Return (weights by miner, withheld share, diagnostics).

    registered: {miner: registration order, smaller is older}
    Only each miner's median is used (see calibrate) unless cfg.calibrate is off.
    owner: the subnet owner's own hotkeys, never grouped, combined or paid
    factors: public_factors(...) for the items, so edits by time of day or horizon are recognised
    """
    win = _Window(day, cfg, seed)
    width = float(np.mean(bar[:, 2] - bar[:, 0]))
    before = (win.days < win.days[-1]).astype(float)
    calibration = {}
    raw, raw_bar = forecasts, bar
    if factors is None:
        factors = np.zeros((len(y), 0))
    if cfg.calibrate:
        # What to apply to each miner's next median, so that what is served is what was scored.
        for m, q in forecasts.items():
            known = ~np.isnan(q[:, 1])
            if known.sum() >= cfg.min_calibration_items:
                calibration[m] = fit_calibration(y[known], bar[known], q[known, 1])
        # The bar gets exactly the same correction as every miner, so echoing it gains nothing.
        forecasts = {m: calibrate(y, bar, day, q, cfg.min_calibration_items) for m, q in forecasts.items()}
        bar = calibrate(y, bar, day, bar, cfg.min_calibration_items)
    base = pinball(y, bar)

    skill_lo, prior, eligible = {}, {}, []
    for m in sorted(forecasts, key=lambda k: registered[k]):
        if m in owner:
            continue
        q = forecasts[m]
        gain = base - pinball(y, _filled(q, bar))
        _, skill_lo[m] = win.ratio(gain, base)
        answered = ~np.isnan(q).any(axis=1)
        days_answered = win.daily(answered.astype(float))
        coverage = days_answered / win.daily(np.ones(len(y)))
        prior[m] = win.ratio(gain, base, before)[0] if (days_answered * before).any() else -np.inf
        # every day since the miner's first answer must meet the coverage rule
        first = int(np.argmax(days_answered > 0))
        covered = (coverage[first:] >= cfg.min_daily_coverage).all()
        if skill_lo[m] > cfg.eligibility_floor and (days_answered > 0).sum() >= cfg.min_days and covered:
            eligible.append(m)

    groups = []   # each list starts with its founder; eligible is already oldest first
    derived = []  # explained by earlier founders: never paid, never a founder
    for m in eligible:
        if groups and unexplained(raw[m], [raw[g[0]] for g in groups], raw_bar,
                                  factors) < cfg.explained_distance * width:
            derived.append(m)
            continue
        for g in groups:
            gap = np.abs(_filled(forecasts[m], bar) - _filled(forecasts[g[0]], bar)).mean()
            if gap < cfg.group_distance * width:
                g.append(m)
                break
        else:
            groups.append([m])

    reps = []
    for g in groups:
        best = max(skill_lo[m] for m in g)
        reps.append(next(m for m in g if skill_lo[m] >= best - cfg.representative_tolerance))
    reps.sort(key=lambda m: (-prior[m], registered[m]))

    accepted, score = [], {}
    for m in reps:
        now = pinball(y, _combine(accepted, forecasts, bar))
        new = pinball(y, _combine(accepted + [m], forecasts, bar))
        _, lo = win.ratio(now - new, base)
        if lo > cfg.marginal_floor:
            accepted.append(m)
            score[m] = lo

    denom = max(sum(score.values()), cfg.payout_floor)
    weights = {m: s / denom for m, s in score.items()}
    withheld = max(0.0, 1.0 - sum(weights.values()))
    return weights, withheld, {"skill_lo": skill_lo, "eligible": eligible, "groups": groups, "derived": derived,
                               "calibration": calibration}
