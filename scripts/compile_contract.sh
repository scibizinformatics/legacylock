#!/usr/bin/env bash
# Compiles contracts/DeadMansSwitch.cash into the artifact JSON the backend loads.
# Build-time only: needs Node.js and network access (npm). The Django runtime does not use Node.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p contracts/artifacts
(cd sidecar && [ -d node_modules ] || npm install) && ./sidecar/node_modules/.bin/cashc contracts/DeadMansSwitch.cash --output contracts/artifacts/DeadMansSwitch.json
echo "Artifact written to contracts/artifacts/DeadMansSwitch.json"
