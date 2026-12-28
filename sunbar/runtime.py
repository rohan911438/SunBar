"""The live loops of a miner and a validator. One `tick(now)` each, so they can be tested."""
import json
import math
import time
from datetime import datetime, timezone

import pandas as pd

from . import bar as B
from . import collector, model, protocol, rounds
from .chain import Unavailable

COMMIT_BEFORE_CLOSE = 8 * 60
COLLECT_EVERY = 600
WEIGHTS_EVERY = 1800


def log(**fields):
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(json.dumps({"at": stamp, **fields}, default=str), flush=True)


class Collecting:
    """Shared: refresh the live snapshots at most every COLLECT_EVERY seconds."""

    def __init__(self, inputs, fetch=None):
        self.inputs, self.fetch, self.last_collect = inputs, fetch, 0

    def collect(self, now):
        if now - self.last_collect < COLLECT_EVERY:
            return
        kwargs = {"fetch": self.fetch} if self.fetch else {}
        errors = collector.collect_once(self.inputs.store, **kwargs)
        self.last_collect = now
        if errors:
            log(event="collect_error", errors=errors)


class MinerLoop(Collecting):
    def __init__(self, chain, inputs, hotkey, netuid, alphas, predictor, weather=model.fetch_weather, fetch=None):
        super().__init__(inputs, fetch)
        self.chain, self.hotkey, self.netuid, self.alphas = chain, hotkey, netuid, alphas
        self.predictor, self.weather = predictor, weather
        self.done = set()

    def forecast(self, targets):
        """The model's quantiles, or the bar if anything it needs is missing. Never silent."""
        if self.predictor is None:                   # a bar-only miner, on purpose
            return model.bar_as_forecast(targets), "bar"
        try:
            out = self.predictor.predict(targets, self.weather())
            if not all(math.isfinite(v) for q in out.values() for v in q):
                raise ValueError("model returned a value that is not a number")
            return out, "model"
        except Exception as e:                       # noqa: BLE001  fall back, never stay silent
            log(event="fallback", reason=f"{type(e).__name__}: {e}")
            return model.bar_as_forecast(targets), "bar"

    def tick(self, now):
        self.collect(now)
        r = rounds.next_open(now)
        if r.boundary in self.done or now < r.close - COMMIT_BEFORE_CLOSE:
            return None
        me = next((n for n in self.chain.neurons() if n.hotkey == self.hotkey), None)
        if me is None:
            log(event="not_registered", hotkey=self.hotkey)
            return None
        forecasts, actuals = self.inputs.load()
        boundary = pd.Timestamp(r.boundary, unit="s", tz="UTC")
        targets, _ = B.live_items(forecasts, actuals, boundary, self.alphas)
        if not len(targets):
            self.done.add(r.boundary)
            log(event="night", round=r.id)
            return "night"
        quantiles, source = self.forecast(targets)
        message = protocol.encode(self.netuid, me.public_key, r.id, quantiles)
        self.chain.commit(self.hotkey, self.chain.seal(message, r.reveal_round), r.reveal_round)
        self.done.add(r.boundary)
        log(event="committed", round=r.id, boundary=boundary, source=source, leads=sorted(quantiles),
            block=self.chain.current_block(), message=message.hex())
        return source


class ValidatorLoop(Collecting):
    def __init__(self, validator, inputs, fetch=None):
        super().__init__(inputs, fetch)
        self.validator, self.last_weights = validator, 0

    def tick(self, now):
        self.collect(now)
        v = self.validator
        first = (int(now) // rounds.PERIOD) * rounds.PERIOD
        tables = None
        for boundary in (first, first + rounds.PERIOD):
            if now >= rounds.Round(boundary).close and not v.ledger.round_status(boundary):
                tables = tables or self.inputs.load()
                status = v.take_round(boundary, now, *tables)
                if status:
                    log(event="round", round=rounds.Round(boundary).id, status=status)
        opened = v.open_entries(now)
        if opened:
            log(event="opened", count=opened)
        if now - self.last_weights >= WEIGHTS_EVERY:
            self.last_weights = now
            tables = tables or self.inputs.load()
            v.settle(now, tables[1])
            run = v.set_weights(now)
            if run:
                log(event="weights", weights=run["weights"], withheld=round(run["withheld"], 4),
                    applied=run.get("applied", False))


def forever(loop, seconds=15, once=False):
    while True:
        try:
            loop.tick(time.time())
        except Unavailable as e:
            log(event="chain_unavailable", reason=str(e)[:200])
        except Exception as e:                       # noqa: BLE001  log and keep running
            log(event="error", reason=f"{type(e).__name__}: {e}")
        if once:
            return
        time.sleep(seconds)
