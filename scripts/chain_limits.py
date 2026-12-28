"""How many sealed commits fit in one epoch, and does the hotkey need a balance? LOCAL chain only."""
import json
import pathlib
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parent.parent)]
import bittensor as bt

import localnet as L
from sunbar import protocol as P, rounds
from sunbar.chain import BittensorChain, Unavailable


def main():
    netuid = json.loads(L.STATE.read_text())["netuid"]
    client = bt.Subtensor("local")
    miner = L.wallet("miner3")
    chain = BittensorChain("local", netuid, wallet=miner, client=client)
    me = {n.hotkey: n for n in chain.neurons()}[miner.hotkey.ss58_address]
    found = {"hotkey_balance": str(client.read("balance", coldkey_ss58=me.hotkey)), "accepted": 0}
    reveal = rounds.drand_round_at(time.time() + 900)
    for i in range(30):
        sealed = chain.seal(P.encode(netuid, me.public_key, i, {1: (1, 2, 3)}), reveal)
        try:
            chain.commit(me.hotkey, sealed, reveal)
        except Unavailable as e:
            found["refused_with"] = str(e)[:200]
            break
        found["accepted"] += 1
        print("accepted", found["accepted"], flush=True)
    found["used_space"] = client.query(bt.storage.Commitments.UsedSpaceOf, [netuid, me.hotkey])
    found["block_seconds"] = 12
    print(json.dumps(found, indent=1, default=str))
    (L.ROOT / "results" / "chain_limits_local.json").write_text(json.dumps(found, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
