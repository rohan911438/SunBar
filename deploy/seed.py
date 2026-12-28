"""Run once on the validator's PC: send its ledger and recent input history to the hosted node.

    SUNBAR_API=... PUBLISH_TOKEN=... python deploy/seed.py data/ledger-test-806.db
"""
import gzip
import os
import pathlib
import sqlite3
import sys
import tempfile
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from deploy import node  # noqa: E402
from sunbar.inputs import Inputs  # noqa: E402


def ledger_blob(path):
    with tempfile.TemporaryDirectory() as tmp:
        source, target = sqlite3.connect(path), sqlite3.connect(f"{tmp}/l.db")
        with target:
            source.backup(target)
        source.close()
        target.close()
        return gzip.compress(pathlib.Path(f"{tmp}/l.db").read_bytes())


def main():
    api, token = os.environ["SUNBAR_API"].rstrip("/"), os.environ["PUBLISH_TOKEN"]
    blobs = {"ledger": ledger_blob(sys.argv[1]),
             "history": node.pack_history(*Inputs("data", "data/live").load())}
    for name, blob in blobs.items():
        request = urllib.request.Request(f"{api}/seed/{name}", data=blob,
                                         headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(request, timeout=180) as r:
                print(name, len(blob), "bytes:", r.status)
        except urllib.error.HTTPError as e:
            print(name, "not stored:", e.code, e.read().decode()[:200])


if __name__ == "__main__":
    main()
