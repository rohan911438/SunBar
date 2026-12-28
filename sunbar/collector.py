"""Append-only snapshots of the live inputs, each with its fetch time and hash.

    python -m sunbar.collector --root data/live --every 600
"""
import argparse
import hashlib
import json
import pathlib
import sys
import time
from datetime import datetime, timezone

from . import data, sources

KINDS = ("pvlive", "neso")


def utcnow():
    return datetime.now(timezone.utc)


class Store:
    """root/index.jsonl plus one file per distinct payload. Nothing is rewritten."""

    def __init__(self, root):
        self.root = pathlib.Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "index.jsonl"

    def entries(self):
        if not self.index.exists():
            return []
        out = []
        with open(self.index) as fh:
            for line in fh:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:   # a write cut short by a crash
                    continue
        return out

    def add(self, kind, payload, url, at=None):
        at = at or utcnow()
        digest = hashlib.sha256(payload).hexdigest()
        ext = "json" if kind == "pvlive" else "csv"
        name = f"{kind}/{digest[:16]}.{ext}"
        path = self.root / name
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(payload)
            tmp.replace(path)
        entry = {"kind": kind, "fetched_at": at.isoformat(timespec="seconds"),
                 "sha256": digest, "file": name, "url": url}
        with open(self.index, "a") as fh:
            fh.write(json.dumps(entry) + "\n")
        return entry

    def verify(self):
        """Names of files whose content no longer matches the recorded hash."""
        bad = set()
        for e in self.entries():
            path = self.root / e["file"]
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != e["sha256"]:
                bad.add(e["file"])
        return sorted(bad)

    def neso_frames(self):
        """Each distinct NESO file once, issued at the first time we saw it."""
        seen = set()
        for e in self.entries():
            if e["kind"] == "neso" and e["sha256"] not in seen:
                seen.add(e["sha256"])
                yield data.read_neso(self.root / e["file"], issued=e["fetched_at"])

    def pvlive_rows(self):
        seen, rows = set(), []
        for e in self.entries():
            if e["kind"] == "pvlive" and e["sha256"] not in seen:
                seen.add(e["sha256"])
                rows += data.pvlive_rows(json.loads((self.root / e["file"]).read_text()))[::-1]
        return rows


def collect_once(store, fetch=sources.get):
    """Fetch both sources. One failing does not stop the other. Returns errors by kind."""
    errors = {}
    for kind in KINDS:
        try:
            url = sources.pvlive_url() if kind == "pvlive" else sources.neso_url(fetch(sources.NESO_PACKAGE))
            payload = fetch(url)
            if kind == "pvlive":
                data.pvlive_rows(json.loads(payload))     # refuse to store an error page
            elif b"EMBEDDED_SOLAR_FORECAST" not in payload[:500]:
                raise ValueError("not a NESO forecast file")
            store.add(kind, payload, url)
        except Exception as e:                            # noqa: BLE001  keep running
            errors[kind] = f"{type(e).__name__}: {e}"
    return errors


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", default="data/live")
    p.add_argument("--every", type=int, default=600, help="seconds between fetches")
    p.add_argument("--cycles", type=int, default=0, help="stop after this many (0 = never)")
    a = p.parse_args(argv)
    store, done = Store(a.root), 0
    while True:
        errors = collect_once(store)
        done += 1
        print(utcnow().isoformat(timespec="seconds"), "cycle", done, errors or "ok", flush=True)
        if a.cycles and done >= a.cycles:
            return 1 if errors else 0
        time.sleep(a.every - time.time() % a.every)


if __name__ == "__main__":
    sys.exit(main())
