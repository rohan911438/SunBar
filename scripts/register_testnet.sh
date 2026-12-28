#!/usr/bin/env bash
# Prompt 02: register the Sunbar subnet on TESTNET. Run it yourself: btcli asks for your password.
#   bash scripts/register_testnet.sh            # balance, cost and dry run only
#   bash scripts/register_testnet.sh register   # spends test TAO, after btcli's own confirmation
set -euo pipefail
BTCLI="${BTCLI:-$HOME/bt-venv/bin/btcli}"
WALLET="${WALLET:-sunbar}"
NET=test     # never mainnet

echo "Balance:";           "$BTCLI" query balance --coldkey "$WALLET" --network $NET
echo "Registration cost:"; "$BTCLI" query subnet-registration-cost --network $NET
"$BTCLI" tx register-subnet --dry-run --network $NET -w "$WALLET"

if [ "${1:-}" = register ]; then
  "$BTCLI" tx register-subnet --network $NET -w "$WALLET"
  echo "Balance after:"; "$BTCLI" query balance --coldkey "$WALLET" --network $NET
  cat <<MSG
Note the NetUID above, then:
  $BTCLI tx start-call --netuid <NETUID> --network $NET -w $WALLET      # when the chain allows it
  $BTCLI tx set-hyperparameter --netuid <NETUID> --name min_allowed_weights --value 1 --network $NET -w $WALLET
  $BTCLI tx burned-register --netuid <NETUID> --network $NET -w $WALLET # repeat per miner and validator hotkey
MSG
else
  echo "Nothing was spent. Add 'register' to do it."
fi
