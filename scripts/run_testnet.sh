#!/usr/bin/env bash
# Run the collector, miner, validator and website for testnet subnet 806.
# A program that stops is restarted after 30 seconds. Ctrl+C stops everything.
# Run from a WSL terminal:  bash scripts/run_testnet.sh
cd "$(dirname "$0")/.." || exit 1
mkdir -p data
trap 'trap - INT TERM EXIT; kill 0' INT TERM EXIT

keep() {  # keep <log name> <command...>
  local log="data/$1.log"
  shift
  while true; do
    "$@" >> "$log" 2>&1
    echo "$(date -u +%FT%TZ) exited with $?, restarting in 30 s" >> "$log"
    sleep 30
  done
}

keep collector ~/paper-venv/bin/python -m sunbar.collector --root data/live --every 600 --cycles 100000 &
keep miner-test ~/bt-venv/bin/python neurons/miner.py --network test --netuid 806 --wallet mywallet --hotkey miner1 &
keep validator-test ~/bt-venv/bin/python neurons/validator.py --network test --netuid 806 --wallet sunbar &
keep feed ~/paper-venv/bin/python -m sunbar.feed --ledger data/ledger-test-806.db --port 8787 &
if [ -f data/publish.env ]; then  # hosted copy of the public results
  set -a; . data/publish.env; set +a
  keep publish ~/paper-venv/bin/python -m sunbar.publish --ledger data/ledger-test-806.db &
fi

echo "Running. Website: http://127.0.0.1:8787   Logs: data/*.log   Stop: Ctrl+C"
wait
