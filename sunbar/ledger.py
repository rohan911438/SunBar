"""SQLite ledger. Every row has a natural key, so running a step twice changes nothing."""
import json
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS rounds (
  boundary INTEGER PRIMARY KEY, close_block INTEGER, status TEXT NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS items (
  boundary INTEGER, lead INTEGER, target_end INTEGER, neso REAL, b10 REAL, b50 REAL, b90 REAL, cap REAL,
  y REAL, settled_at INTEGER, void TEXT,
  PRIMARY KEY (boundary, lead));
CREATE TABLE IF NOT EXISTS sealed (
  boundary INTEGER, hotkey TEXT, payload BLOB, reveal_round INTEGER, block INTEGER, registered INTEGER,
  public_key BLOB, opened INTEGER NOT NULL DEFAULT 0, reason TEXT,
  PRIMARY KEY (boundary, hotkey));
CREATE TABLE IF NOT EXISTS forecasts (
  boundary INTEGER, hotkey TEXT, lead INTEGER, q10 REAL, q50 REAL, q90 REAL,
  PRIMARY KEY (boundary, hotkey, lead));
CREATE TABLE IF NOT EXISTS runs (
  run_at INTEGER PRIMARY KEY, seed INTEGER, weights TEXT, withheld REAL, owners TEXT, detail TEXT,
  applied INTEGER NOT NULL DEFAULT 0);
"""


class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("PRAGMA journal_mode=WAL;" + SCHEMA)

    def close(self):
        self.db.close()

    def round_status(self, boundary):
        r = self.db.execute("SELECT status FROM rounds WHERE boundary=?", (boundary,)).fetchone()
        return r["status"] if r else None

    def add_round(self, boundary, close_block, status, note="", items=(), sealed=()):
        """Record a round with its bar and sealed entries, all or nothing."""
        with self.db:
            cur = self.db.execute("INSERT OR IGNORE INTO rounds VALUES (?,?,?,?)",
                                  (boundary, close_block, status, note))
            if not cur.rowcount:
                return False
            self.db.executemany(
                "INSERT INTO items (boundary, lead, target_end, neso, b10, b50, b90, cap) VALUES (?,?,?,?,?,?,?,?)",
                [(boundary, *i) for i in items])
            self.db.executemany(
                "INSERT INTO sealed (boundary, hotkey, payload, reveal_round, block, registered, public_key)"
                " VALUES (?,?,?,?,?,?,?)", [(boundary, *s) for s in sealed])
        return True

    def unopened(self):
        return self.db.execute("SELECT * FROM sealed WHERE opened=0 ORDER BY boundary, hotkey").fetchall()

    def record_opened(self, boundary, hotkey, forecasts=None, reason=None):
        with self.db:
            self.db.execute("UPDATE sealed SET opened=1, reason=? WHERE boundary=? AND hotkey=?",
                            (reason, boundary, hotkey))
            for lead, q in (forecasts or {}).items():
                if q is not None:
                    self.db.execute("INSERT OR IGNORE INTO forecasts VALUES (?,?,?,?,?,?)",
                                    (boundary, hotkey, lead, *q))

    def unsettled(self):
        return self.db.execute("SELECT * FROM items WHERE y IS NULL AND void IS NULL ORDER BY target_end").fetchall()

    def settle(self, boundary, lead, now, y=None, void=None):
        """An outturn or a void is written once and never revised."""
        with self.db:
            self.db.execute("UPDATE items SET y=?, void=?, settled_at=? WHERE boundary=? AND lead=?"
                            " AND y IS NULL AND void IS NULL", (y, void, now, boundary, lead))

    def scored_items(self, since_end, settled_by):
        return self.db.execute(
            "SELECT * FROM items WHERE y IS NOT NULL AND target_end>? AND settled_at<=?"
            " ORDER BY target_end, lead", (since_end, settled_by)).fetchall()

    def forecasts_since(self, since_end):
        return self.db.execute(
            "SELECT f.* FROM forecasts f JOIN items i ON i.boundary=f.boundary AND i.lead=f.lead"
            " WHERE i.target_end>?", (since_end,)).fetchall()

    def registrations(self):
        """hotkey -> block it registered at, as last seen."""
        rows = self.db.execute("SELECT hotkey, registered FROM sealed ORDER BY boundary").fetchall()
        return {r["hotkey"]: r["registered"] for r in rows}

    def add_run(self, run_at, seed, weights, withheld, owners, detail):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO runs (run_at, seed, weights, withheld, owners, detail)"
                            " VALUES (?,?,?,?,?,?)",
                            (run_at, seed, json.dumps(weights, sort_keys=True), withheld,
                             json.dumps(sorted(owners)), json.dumps(detail, sort_keys=True)))

    def mark_applied(self, run_at):
        with self.db:
            self.db.execute("UPDATE runs SET applied=1 WHERE run_at=?", (run_at,))

    def runs(self):
        return self.db.execute("SELECT * FROM runs ORDER BY run_at").fetchall()
