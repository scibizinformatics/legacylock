#!/usr/bin/env bash
# Compares the Python redeem-script/address derivation with the official CashScript SDK.
# Run AFTER compiling the artifact. Needs Node + `npm install` in sidecar/ (network). A mismatch means
# blockchain/cashscript_service.py::_build_redeem_script must be fixed before using any real funds.
set -euo pipefail
cd "$(dirname "$0")/.."
ART="${1:-contracts/artifacts/DeadMansSwitch.json}"
PY=$(python3 scripts/derive_address.py --artifact "$ART" \
  --owner-pkh 751e76e8199196d454941c45d1b3a323f1433bd6 \
  --beneficiary-pkh 0202020202020202020202020202020202020202 \
  --recovery-pkh 0303030303030303030303030303030303030303 \
  --period-seconds 600 --amount 100000 --miner-fee 1000)
[ -d sidecar/node_modules ] || (cd sidecar && npm install)
JS=$(echo "$PY" | node sidecar/derive_address.mjs "$ART")
A=$(echo "$PY" | python3 -c 'import json,sys; print(json.load(sys.stdin)["redeem_script"])')
B=$(echo "$JS" | python3 -c 'import json,sys; print(json.load(sys.stdin)["redeem_script"])')
if [ "$A" = "$B" ]; then echo "MATCH: redeem scripts are identical"; else
  echo "MISMATCH"; echo "python: $A"; echo "sdk:    $B"; exit 1; fi
