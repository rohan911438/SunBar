"""Sunbar miner: seal a forecast every round. See docs/MINING.md."""
import common

from sunbar import model, runtime


def main():
    p = common.parser(__doc__, "live-miner")
    p.add_argument("--models", default=str(common.ROOT / "models"), help="folder with the model, or \"none\" to send the bar")
    a = p.parse_args()
    a.live = a.live if a.live != str(common.ROOT / "data" / "live-miner") else f"{a.live}-{a.wallet}"
    wallet, chain, inputs, alphas = common.setup(a)
    loop = runtime.MinerLoop(chain, inputs, wallet.hotkey.ss58_address, a.netuid, alphas,
                             None if a.models == "none" else model.Reference(a.models))
    runtime.log(event="miner_started", netuid=a.netuid, network=a.network, hotkey=wallet.hotkey.ss58_address)
    runtime.forever(loop, once=a.once)


if __name__ == "__main__":
    main()
