<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Running it unattended

- `ops/run_service.sh` keeps one process up, restarts it after a crash and refuses to start a second copy.
- `ops/install_windows_tasks.ps1 -Netuid N` starts validator, miner and feed at Windows logon. It changes
  your scheduled tasks, so run it yourself.
- State is in `data/`: the ledger (SQLite), live snapshots with hashes, and one log per service.
- After a restart nothing is double counted: every ledger row has a natural key.
- A round whose close was missed is voided for everyone and counted on the scorecard.

## Checks
```bash
tail -n 5 data/validator.log
python scripts/replay_day.py data/ledger-test-<netuid>.db <YYYY-MM-DD>     # same weights again
python -c "from sunbar.collector import Store; print(Store('data/live').verify())"   # [] = untampered
```

**Not done yet:** the 48 hour unattended run on testnet.

## Hosted copy

```mermaid
flowchart LR
    V["Vercel<br/>website"] --> R["Render web service<br/>miner + validator + API"]
    R <--> P[("Render Postgres<br/>ledger + history")]
    R <--> C[["Testnet 806"]]
```

| Part | Where | Notes |
|---|---|---|
| Website | Vercel, <https://sunbar-sable.vercel.app> | `cd web && vercel deploy --prod` |
| Miner, validator and API (`deploy/node.py`) | Render free web service `sunbar-api` | Deploy by hand after a change |
| State | Render free Postgres `sunbar-db` | Ledger and input history. **Expires 27 January 2027** |

> [!WARNING]
> The two testnet **hotkeys** are on the host as environment variables. No coldkey, password or recovery phrase
> is there, and none should be. Do not run a second validator or miner with the same hotkeys while the host runs.

The service pings itself to stay awake; the free tier has a monthly hour limit shared with other services.
`deploy/seed.py` loads the first ledger and history once. `sunbar/publish.py` is only for running the
validator on your own PC and pushing snapshots to the hosted API.
