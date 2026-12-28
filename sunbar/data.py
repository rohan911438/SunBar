"""Readers for the NESO and PV_Live files. Used by the replay, the collector and the validator."""
import json

import pandas as pd

NESO_COLUMNS = ["DATE_GMT", "TIME_GMT", "EMBEDDED_SOLAR_FORECAST"]


def read_neso_recent(path, max_ahead_hours=24, chunk=500_000):
    """A large archive, keeping only issues close enough to their period to ever be used."""
    out = []
    cols = NESO_COLUMNS + ["Forecast_Datetime"]
    for f in pd.read_csv(path, usecols=cols, chunksize=chunk):
        hm = f.TIME_GMT.str[:5]
        f["end"] = pd.to_datetime(f.DATE_GMT.str[:10], utc=True) + pd.to_timedelta(hm + ":00")
        f["issued"] = pd.to_datetime(f.Forecast_Datetime, utc=True, format="mixed")
        ahead = f.end - f.issued
        keep = (ahead >= pd.Timedelta(0)) & (ahead <= pd.Timedelta(hours=max_ahead_hours))
        out.append(f[keep].rename(columns={"EMBEDDED_SOLAR_FORECAST": "N"})[["end", "issued", "N"]])
    return pd.concat(out, ignore_index=True)


def read_neso(path, issued=None):
    """NESO embedded forecast as columns end, issued, N.

    Archive files carry their own issue time. A live file does not, so the
    caller passes the time it was fetched, which can only be later.
    """
    cols = NESO_COLUMNS + ([] if issued is not None else ["Forecast_Datetime"])
    f = pd.read_csv(path, usecols=cols)
    hm = f.TIME_GMT.str[:5]
    f["end"] = pd.to_datetime(f.DATE_GMT.str[:10], utc=True) + pd.to_timedelta(hm + ":00")
    if issued is None:
        f["issued"] = pd.to_datetime(f.Forecast_Datetime, utc=True, format="mixed")
    else:
        f["issued"] = pd.Timestamp(issued)
    return f.rename(columns={"EMBEDDED_SOLAR_FORECAST": "N"})[["end", "issued", "N"]]


def join_neso(frames):
    """One table sorted by issue time, as bar.latest_issue needs."""
    f = pd.concat(list(frames), ignore_index=True)
    f["issued"] = f.issued.astype("datetime64[ns, UTC]")
    f["end"] = f.end.astype("datetime64[ns, UTC]")
    return f.drop_duplicates(["end", "issued"]).sort_values("issued").astype({"N": "float32"})


def pvlive_rows(doc):
    meta = doc["meta"]
    i_end, i_y, i_cap = meta.index("datetime_gmt"), meta.index("generation_mw"), meta.index("capacity_mwp")
    return [(r[i_end], r[i_y], r[i_cap]) for r in doc["data"]]


def pvlive_frame(rows):
    """Outturn indexed by period end, columns y and cap. Later rows win (revisions)."""
    a = pd.DataFrame(rows, columns=["end", "y", "cap"])
    a["end"] = pd.to_datetime(a.end, utc=True).astype("datetime64[ns, UTC]")
    return a.drop_duplicates("end", keep="last").set_index("end").sort_index().astype("float64")


def read_pvlive(paths):
    rows = []
    for p in paths:
        with open(p) as fh:
            rows += pvlive_rows(json.load(fh))
    return pvlive_frame(rows)
