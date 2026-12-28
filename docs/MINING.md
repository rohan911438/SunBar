<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Run a Sunbar miner

About 30 minutes, most of it downloading. Linux or WSL2 (Windows is not supported natively), Python 3.12+,
4 GB of free memory, 3 GB of disk.

> **Testnet only.** Sunbar is **subnet 806** on testnet.

```mermaid
flowchart LR
    A["1 · Install"] --> B["2 · Wallet and register"] --> C["3 · Run the miner"] --> D["4 · Beat the bar"]
```

## 1. Install
```bash
git clone https://github.com/rohan911438/SunBar && cd SunBar
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt bittensor==11.3.17
bash scripts/download_data.sh          # about 1.7 GB, safe to run again
python -m unittest discover -s tests -t .
```

## 2. Wallet and registration
```bash
btcli wallet create -w sunbar_miner -H default     # you choose the password; keep the recovery words offline
btcli tx burned-register --netuid 806 -w sunbar_miner --network test
```
Registering needs a little test TAO in the coldkey. The miner itself only uses the **hotkey**, so the
coldkey can stay offline afterwards.

## 3. Run
```bash
python neurons/miner.py --netuid 806 --wallet sunbar_miner
```
Every half hour, a few minutes before the close, it prints one `committed` line. At night it prints
`night`. If the weather service or the model fails it prints `fallback` and sends the bar itself, which
earns nothing but keeps your coverage up.

## 4. Earning
You are paid only if your **median** makes the combined forecast better than it already was.
- You need 5 scored days and to answer at least 80% of daylight items each day.
- Your q10 and q90 are not scored; the validator builds the range from your median's past errors.
- Running the reference model unchanged, after someone else already does, earns nothing.

To improve it, change `sunbar/model.py` (more weather models, satellite data) and retrain with
`python scripts/train_miner.py`.

## Try it on a local chain
Needs Docker.
```bash
docker run -d --name sunbar-localnet -p 127.0.0.1:9944:9944 ghcr.io/raofoundation/subtensor-localnet:latest False
# wait until `docker ps` says healthy (several minutes)
python scripts/localnet.py setup && python scripts/localnet.py join     # throwaway dev keys
python neurons/miner.py --network local --netuid 2 --wallet miner1 --wallet-path ~/.sunbar-local/wallets
```
