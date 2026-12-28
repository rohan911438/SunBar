"""Read-only API and website.

    python -m sunbar.feed --ledger data/ledger-test-1.db --port 8000

GET /solar      the newest revealed round: q10, q50, q90, NESO, bar, miner count, source, input file
GET /scorecard  daily errors and range coverage of what was served, bad days included
Everything else is served from web/. Nothing can be written through this server.
"""
import argparse
import json
import pathlib
import sqlite3
import time
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

from . import bar as B
from . import scoring
from . import rounds
from .collector import Store

ROOT = pathlib.Path(__file__).resolve().parent.parent
CREDITS = ["Supported by National Energy SO Open Data", "PV_Live data from Sheffield Solar (CC BY 4.0)",
           "Weather data by Open-Meteo.com (CC BY 4.0)"]


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path):
    db = sqlite3.connect(f"file:{pathlib.Path(path).resolve().as_posix()}?mode=ro", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def accepted_at(db, t):
    """{miner: correction or None} for those holding weight in the newest run made at or before t."""
    run = db.execute("SELECT weights, detail FROM runs WHERE run_at<=? ORDER BY run_at DESC LIMIT 1",
                     (t,)).fetchone()
    if not run:
        return {}
    fitted = json.loads(run["detail"]).get("calibration", {})
    return {h: fitted.get(h) for h, w in json.loads(run["weights"]).items() if w > 0}


def served(db, boundary, lead, bar, at=None):
    """(q10, q50, q90, miners used): the mean of the accepted miners' corrected forecasts, else the bar.

    at: which weights to use; by default those that existed when the round opened (no hindsight).
    """
    miners = accepted_at(db, rounds.Round(boundary).reveal if at is None else at)
    rows = []
    if miners:
        marks = ",".join("?" * len(miners))
        rows = db.execute(f"SELECT hotkey, q10, q50, q90 FROM forecasts WHERE boundary=? AND lead=?"
                          f" AND hotkey IN ({marks})", (boundary, lead, *miners)).fetchall()
    if not rows:
        return (*(max(0.0, float(v)) for v in bar), 0)  # output cannot be negative
    out = []
    for r in rows:
        fitted = miners[r["hotkey"]]
        if fitted is None:
            out.append((r["q10"], r["q50"], r["q90"]))
        else:
            out.append(scoring.apply_calibration(np.array(fitted[0]), np.array(fitted[1]),
                                                 np.array([bar], dtype="float64"), np.array([r["q50"]]))[0])
    return (*(float(v) for v in np.mean(out, axis=0)), len(rows))


def solar(db, now, store=None):
    """The newest round that has opened. Nothing sealed is ever shown."""
    row = None
    for r in db.execute("SELECT boundary FROM rounds WHERE status='taken' ORDER BY boundary DESC LIMIT 50"):
        if now >= rounds.Round(r["boundary"]).reveal:
            row = r
            break
    if row is None:
        return {"round": None, "message": "no round has opened yet", "credits": CREDITS}
    boundary = row["boundary"]
    seen = db.execute("SELECT COUNT(*) c FROM forecasts WHERE boundary=? GROUP BY lead ORDER BY c DESC LIMIT 1",
                      (boundary,)).fetchone()
    horizons = []
    for item in db.execute("SELECT * FROM items WHERE boundary=? ORDER BY lead", (boundary,)):
        q10, q50, q90, used = served(db, boundary, item["lead"], (item["b10"], item["b50"], item["b90"]))
        horizons.append({
            "hours_ahead": item["lead"], "period_start": iso(item["target_end"] - 1800),
            "period_end": iso(item["target_end"]),
            "q10_mw": round(q10), "q50_mw": round(q50), "q90_mw": round(q90),
            "neso_mw": round(item["neso"]), "bar_mw": round(item["b50"]),
            "outturn_mw": None if item["y"] is None else round(item["y"]),
            "source": "miners" if used else "bar", "miners_used": used,
            "note": None if used else "no miner qualifies yet; this is the bar (corrected NESO)"})
    return {"round": rounds.Round(boundary).id, "boundary": iso(boundary), "miners_seen": seen["c"] if seen else 0,
            "horizons": horizons, "inputs": latest_inputs(store), "credits": CREDITS}


def latest_inputs(store):
    out = {}
    for e in (store.entries() if store else []):
        out[e["kind"]] = {"fetched_at": e["fetched_at"], "sha256": e["sha256"]}
    return out


def scorecard(db, days=60):
    """One row per UTC day of settled items. Nothing is filtered out for being bad."""
    by_day = {}
    for item in db.execute("SELECT * FROM items WHERE y IS NOT NULL ORDER BY target_end"):
        bar = (item["b10"], item["b50"], item["b90"])
        q10, q50, q90, used = served(db, item["boundary"], item["lead"], bar)
        d = by_day.setdefault(iso(item["target_end"])[:10], {"n": 0, "served": 0.0, "neso": 0.0, "bar": 0.0,
                                                             "inside": 0, "from_miners": 0})
        d["n"] += 1
        d["served"] += abs(item["y"] - q50)
        d["neso"] += abs(item["y"] - item["neso"])
        d["bar"] += abs(item["y"] - item["b50"])
        d["inside"] += q10 <= item["y"] <= q90
        d["from_miners"] += used > 0
    rows = [{"day": day, "items": d["n"], "mae_served_mw": round(d["served"] / d["n"]),
             "mae_neso_mw": round(d["neso"] / d["n"]), "mae_bar_mw": round(d["bar"] / d["n"]),
             "range_coverage_pct": round(100 * d["inside"] / d["n"]),
             "items_from_miners": d["from_miners"]} for day, d in sorted(by_day.items())]
    voided = db.execute("SELECT COUNT(*) FROM items WHERE void IS NOT NULL").fetchone()[0]
    void_rounds = db.execute("SELECT COUNT(*) FROM rounds WHERE status='void'").fetchone()[0]
    return {"days": rows[-days:], "voided_items": voided, "voided_rounds": void_rounds,
            "leads_hours": list(B.LEADS), "credits": CREDITS}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, ledger, store, **kwargs):
        self.ledger, self.store = ledger, store
        super().__init__(*args, **kwargs)

    def do_GET(self):
        route = self.path.split("?")[0]
        if route not in ("/solar", "/scorecard"):
            return super().do_GET()
        try:
            db = connect(self.ledger)
            try:
                body = solar(db, time.time(), self.store) if route == "/solar" else scorecard(db)
            finally:
                db.close()
            self.reply(200, body)
        except sqlite3.Error:
            self.reply(503, {"message": "ledger not available yet"})

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)


def server(ledger, host="127.0.0.1", port=8000, live=None, web=None):
    handler = partial(Handler, ledger=ledger, store=Store(live or ROOT / "data" / "live"),
                      directory=str(web or ROOT / "web"))
    return ThreadingHTTPServer((host, port), handler)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--ledger", required=True)
    p.add_argument("--live", default=None)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args(argv)
    print(f"serving http://{a.host}:{a.port}", flush=True)
    server(a.ledger, a.host, a.port, a.live).serve_forever()


if __name__ == "__main__":
    main()
