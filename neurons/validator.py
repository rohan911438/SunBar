"""Sunbar validator: read at the close, open after the reveal, score, set weights."""
import pathlib

import common

from sunbar import runtime
from sunbar.ledger import Ledger
from sunbar.validator import Validator


def main():
    p = common.parser(__doc__, "live")
    p.add_argument("--ledger", help="SQLite file (default data/ledger-<netuid>.db)")
    a = p.parse_args()
    _, chain, inputs, alphas = common.setup(a)
    ledger = Ledger(a.ledger or pathlib.Path(a.data) / f"ledger-{a.network}-{a.netuid}.db")
    loop = runtime.ValidatorLoop(Validator(chain, ledger, a.netuid, alphas), inputs)
    runtime.log(event="validator_started", netuid=a.netuid, network=a.network)
    runtime.forever(loop, once=a.once)


if __name__ == "__main__":
    main()
