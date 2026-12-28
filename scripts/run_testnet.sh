#!/usr/bin/env bash
# Run the collector, miner, validator and website for testnet subnet 806. Ctrl+C stops all four.
# Run from a WSL terminal:  bash scripts/run_testnet.sh
cd "$(dirname "$0")/.." || exit 1
mkdir -p data
trap 'trap - INT TERM EXIT; kill $(jobs -p) 2>/dev/null' INT TERM EXIT

~/paper-venv/bin/python -m sunbar.collector --root data/live --every 600 --cycles 100000 >> data/collector.log 2>&1 &
~/bt-venv/bin/python neurons/miner.py --network test --netuid 806 --wallet mywallet --hotkey miner1 >> data/miner-test.log 2>&1 &
~/bt-venv/bin/python neurons/validator.py --network test --netuid 806 --wallet sunbar >> data/validator-test.log 2>&1 &
~/paper-venv/bin/python -m sunbar.feed --ledger data/ledger-test-806.db --port 8787 >> data/feed.log 2>&1 &

echo "Running. Website: http://127.0.0.1:8787   Logs: data/*.log   Stop: Ctrl+C"
wait -n
echo "One program exited, stopping the rest. Check data/*.log."
