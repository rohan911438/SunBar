"""Send the public feed and scorecard to the hosted backend, once per round.

    python -m sunbar.publish --ledger data/ledger-test-806.db

SUNBAR_API and PUBLISH_TOKEN come from the environment. Only revealed data is sent: the payloads are
built by the same functions the local feed serves.
"""
import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.request

from . import feed
from .collector import Store


def payloads(ledger, now, store=None):
    db = feed.connect(ledger)
    try:
        return {"solar": feed.solar(db, now, store), "scorecard": feed.scorecard(db)}
    finally:
        db.close()


def send(api, token, name, body):
    request = urllib.request.Request(f"{api.rstrip('/')}/publish/{name}", data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {token}",
                                              "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as r:  # a sleeping free service takes a while to wake
        r.read()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--ledger", required=True)
    p.add_argument("--live", default=str(feed.ROOT / "data" / "live"))
    p.add_argument("--every", type=int, default=1800)
    p.add_argument("--once", action="store_true")
    a = p.parse_args(argv)
    api, token = os.environ.get("SUNBAR_API"), os.environ.get("PUBLISH_TOKEN")
    if not api or not token:
        sys.exit("set SUNBAR_API and PUBLISH_TOKEN")
    while True:
        try:
            for name, body in payloads(a.ledger, time.time(), Store(a.live)).items():
                send(api, token, name, body)
            print(json.dumps({"at": feed.iso(int(time.time())), "published": True}), flush=True)
        except (OSError, sqlite3.Error) as e:
            print(json.dumps({"at": feed.iso(int(time.time())), "published": False, "error": str(e)}), flush=True)
        if a.once:
            return
        time.sleep(a.every - time.time() % a.every + 180)  # a few minutes after each half hour


if __name__ == "__main__":
    main()
