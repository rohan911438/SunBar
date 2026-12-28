import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def parser(description, live):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--network", default="test", choices=("test", "local"), help="never mainnet")
    p.add_argument("--netuid", type=int, required=True)
    p.add_argument("--wallet", required=True)
    p.add_argument("--hotkey", default="default")
    p.add_argument("--wallet-path", default=str(pathlib.Path.home() / ".bittensor" / "wallets"))
    p.add_argument("--data", default=str(ROOT / "data"))
    p.add_argument("--live", default=str(ROOT / "data" / live))
    p.add_argument("--once", action="store_true", help="one step, then exit")
    return p


def setup(a):
    """(wallet, chain, inputs, alphas). The miner and validator only ever use the hotkey."""
    import bittensor as bt

    from sunbar.chain import BittensorChain
    from sunbar.inputs import Inputs
    wallet = bt.Wallet(name=a.wallet, hotkey=a.hotkey, path=a.wallet_path)
    chain = BittensorChain(a.network, a.netuid, wallet=wallet)
    params = json.loads((ROOT / "sunbar" / "bar_params.json").read_text())
    alphas = {int(k): v for k, v in params["alphas"].items()}
    return wallet, chain, Inputs(a.data, a.live), alphas
