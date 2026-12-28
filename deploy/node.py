"""The testnet miner, validator and public backend in one process, for a small free host.

The host's disk is wiped on every restart, so the ledger and the trimmed input history live in the
database. Environment: DATABASE_URL, PUBLISH_TOKEN, PORT, NETUID, and for each neuron the hotkey file
and public coldkey file as JSON (HOTKEY_MINER, COLDKEYPUB_MINER, HOTKEY_VALIDATOR, COLDKEYPUB_VALIDATOR).
No coldkey or recovery phrase is needed, and none should be given.
"""
import gzip
import io
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import threading
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from deploy import api  # noqa: E402
from sunbar import data, feed, model, publish, runtime  # noqa: E402
from sunbar.collector import Store  # noqa: E402
from sunbar.ledger import Ledger  # noqa: E402

KEEP_DAYS = 100          # enough for the bar: 60 days of errors after a 14-day ratio
SAVE_EVERY = 300
HISTORY_EVERY = 6 * 3600
WAKE_EVERY = 600         # the free service sleeps after 15 idle minutes


def pack_history(forecasts, actuals, now=None):
    cut = pd.Timestamp(now or time.time(), unit="s", tz="UTC") - pd.Timedelta(days=KEEP_DAYS)
    f, a = forecasts[forecasts.end >= cut], actuals[actuals.index >= cut]
    text = f.to_csv(index=False) + "\n" + a.reset_index().to_csv(index=False)
    return gzip.compress(text.encode())


def unpack_history(blob):
    head, _, tail = gzip.decompress(blob).decode().partition("\n\n")
    f, a = pd.read_csv(io.StringIO(head)), pd.read_csv(io.StringIO(tail))
    for column in ("issued", "end"):
        f[column] = pd.to_datetime(f[column], utc=True, format="ISO8601")
    a["end"] = pd.to_datetime(a.end, utc=True, format="ISO8601")
    return data.join_neso([f]), a.set_index("end").astype("float64")


class History:
    """Like sunbar.inputs.Inputs, but starting from the packed history instead of the archive files."""

    def __init__(self, blob, live):
        self.live = pathlib.Path(live)
        self.base = unpack_history(blob)
        self.store = Store(self.live)

    def load(self):
        f, a = self.base
        fresh = list(self.store.neso_frames())
        forecasts = data.join_neso([f, *fresh]) if fresh else f
        rows = self.store.pvlive_rows()
        if rows:
            a = pd.concat([a, data.pvlive_frame(rows)])
            a = a[~a.index.duplicated(keep="last")].sort_index()
        return forecasts, a

    def compact(self):
        """Fold the live snapshots into the base, trim it, and return it packed."""
        blob = pack_history(*self.load())
        self.base = unpack_history(blob)
        shutil.rmtree(self.live, ignore_errors=True)
        self.store = Store(self.live)   # in place: the miner and validator share this object
        return blob


def save_ledger(ledger_path, store):
    """A consistent copy of the SQLite file into the database."""
    copy = f"{ledger_path}.copy"
    source, target = sqlite3.connect(ledger_path), sqlite3.connect(copy)
    with target:
        source.backup(target)
    source.close()
    target.close()
    store.put_state("ledger", gzip.compress(pathlib.Path(copy).read_bytes()))


def restore_ledger(ledger_path, blob):
    pathlib.Path(ledger_path).write_bytes(gzip.decompress(blob))


def publish_snapshots(ledger_path, live, store):
    for name, body in publish.payloads(ledger_path, time.time(), Store(live)).items():
        store.put(name, json.dumps(body))


def write_wallets(folder, environ):
    for who, name, hotkey in (("MINER", "miner", "hot"), ("VALIDATOR", "validator", "hot")):
        wallet = pathlib.Path(folder) / name
        (wallet / "hotkeys").mkdir(parents=True, exist_ok=True)
        (wallet / "hotkeys" / hotkey).write_text(environ[f"HOTKEY_{who}"])
        (wallet / "coldkeypub.txt").write_text(environ[f"COLDKEYPUB_{who}"])


def keep_awake(url):
    while True:
        time.sleep(WAKE_EVERY)
        try:
            urllib.request.urlopen(f"{url}/health", timeout=60).close()
        except OSError as e:
            runtime.log(event="wake_failed", reason=str(e)[:200])


def neurons(work, store, netuid):
    """Build the miner and validator loops from the stored state."""
    import bittensor as bt

    from sunbar.chain import BittensorChain
    from sunbar.validator import Validator

    write_wallets(work / "wallets", os.environ)
    wallets = {n: bt.Wallet(name=n, hotkey="hot", path=str(work / "wallets")) for n in ("miner", "validator")}
    params = json.loads((ROOT / "sunbar" / "bar_params.json").read_text())
    alphas = {int(k): v for k, v in params["alphas"].items()}
    inputs = History(store.get_state("history"), work / "live")
    ledger_path = str(work / "ledger.db")
    restore_ledger(ledger_path, store.get_state("ledger"))
    ledger = Ledger(ledger_path)
    miner = runtime.MinerLoop(BittensorChain("test", netuid, wallet=wallets["miner"]), inputs,
                              wallets["miner"].hotkey.ss58_address, netuid, alphas, model.Reference(ROOT / "models"))
    validator = runtime.ValidatorLoop(
        Validator(BittensorChain("test", netuid, wallet=wallets["validator"]), ledger, netuid, alphas), inputs)
    return miner, validator, inputs, ledger, ledger_path


def run(store, work, netuid):
    while not all(store.get_state(n) for n in api.STATE):
        runtime.log(event="waiting_for_seed")
        time.sleep(30)
    miner, validator, inputs, ledger, ledger_path = neurons(work, store, netuid)
    runtime.log(event="node_started", netuid=netuid, network="test")
    changes, saved, packed = None, 0, time.time()
    while True:
        for loop in (miner, validator):
            runtime.forever(loop, once=True)
        now = time.time()
        try:
            if ledger.db.total_changes != changes or now - saved >= SAVE_EVERY:
                save_ledger(ledger_path, store)
                publish_snapshots(ledger_path, inputs.live, store)
                changes, saved = ledger.db.total_changes, now
            if now - packed >= HISTORY_EVERY:
                store.put_state("history", inputs.compact())
                packed = now
        except Exception as e:                       # noqa: BLE001  log and keep running
            runtime.log(event="save_error", reason=f"{type(e).__name__}: {e}")
        time.sleep(15)


def main():
    store = api.Postgres(os.environ["DATABASE_URL"])
    srv = api.server(store, os.environ.get("PUBLISH_TOKEN", ""), port=int(os.environ.get("PORT", "8000")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if os.environ.get("RENDER_EXTERNAL_URL"):
        threading.Thread(target=keep_awake, args=(os.environ["RENDER_EXTERNAL_URL"],), daemon=True).start()
    run(store, pathlib.Path(os.environ.get("WORK_DIR", "/tmp/sunbar")).resolve(), int(os.environ.get("NETUID", "806")))


if __name__ == "__main__":
    pathlib.Path(os.environ.get("WORK_DIR", "/tmp/sunbar")).mkdir(parents=True, exist_ok=True)
    main()
