#!/usr/bin/env python3
"""Derive a contract address with the backend's pure-Python code and print JSON.

Usage (from the backend/ directory):
  python scripts/derive_address.py --artifact contracts/artifacts/DeadMansSwitch.json \
      --owner-pkh <40 hex> --beneficiary-pkh <40 hex> --recovery-pkh <40 hex> \
      --period-seconds 600 --amount 100000 --miner-fee 1000 [--network chipnet] [--address-type p2sh32]

The output's `constructor_args` are fed to sidecar/derive_address.mjs by scripts/crosscheck_address.sh
so the two implementations can be compared.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from blockchain import cashscript_service as cs  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    for name in ("owner-pkh", "beneficiary-pkh", "recovery-pkh"):
        ap.add_argument(f"--{name}", required=True)
    ap.add_argument("--period-seconds", type=int, required=True)
    ap.add_argument("--amount", type=int, required=True)
    ap.add_argument("--miner-fee", type=int, default=1000)
    ap.add_argument("--network", default="chipnet")
    ap.add_argument("--address-type", default="p2sh32")
    a = ap.parse_args()

    period, effective = cs.encode_time_period(a.period_seconds)
    params = cs.ContractParams(bytes.fromhex(a.owner_pkh), bytes.fromhex(a.beneficiary_pkh),
                               bytes.fromhex(a.recovery_pkh), period, a.amount, a.miner_fee)
    spec = cs.ContractSpec(cs.load_artifact(a.artifact), params, a.network, a.address_type)
    print(json.dumps({
        "address": spec.address,
        "address_type": a.address_type,
        "network": a.network,
        "redeem_script": spec.redeem_script.hex(),
        "locking_bytecode": spec.locking_bytecode.hex(),
        "effective_period_seconds": effective,
        "constructor_args": [
            {"name": i["name"], "type": i["type"],
             "value": str(params.by_name()[i["name"]]) if i["type"] == "int" else params.by_name()[i["name"]].hex()}
            for i in spec.artifact["constructorInputs"]],
    }, indent=2))


if __name__ == "__main__":
    main()
