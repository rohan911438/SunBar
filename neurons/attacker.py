"""A dishonest miner, for testing our own subnet on test or local only."""
import common

from sunbar import attacks, model, runtime


def main():
    p = common.parser(__doc__, "live-attacker")
    p.add_argument("--mode", required=True, choices=attacks.MODES)
    p.add_argument("--victim", help="hotkey address to copy (replay-ciphertext)")
    p.add_argument("--models", default=str(common.ROOT / "models"))
    a = p.parse_args()
    if a.mode == "replay-ciphertext" and not a.victim:
        p.error("replay-ciphertext needs --victim")
    a.live = f"{a.live}-{a.wallet}"
    wallet, chain, inputs, alphas = common.setup(a)
    loop = attacks.Attacker(a.mode, chain, inputs, wallet.hotkey.ss58_address, a.netuid, alphas,
                            model.Reference(a.models), victim=a.victim)
    runtime.forever(loop, once=a.once)


if __name__ == "__main__":
    main()
