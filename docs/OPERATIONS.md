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
| Part | Where | Notes |
|---|---|---|
| Website | Vercel, <https://sunbar-sable.vercel.app> | `cd web && vercel deploy --prod` |
| Backend `deploy/api.py` | Render free web service `sunbar-api` | Deploy by hand in the dashboard after a change |
| Database | Render free Postgres `sunbar-db` | No outside access. **Expires 27 January 2027** |
| Publisher `sunbar/publish.py` | The validator's PC | Settings in `data/publish.env` (not committed) |

The miner, validator and wallet keys are **not** hosted. The publisher sends only what the local feed already
shows, so no sealed forecast leaves the PC. If the PC is off, the site keeps the last snapshot and says it is
not live. The free service sleeps when idle, so the first request after a pause can take up to a minute.
