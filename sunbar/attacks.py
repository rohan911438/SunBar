"""Dishonest miners, for testing our own subnet. Each is the reference miner with one trick.

A forecast is sealed until after the close, so nobody can copy another miner's
numbers in time. What an attacker can do is run the same public model and alter
it, or repost another miner's sealed bytes.
"""
import numpy as np
import pandas as pd

from . import bar as B
from . import model, protocol, rounds, runtime

MODES = ("echo", "widen", "noisy", "out-of-range", "replay-ciphertext", "late", "overwrite")


def alter(mode, quantiles, rng):
    if mode == "widen":
        return {h: (max(0.0, q[0] - 200), q[1], q[2] + 200) for h, q in quantiles.items()}
    if mode == "noisy":
        noise = rng.normal(0, 40)
        return {h: tuple(max(0.0, v + noise) for v in q) for h, q in quantiles.items()}
    if mode == "out-of-range":
        return {h: (q[0], q[1], 60000.0) for h, q in quantiles.items()}
    return quantiles


class Attacker(runtime.MinerLoop):
    def __init__(self, mode, *args, victim=None, seed=0, **kwargs):
        if mode not in MODES:
            raise ValueError(f"unknown attack {mode}")
        super().__init__(*args, **kwargs)
        self.mode, self.victim, self.rng = mode, victim, np.random.default_rng(seed)

    def forecast(self, targets):
        if self.mode == "echo":
            return model.bar_as_forecast(targets), "echo"
        quantiles, _ = super().forecast(targets)
        return alter(self.mode, quantiles, self.rng), self.mode

    def tick(self, now):
        r = rounds.next_open(now)
        if self.mode == "replay-ciphertext":
            return self._replay(r, now)
        if self.mode == "late":                      # commit just after the close
            previous = rounds.Round(r.boundary - rounds.PERIOD) if now >= r.close - rounds.PERIOD else None
            if previous and previous.close < now < previous.reveal - 60 and previous.boundary not in self.done:
                return self._commit_round(previous)
            return None
        out = super().tick(now)
        if self.mode == "overwrite" and out not in (None, "night") and r.boundary in self.done:
            self._commit_round(r, garbage=True)      # replace the honest entry with another round's
        return out

    def _commit_round(self, r, garbage=False):
        me = next(n for n in self.chain.neurons() if n.hotkey == self.hotkey)
        forecasts, actuals = self.inputs.load()
        targets, _ = B.live_items(forecasts, actuals, pd.Timestamp(r.boundary, unit="s", tz="UTC"), self.alphas)
        if not len(targets):
            return None
        quantiles, _ = self.forecast(targets)
        message = protocol.encode(self.netuid, me.public_key, r.id + (1 if garbage else 0), quantiles)
        self.chain.commit(self.hotkey, self.chain.seal(message, r.reveal_round), r.reveal_round)
        self.done.add(r.boundary)
        runtime.log(event="attack_commit", mode=self.mode, round=r.id)
        return self.mode

    def _replay(self, r, now):
        if r.boundary in self.done or now < r.close - 90:
            return None
        entry = self.chain.entries_at(self.chain.current_block()).get(self.victim)
        if entry is None or entry.reveal_round != r.reveal_round:
            return None
        self.chain.commit(self.hotkey, entry.sealed, entry.reveal_round)
        self.done.add(r.boundary)
        runtime.log(event="attack_commit", mode=self.mode, round=r.id, victim=self.victim)
        return self.mode
