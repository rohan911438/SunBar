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
