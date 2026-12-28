"""One validator step at a time: take the round at its close, open it, settle it, score, set weights.

Nothing here sleeps or reads the clock; the caller passes `now`, so the same code
runs live, in tests and in attack simulations.
"""
import numpy as np
import pandas as pd

from . import bar as B
from . import protocol, rounds, scoring
from .chain import NotYetRevealed, Unavailable

WINDOW_DAYS = 30
SETTLE_AFTER = 6 * 3600        # score an item this long after its period ended
VOID_AFTER = 24 * 3600         # no outturn by then: void
READ_GRACE = 45 * 60           # the close block must be read within this time


class Validator:
    def __init__(self, chain, ledger, netuid, alphas, cfg=scoring.Config()):
        self.chain, self.ledger, self.netuid, self.alphas, self.cfg = chain, ledger, netuid, alphas, cfg

    # -- at the close --------------------------------------------------------
    def take_round(self, boundary, now, forecasts, actuals):
        """Read the sealed entries at the close block and fix the bar for the round."""
        r = rounds.Round(boundary)
        if now < r.close or self.ledger.round_status(boundary):
            return None
        if now > r.close + READ_GRACE:
            self.ledger.add_round(boundary, None, "void", "close missed")
            return "void"
        try:
            block = self.chain.block_at(r.close)
            entries = self.chain.entries_at(block)
            neurons = {n.hotkey: n for n in self.chain.neurons()}
            owners = self.chain.owner_hotkeys()
        except Unavailable:
            return None            # try again on the next tick
        try:
            targets, _ = B.live_items(forecasts, actuals, pd.Timestamp(boundary, unit="s", tz="UTC"), self.alphas)
        except (ValueError, KeyError) as e:
            self.ledger.add_round(boundary, block, "void", f"no bar: {e}")
            return "void"
        items = [(int(t.lead), int(t.end.timestamp()), float(t.N), float(t.b10), float(t.b50), float(t.b90),
                  float(t.cap))
                 for t in targets.itertuples()]
        sealed = []
        for hotkey, e in entries.items():
            n = neurons.get(hotkey)
            # an entry aimed at another round's reveal is an old or a future one
            if n is None or hotkey in owners or e.reveal_round != r.reveal_round or e.block > block:
                continue
            sealed.append((hotkey, e.sealed, e.reveal_round, e.block, n.registered_at, n.public_key))
        status = "taken" if items else "night"
        self.ledger.add_round(boundary, block, status, "", items, sealed if items else ())
        return status

    # -- after the reveal ----------------------------------------------------
    def open_entries(self, now):
        opened = 0
        for row in self.ledger.unopened():
            if now < rounds.Round(row["boundary"]).reveal:
                continue
            try:
                plain = self.chain.open(row["payload"], row["reveal_round"])
                cap = self._capacity(row["boundary"])
                out = protocol.decode(plain, self.netuid, row["public_key"],
                                      protocol.round_id(row["boundary"]), cap)
                self.ledger.record_opened(row["boundary"], row["hotkey"], out)
                opened += 1
            except NotYetRevealed:
                continue
            except protocol.Rejected as e:
                self.ledger.record_opened(row["boundary"], row["hotkey"], reason=str(e))
            except Exception as e:           # noqa: BLE001  a bad ciphertext must not stop the others
                if now > row["boundary"] + SETTLE_AFTER:
                    self.ledger.record_opened(row["boundary"], row["hotkey"], reason=f"unreadable: {type(e).__name__}")
        return opened

    def _capacity(self, boundary):
        r = self.ledger.db.execute("SELECT MAX(cap) c FROM items WHERE boundary=?", (boundary,)).fetchone()
        return r["c"]

    # -- after the outturn ---------------------------------------------------
    def settle(self, now, actuals):
        done = 0
        for item in self.ledger.unsettled():
            if now < item["target_end"] + SETTLE_AFTER:
                continue
            end = pd.Timestamp(item["target_end"], unit="s", tz="UTC")
            y = actuals.y.get(end)
            if y is not None and np.isfinite(y):
                bad = not 0 <= y <= item["cap"]
                self.ledger.settle(item["boundary"], item["lead"], now,
                                   y=None if bad else float(y), void="impossible outturn" if bad else None)
                done += 1
            elif now > item["target_end"] + VOID_AFTER:
                self.ledger.settle(item["boundary"], item["lead"], now, void="no outturn")
        return done

    # -- scoring -------------------------------------------------------------
    def score(self, now, owners=None, seed=None):
        """Weights by hotkey from the ledger alone, or None if there is nothing to score."""
        since = now - WINDOW_DAYS * 86400
        items = self.ledger.scored_items(since, now)
        if not items:
            return None
        owners = set(self.chain.owner_hotkeys() if owners is None else owners)
        seed = now // 86400 if seed is None else seed
        index = {(r["boundary"], r["lead"]): i for i, r in enumerate(items)}
        y = np.array([r["y"] for r in items])
        bar = np.array([[r["b10"], r["b50"], r["b90"]] for r in items])
        day = np.array([r["target_end"] // 86400 for r in items])
        day -= day.min()
        forecasts = {}
        for f in self.ledger.forecasts_since(since):
            i = index.get((f["boundary"], f["lead"]))
            if i is None:
                continue
            q = forecasts.setdefault(f["hotkey"], np.full((len(items), 3), np.nan))
            q[i] = f["q10"], f["q50"], f["q90"]
        registered = self.ledger.registrations()
        weights, withheld, diag = scoring.allocate(y, bar, day, forecasts, registered, seed=seed,
                                                   cfg=self.cfg, owner=owners, factors=scoring.public_factors(
                                                       [r["target_end"] // 1800 % 48 for r in items],
                                                       [r["lead"] for r in items]))
        detail = {"items": len(items), "miners": len(forecasts), "skill_lo": diag["skill_lo"],
                  "groups": diag["groups"], "derived": diag["derived"],
                  # how to correct each paid miner's next median; the feed serves exactly this
                  "calibration": {m: [b.tolist(), e.tolist()] for m, (b, e) in diag["calibration"].items()
                                  if m in weights}}
        return {"run_at": now, "seed": seed, "weights": weights, "withheld": withheld,
                "owners": sorted(owners), "detail": detail}

    def set_weights(self, now):
        """Score and publish. The withheld share goes to the owner hotkey, which the chain burns or recycles."""
        run = self.score(now)
        if run is None:
            return None
        self.ledger.add_run(run["run_at"], run["seed"], run["weights"], run["withheld"], run["owners"],
                            run["detail"])
        try:
            uids, values = chain_weights(run, self.chain.neurons())
            if uids and self.chain.set_weights(uids, values):
                self.ledger.mark_applied(run["run_at"])
                run["applied"] = True
        except Unavailable:
            pass                    # the last weights stay on chain
        return run


def chain_weights(run, neurons):
    """(uids, weights) with the withheld share on the owner."""
    uid = {n.hotkey: n.uid for n in neurons}
    out = {uid[h]: w for h, w in run["weights"].items() if h in uid and w > 0}
    owner = next((uid[h] for h in run["owners"] if h in uid), None)
    rest = 1.0 - sum(out.values())
    if owner is not None and rest > 1e-9:
        out[owner] = out.get(owner, 0.0) + rest
    return sorted(out), [out[u] for u in sorted(out)]
