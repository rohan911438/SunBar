"""Throwaway wallets, one subnet and neurons on a LOCAL chain. Dev keys only, never for testnet.

    docker run -d --name sunbar-localnet -p 127.0.0.1:9944:9944 \
        ghcr.io/raofoundation/subtensor-localnet:latest False
    python scripts/localnet.py setup
"""
import json
import pathlib
import sys

import bittensor as bt
from bittensor_core import Keypair

PATH = str(pathlib.Path.home() / ".sunbar-local" / "wallets")
STATE = pathlib.Path.home() / ".sunbar-local" / "state.json"
ROOT = pathlib.Path(__file__).resolve().parent.parent
MINERS = ("miner1", "miner2", "miner3")
NAMES = ("owner", "validator", *MINERS)


def wallet(name):
    return bt.Wallet(name=name, hotkey="default", path=PATH)


def make_wallets():
    for n in NAMES:
        w = wallet(n)
        if not w.coldkeypub_file.exists_on_device():
            w.create_new_coldkey(use_password=False, overwrite=False, suppress=True)
        if not w.hotkey_file.exists_on_device():
            w.create_new_hotkey(use_password=False, overwrite=False, suppress=True)


def run(client, intent, signer):
    r = client.execute(intent, signer)
    ok = getattr(r, "success", True)
    print(type(intent).__name__, "ok" if ok else f"FAILED: {getattr(r, 'message', r)}", flush=True)
    return r


def setup():
    make_wallets()
    client = bt.Subtensor("local")
    alice = Keypair.create_from_uri("//Alice")
    for n in NAMES:
        run(client, bt.Transfer(wallet(n).coldkeypub.ss58_address, 20000 if n == "validator" else 3000), alice)
    owner = wallet("owner")
    r = run(client, bt.RegisterSubnet(), owner)
    netuid = int(getattr(r, "data", {}).get("netuid") if isinstance(getattr(r, "data", None), dict)
                 else client.subnets.total() - 1)
    STATE.write_text(json.dumps({"netuid": netuid}))
    print("netuid", netuid)
    return netuid


if __name__ == "__main__":
    setup() if sys.argv[1:] == ["setup"] else print(__doc__)
