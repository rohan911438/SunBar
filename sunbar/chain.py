"""The few things Sunbar needs from a chain, with a real and an in-memory version.

SimChain exists so the validator can be tested and attacked without a node.
Its "sealing" is not encryption; it only enforces the reveal time.
"""
import struct
from dataclasses import dataclass

from . import rounds


class NotYetRevealed(Exception):
    pass


class Unavailable(Exception):
    """The chain could not answer; the caller must not guess."""


@dataclass(frozen=True)
class Neuron:
    uid: int
    hotkey: str          # ss58 address
    public_key: bytes
    registered_at: int   # block; smaller is older


@dataclass(frozen=True)
class Entry:
    sealed: bytes
    reveal_round: int
    block: int


class SimChain:
    SECONDS_PER_BLOCK = 12

    def __init__(self, netuid=1, genesis=0, clock=None):
        self.netuid, self.genesis = netuid, genesis
        self.clock = clock or (lambda: genesis)
        self._neurons, self._history, self.weights = [], {}, []
        self.owner = None

    def register(self, hotkey, public_key=None):
        public_key = public_key or hotkey.encode().ljust(32, b"\0")[:32]
        n = Neuron(len(self._neurons), hotkey, public_key, self.current_block())
        self._neurons.append(n)
        self.owner = self.owner or hotkey
        return n

    def current_block(self):
        return max(0, int((self.clock() - self.genesis) // self.SECONDS_PER_BLOCK))

    def block_at(self, t):
        return int((t - self.genesis) // self.SECONDS_PER_BLOCK)

    def neurons(self):
        return list(self._neurons)

    def owner_hotkeys(self):
        return {self.owner}

    def seal(self, payload, reveal_round):
        return b"SIM" + struct.pack(">Q", reveal_round) + payload

    def open(self, sealed, reveal_round):
        if len(sealed) < 11 or sealed[:3] != b"SIM":
            raise ValueError("not a sealed message")
        inner = struct.unpack(">Q", sealed[3:11])[0]
        if inner != reveal_round:
            raise ValueError("reveal round does not match the ciphertext")
        if self.clock() < rounds.drand_time(reveal_round):
            raise NotYetRevealed(reveal_round)
        return sealed[11:]

    def commit(self, hotkey, sealed, reveal_round):
        self._history.setdefault(hotkey, []).append(Entry(sealed, reveal_round, self.current_block()))

    def entries_at(self, block):
        """What the chain held at a block: one entry per hotkey, the latest write."""
        out = {}
        for hotkey, history in self._history.items():
            seen = [e for e in history if e.block <= block]
            if seen:
                out[hotkey] = seen[-1]
        return out

    def set_weights(self, uids, weights):
        self.weights.append((self.current_block(), list(uids), list(weights)))
        return True


class BittensorChain:
    """Real chain through the SDK. `wallet` is needed only to commit or set weights."""

    def __init__(self, network, netuid, wallet=None, client=None):
        import bittensor as bt
        self.bt, self.netuid, self.wallet = bt, netuid, wallet
        self.client = client or bt.Subtensor(network)

    def _try(self, fn):
        try:
            return fn()
        except Exception as e:            # noqa: BLE001  any SDK or network error
            raise Unavailable(f"{type(e).__name__}: {e}") from e

    def current_block(self):
        return self._try(lambda: int(self.client.block))

    def block_time(self, block):
        now = self._try(lambda: self.client.query(self.bt.storage.Timestamp.Now, [], block=block))
        return int(now) / 1000

    def block_at(self, t):
        """Last block with a timestamp at or before t (binary search)."""
        head = self.current_block()
        head_time = self.block_time(head)
        if head_time <= t:
            raise Unavailable("the chain has not reached that time yet")
        step = 25
        low = max(1, head - int((head_time - t) / 12) - step)
        while low > 1 and self.block_time(low) > t:
            step *= 2
            low = max(1, low - step)
        high = head
        while high - low > 1:
            mid = (low + high) // 2
            low, high = (mid, high) if self.block_time(mid) <= t else (low, mid)
        return low

    def neurons(self):
        def read():
            st = self.bt.storage.SubtensorModule
            keys = self.client.query_map(st.Keys, [self.netuid])
            out = []
            for uid, hotkey in sorted((int(u), str(h)) for u, h in keys):
                at = self.client.query(st.BlockAtRegistration, [self.netuid, uid])
                out.append(Neuron(uid, hotkey, _public_key(hotkey), int(at or 0)))
            return out
        return self._try(read)

    def owner_hotkeys(self):
        """The subnet owner's hotkey and every other hotkey of the owner's coldkey. None of them is paid."""
        def read():
            st = self.bt.storage.SubtensorModule
            keys = {self.client.query(st.SubnetOwnerHotkey, [self.netuid])}
            coldkey = self.client.query(st.SubnetOwner, [self.netuid])
            if coldkey:
                keys.update(self.client.query(st.OwnedHotkeys, [coldkey]) or [])
            return {str(k) for k in keys if k}
        return self._try(read)

    def seal(self, payload, reveal_round):
        return self.bt.timelock.encrypt(payload, reveal_round=reveal_round).ciphertext

    def open(self, sealed, reveal_round):
        try:
            boxed = self.bt.Timelocked.parse(sealed)
            if boxed.reveal_round != reveal_round:
                raise ValueError("reveal round does not match the ciphertext")
            return self.bt.timelock.decrypt(boxed)
        except self.bt.TimelockNotReady as e:
            raise NotYetRevealed(str(e)) from e

    def commit(self, hotkey, sealed, reveal_round):
        info = {"fields": [{"TimelockEncrypted": {"encrypted": sealed, "reveal_round": reveal_round}}]}
        call = self.bt.calls.Commitments.set_commitment(self.netuid, info)
        result = self._try(lambda: self.client.submit_call(call, self.wallet, signer="hotkey"))
        if not getattr(result, "success", False):
            raise Unavailable(f"commit refused: {getattr(result, 'message', result)}")
        return result

    def entries_at(self, block):
        """Sealed entries as they stood at `block`, one per registered hotkey."""
        st = self.bt.storage.Commitments
        out = {}
        for n in self.neurons():
            record = self._try(lambda n=n: self.client.query(
                st.CommitmentOf, [self.netuid, n.hotkey], block=block))
            entry = parse_entry(record)
            if entry:
                out[n.hotkey] = entry
        return out

    def set_weights(self, uids, weights):
        intent = self.bt.SetWeights(netuid=self.netuid, uids=list(uids), weights=list(weights))
        result = self._try(lambda: self.client.execute(intent, self.wallet))
        return bool(getattr(result, "success", False))


def _public_key(ss58):
    from bittensor_core import Keypair
    return bytes(Keypair(ss58_address=ss58).public_key)


def _as_bytes(value):
    if isinstance(value, str):
        return bytes.fromhex(value.removeprefix("0x"))
    return bytes(value)


def parse_entry(record):
    """The timelocked field of a CommitmentOf record, or None."""
    if not record:
        return None
    for field in (record.get("info") or {}).get("fields") or []:
        if isinstance(field, dict) and "TimelockEncrypted" in field:
            sealed = field["TimelockEncrypted"]
            return Entry(_as_bytes(sealed["encrypted"]), int(sealed["reveal_round"]), int(record.get("block") or 0))
    return None
