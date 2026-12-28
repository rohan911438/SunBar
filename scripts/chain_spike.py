"""Prompt 03: can a forecast be sealed on chain and opened later? Runs on a LOCAL chain.

    python scripts/localnet.py setup && python scripts/chain_spike.py
"""
import json
import pathlib
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parent.parent)]
import bittensor as bt

import localnet as L
from sunbar import protocol as P, rounds
from sunbar.chain import BittensorChain, NotYetRevealed, parse_entry

FORECAST = {1: (900, 1000, 1100), 2: (800, 950, 1200), 4: (0, 10, 20), 6: (5, 5, 5)}


def main():
    netuid = json.loads(L.STATE.read_text())["netuid"]
    client = bt.Subtensor("local")
    for name in ("validator", *L.MINERS):
        L.run(client, bt.BurnedRegister(netuid), L.wallet(name))
    L.run(client, bt.StartCall(netuid), L.wallet("owner"))

    miner, other = L.wallet("miner1"), L.wallet("miner2")
    chain = BittensorChain("local", netuid, wallet=miner, client=client)
    me = {n.hotkey: n for n in chain.neurons()}[miner.hotkey.ss58_address]
    found = {"runtime_spec": client.spec_version, "netuid": netuid}

    message = P.encode(netuid, me.public_key, 100, FORECAST)
    reveal = rounds.drand_round_at(time.time() + 240)
    sealed = chain.seal(message, reveal)
    found["plaintext_bytes"], found["ciphertext_bytes"] = len(message), len(sealed)

    r = chain.commit(me.hotkey, sealed, reveal)
    found["commit_fee_payer"] = "hotkey signature accepted, hotkey balance not required" if r.success else r.message
    written = chain.current_block()
    record = client.query(bt.storage.Commitments.CommitmentOf, [netuid, me.hotkey], block=written)
    entry = parse_entry(record)
    found["read_back_equals_sent"] = entry is not None and entry.sealed == sealed
    try:
        chain.open(entry.sealed, entry.reveal_round)
        found["opens_early"] = True
    except NotYetRevealed:
        found["opens_early"] = False

    # overwrite before the reveal
    second = chain.seal(P.encode(netuid, me.public_key, 101, FORECAST), reveal)
    try:
        chain.commit(me.hotkey, second, reveal)
        now = parse_entry(client.query(bt.storage.Commitments.CommitmentOf, [netuid, me.hotkey]))
        found["overwrite_replaces"] = now.sealed == second
        old = parse_entry(client.query(bt.storage.Commitments.CommitmentOf, [netuid, me.hotkey], block=written))
        found["old_block_still_shows_first"] = old.sealed == sealed
    except Exception as e:                                     # noqa: BLE001  report as is
        found["overwrite_error"] = str(e)

    # how many commits fit in one epoch
    extra = 0
    try:
        for i in range(12):
            chain.commit(me.hotkey, chain.seal(P.encode(netuid, me.public_key, 102 + i, FORECAST), reveal), reveal)
            extra += 1
    except Exception as e:                                     # noqa: BLE001
        found["commit_limit_error"] = str(e)[:300]
    found["commits_in_a_row"] = 2 + extra
    found["max_space"] = client.query(bt.storage.Commitments.MaxSpace, [])
    found["tempo"] = client.query(bt.storage.SubtensorModule.Tempo, [netuid])

    # a copier posts miner1's ciphertext under its own hotkey
    thief = BittensorChain("local", netuid, wallet=other, client=client)
    them = {n.hotkey: n for n in chain.neurons()}[other.hotkey.ss58_address]
    thief.commit(them.hotkey, sealed, reveal)

    wait = rounds.drand_time(reveal) - time.time() + 8
    print(f"waiting {wait:.0f}s for the drand round", flush=True)
    time.sleep(max(0, wait))
    plain = chain.open(sealed, reveal)
    found["decrypted_equals_sent"] = plain == message
    P.decode(plain, netuid, me.public_key, 100, 30000)
    try:
        P.decode(plain, netuid, them.public_key, 100, 30000)
        found["copy_rejected"] = False
    except P.Rejected as e:
        found["copy_rejected"] = str(e)

    time.sleep(36)
    revealed = client.query(bt.storage.Commitments.RevealedCommitments, [netuid, me.hotkey])
    found["chain_reveals_by_itself"] = bool(revealed)
    found["revealed_history_entries"] = len(revealed or [])
    print(json.dumps(found, indent=1, default=str))
    (L.ROOT / "results" / "chain_spike_local.json").write_text(json.dumps(found, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
