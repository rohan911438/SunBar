"""Throwaway wallets, one subnet and neurons on a LOCAL chain. Dev keys only, never for testnet.

    docker run -d --name sunbar-localnet -p 127.0.0.1:9944:9944 \
        ghcr.io/raofoundation/subtensor-localnet:latest False
    python scripts/localnet.py setup
    python scripts/localnet.py join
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


def join():
    """Register the validator and miners, start the subnet, stake the validator."""
    netuid = json.loads(STATE.read_text())["netuid"]
    client = bt.Subtensor("local")
    for n in ("validator", *MINERS):
        run(client, bt.BurnedRegister(netuid), wallet(n))
    run(client, bt.StartCall(netuid), wallet("owner"))
    run(client, bt.AddStake(netuid=netuid, hotkey_ss58=wallet("validator").hotkey.ss58_address,
                            amount_tao=1000, slippage_protection=False), wallet("validator"))
    for name, value in (("min_allowed_weights", 1), ("commit_reveal_weights_enabled", False)):
        run(client, bt.SetHyperparameter(netuid, name, value), wallet("owner"))


if __name__ == "__main__":
    step = {"setup": setup, "join": join}.get(" ".join(sys.argv[1:]))
    step() if step else print(__doc__)
