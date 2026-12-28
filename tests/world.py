"""A small synthetic world: inputs, a simulated chain and miners of different quality."""
import numpy as np
import pandas as pd

from sunbar import bar as B, data, protocol, rounds
from sunbar.chain import SimChain

ALPHAS = {1: 0.5, 2: 0.34, 4: 0.18, 6: 0.08}
START = int(pd.Timestamp("2025-03-01", tz="UTC").timestamp())


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class World:
    def __init__(self, seed=0, days=10):
        rng = np.random.default_rng(seed)
        ends = pd.date_range(pd.Timestamp("2025-01-01 00:30", tz="UTC"), pd.Timestamp(START, unit="s", tz="UTC")
                             + pd.Timedelta(days=days + 2), freq="30min")
        hour = ends.hour + ends.minute / 60
        clear = np.clip(np.sin((hour - 6) / 12 * np.pi), 0, None) * 6000
        cloud = rng.uniform(0.5, 1.1, len(ends))
        self.truth = pd.Series(clear * cloud, index=ends)
        self.actuals = data.pvlive_frame([(e, v, 20000.0) for e, v in self.truth.items()])
        self.forecasts = data.join_neso([pd.DataFrame(
            {"end": ends, "issued": ends - pd.Timedelta(hours=8), "N": clear * 0.8})])
        self.clock = Clock(START)
        self.chain = SimChain(netuid=1, genesis=START - 12000, clock=self.clock)
        self.chain.register("owner")

    def answer(self, boundary, noise, rng, shift=0.0, spread=400.0):
        """A miner that knows the truth up to some noise."""
        out = {}
        for h in B.LEADS:
            end = B.target_end(pd.Timestamp(boundary, unit="s", tz="UTC"), h)
            mid = float(self.truth.get(end, 0.0)) + rng.normal(0, noise)
            out[h] = tuple(max(0.0, v) for v in (mid - spread + shift, mid + shift, mid + spread + shift))
        return out

    def commit(self, neuron, boundary, forecasts):
        r = rounds.Round(boundary)
        message = protocol.encode(1, neuron.public_key, r.id, forecasts)
        self.chain.commit(neuron.hotkey, self.chain.seal(message, r.reveal_round), r.reveal_round)
