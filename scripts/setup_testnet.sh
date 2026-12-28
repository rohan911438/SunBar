#!/usr/bin/env bash
# After registration: activate the subnet and register one miner, on TESTNET. Run it yourself;
# btcli shows each step, asks you to confirm it and asks for your password.
#   bash scripts/setup_testnet.sh <netuid>
# The miner uses a second coldkey (mywallet), because hotkeys of the owner's coldkey are never paid.
set -euo pipefail
BTCLI="${BTCLI:-$HOME/bt-venv/bin/btcli}"
NETUID_="${1:?give the netuid}"
NET=test     # never mainnet
MINER_COLDKEY="${MINER_COLDKEY:-mywallet}"
MINER_HOTKEY="${MINER_HOTKEY:-miner1}"
DEST=$(sed -n 's/.*"ss58Address": *"\([^"]*\)".*/\1/p' "$HOME/.bittensor/wallets/$MINER_COLDKEY/coldkeypub.txt")
[ -n "$DEST" ] || { echo "cannot read the address of $MINER_COLDKEY"; exit 1; }

echo "1/4 start the subnet"
"$BTCLI" tx start-call --netuid "$NETUID_" --network $NET -w sunbar
echo "2/4 plain weights (no commit-reveal)"
"$BTCLI" tx set-hyperparameter --netuid "$NETUID_" --name commit_reveal_weights_enabled --value false --network $NET -w sunbar
echo "3/4 send 1.05 test TAO to $MINER_COLDKEY ($DEST) for the miner"
"$BTCLI" tx transfer --dest "$DEST" --amount 1.05 --network $NET -w sunbar
echo "4/4 register the miner (asks for the $MINER_COLDKEY password)"
"$BTCLI" tx burned-register --netuid "$NETUID_" --network $NET -w "$MINER_COLDKEY" --wallet-hotkey "$MINER_HOTKEY"
echo "Done."
