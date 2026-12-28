"""Public backend: stores the snapshots the validator's PC publishes and serves them.

Holds no keys and no sealed data. It only ever receives what the local feed already shows.
Environment: DATABASE_URL, PUBLISH_TOKEN, PORT.
"""
import hmac
import json
import os
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NAMES = ("solar", "scorecard")
MAX_BYTES = 200_000
STATE = ("ledger", "history")    # what the hosted node needs to carry across restarts
MAX_STATE_BYTES = 5_000_000


class Postgres:
    def __init__(self, url):
        import psycopg
        self.connect = lambda: psycopg.connect(url, autocommit=True, connect_timeout=10)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS snapshots"
                       " (name text PRIMARY KEY, body text NOT NULL, at timestamptz NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS state"
                       " (name text PRIMARY KEY, body bytea NOT NULL, at timestamptz NOT NULL)")

    def put_state(self, name, body, only_new=False):
        clash = "DO NOTHING" if only_new else "DO UPDATE SET body = excluded.body, at = excluded.at"
        with self.connect() as db:
            done = db.execute(f"INSERT INTO state VALUES (%s, %s, now()) ON CONFLICT (name) {clash}", (name, body))
            return done.rowcount == 1

    def get_state(self, name):
        with self.connect() as db:
            row = db.execute("SELECT body FROM state WHERE name = %s", (name,)).fetchone()
        return None if row is None else bytes(row[0])

    def put(self, name, body):
        with self.connect() as db:
            db.execute("INSERT INTO snapshots VALUES (%s, %s, now())"
                       " ON CONFLICT (name) DO UPDATE SET body = excluded.body, at = excluded.at", (name, body))

    def get(self, name):
        with self.connect() as db:
            row = db.execute("SELECT body, at FROM snapshots WHERE name = %s", (name,)).fetchone()
        return None if row is None else (row[0], row[1].isoformat(timespec="seconds"))


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, store, token, **kwargs):
        self.store, self.token = store, token
        super().__init__(*args, **kwargs)

    def do_GET(self):
        name = self.path.split("?")[0].strip("/")
        if name == "health":
            return self.reply(200, {"ok": True})
        if name not in NAMES:
            return self.reply(404, {"message": "not found"})
        try:
            found = self.store.get(name)
        except Exception:
            return self.reply(503, {"message": "database not available"})
        if found is None:
            return self.reply(503, {"message": "nothing published yet"})
        self.reply(200, {**json.loads(found[0]), "published_at": found[1]})

    def do_POST(self):
        given = self.headers.get("Authorization", "").encode()
        if not hmac.compare_digest(given, f"Bearer {self.token}".encode()):
            return self.reply(401, {"message": "not authorised"})
        kind, _, name = self.path.strip("/").partition("/")
        if not (kind == "publish" and name in NAMES or kind == "seed" and name in STATE):
            return self.reply(404, {"message": "not found"})
        length = self.headers.get("Content-Length", "")
        limit = MAX_BYTES if kind == "publish" else MAX_STATE_BYTES
        if not length.isdigit() or not 0 < int(length) <= limit:
            return self.reply(413, {"message": "bad size"})
        if kind == "seed":
            return self.seed(name, self.rfile.read(int(length)))
        try:
            body = json.loads(self.rfile.read(int(length)))
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            return self.reply(400, {"message": "not a JSON object"})
        try:
            self.store.put(name, json.dumps(body))
        except Exception:
            return self.reply(503, {"message": "database not available"})
        self.reply(200, {"stored": name})

    def seed(self, name, body):
        """First-time state only: what the node has built up since is never overwritten."""
        try:
            stored = self.store.put_state(name, body, only_new=True)
        except Exception:
            return self.reply(503, {"message": "database not available"})
        if not stored:
            return self.reply(409, {"message": "already there"})
        self.reply(200, {"stored": name})

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)


def server(store, token, host="0.0.0.0", port=8000):
    if len(token) < 24:
        raise SystemExit("PUBLISH_TOKEN is missing or too short")
    return ThreadingHTTPServer((host, port), partial(Handler, store=store, token=token))


if __name__ == "__main__":
    server(Postgres(os.environ["DATABASE_URL"]), os.environ.get("PUBLISH_TOKEN", ""),
           port=int(os.environ.get("PORT", "8000"))).serve_forever()
