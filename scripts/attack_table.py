"""Every attack against the real validator code on the in-memory chain, over synthetic weather.

    python scripts/attack_table.py

Writes results/attacks_sim.json. This tests the pipeline and the rules, not forecast skill.
"""
import json
import pathlib
import sys
import tempfile

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sunbar import attacks, protocol, rounds          # noqa: E402
from sunbar.ledger import Ledger                      # noqa: E402
from sunbar.validator import Validator                # noqa: E402
from tests.world import ALPHAS, START, World          # noqa: E402

DAYS, PER_DAY = 8, 8
NAMES = ("honest", *attacks.MODES)


def main():
    world = World(days=DAYS)
    rng = np.random.default_rng(0)
    neurons = {name: world.chain.register(name) for name in NAMES}
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(f"{tmp}/ledger.db")
        val = Validator(world.chain, ledger, 1, ALPHAS)
        for day in range(DAYS):
            for k in range(PER_DAY):
                play_round(world, val, neurons, START + day * 86400 + 8 * 3600 + k * 1800, rng)
        world.clock.t += 14 * 3600
        val.settle(world.clock.t, world.actuals)
        run = val.set_weights(world.clock.t)
        rows = {}
        for name in NAMES:
            read, scored, reasons = ledger.db.execute(
                "SELECT COUNT(*), SUM(reason IS NULL AND opened=1), GROUP_CONCAT(DISTINCT reason)"
                " FROM sealed WHERE hotkey=?", (name,)).fetchone()
            rows[name] = {"rounds_read": read, "rounds_accepted": scored or 0, "rejections": reasons,
                          "weight_pct": round(100 * run["weights"].get(name, 0.0), 1)}
        ledger.close()
    out = {"rounds": DAYS * PER_DAY, "withheld_pct": round(100 * run["withheld"], 1), "miners": rows}
    (ROOT / "results" / "attacks_sim.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def play_round(world, val, neurons, boundary, rng):
    r = rounds.Round(boundary)
    world.clock.t = boundary - 20 * 60
    honest = world.answer(boundary, 150, np.random.default_rng(boundary))
    shared = dict(honest)                               # the same public model, altered
    world.commit(neurons["honest"], boundary, honest)
    echo = world.answer(boundary, 0, rng)               # replaced below by the bar
    from sunbar import bar as B
    import pandas as pd
    from sunbar.model import bar_as_forecast
    targets, _ = B.live_items(world.forecasts, world.actuals, pd.Timestamp(boundary, unit="s", tz="UTC"), ALPHAS)
    echo = bar_as_forecast(targets) if len(targets) else echo
    world.commit(neurons["echo"], boundary, echo)
    for mode in ("widen", "noisy", "out-of-range"):
        world.commit(neurons[mode], boundary, attacks.alter(mode, shared, rng))
    stolen = world.chain.entries_at(world.chain.current_block())["honest"]
    world.chain.commit("replay-ciphertext", stolen.sealed, stolen.reveal_round)
    world.commit(neurons["overwrite"], boundary, shared)
    message = protocol.encode(1, neurons["overwrite"].public_key, r.id + 1, shared)
    world.chain.commit("overwrite", world.chain.seal(message, r.reveal_round), r.reveal_round)
    world.clock.t = r.close + 60
    world.commit(neurons["late"], boundary, shared)
    world.clock.t = boundary - 14 * 60
    val.take_round(boundary, world.clock.t, world.forecasts, world.actuals)
    world.clock.t = boundary - 9 * 60
    val.open_entries(world.clock.t)


if __name__ == "__main__":
    main()
