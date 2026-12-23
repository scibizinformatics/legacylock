
import asyncio
import json
import re
import sys
from pathlib import Path

from cashscript_py import Contract, ElectrumNetworkProvider


# ============================================================
# DEAD MAN'S SWITCH - CASH SCRIPT PYTHON SDK
# Network: CHIPNET
# SDK: cashscript-py
# Mode: READ-ONLY INSPECTION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

# Supports both normal filenames and the uploaded filenames.
def find_file(normal_name, uploaded_name):
    normal_path = BASE_DIR / normal_name
    uploaded_path = BASE_DIR / uploaded_name

    if normal_path.exists():
        return normal_path

    if uploaded_path.exists():
        return uploaded_path

    raise FileNotFoundError(
        f"Missing file: {normal_name} or {uploaded_name}"
    )


CASH_PATH = find_file(
    "DeadMansSwitch.cash",
    "DeadMansSwitch(1).cash"
)

ARTIFACT_PATH = find_file(
    "DeadMansSwitch.json",
    "DeadMansSwitch(1).json"
)

CONFIG_PATH = BASE_DIR / "config.json"


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def validate_hex(name, value, expected_bytes):
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a hexadecimal string.")

    if not re.fullmatch(r"[0-9a-fA-F]+", value):
        raise ValueError(f"{name} contains invalid hexadecimal characters.")

    if len(value) != expected_bytes * 2:
        raise ValueError(
            f"{name} must contain exactly {expected_bytes} bytes."
        )

    return bytes.fromhex(value)


def validate_files(source, artifact, config):
    if artifact.get("contractName") != "DeadMansSwitch":
        raise ValueError("Incorrect contract name in artifact.")

    if artifact.get("source", "").strip() != source.strip():
        raise ValueError(
            "CashScript source and JSON artifact do not match. "
            "Compile the .cash file again."
        )

    compiler = artifact.get("compiler", {})
    compiler_version = compiler.get("version", "")

    if not compiler_version.startswith("0.13."):
        raise ValueError(
            f"Expected CashScript compiler 0.13.x, got {compiler_version}."
        )

    expected_constructor = [
        ("ownerPk", "pubkey"),
        ("beneficiaryPkh", "bytes20"),
        ("inactivityPeriod", "int"),
        ("releaseAmount", "int"),
        ("recoveryPkh", "bytes20"),
    ]

    actual_constructor = [
        (item.get("name"), item.get("type"))
        for item in artifact.get("constructorInputs", [])
    ]

    if actual_constructor != expected_constructor:
        raise ValueError("Artifact constructor parameters do not match.")

    expected_functions = {"checkIn", "claim", "recover"}
    actual_functions = {
        item.get("name") for item in artifact.get("abi", [])
    }

    if actual_functions != expected_functions:
        raise ValueError("Artifact ABI functions do not match.")

    owner_pk = validate_hex(
        "owner_pubkey", config.get("owner_pubkey"), 33
    )

    beneficiary_pkh = validate_hex(
        "beneficiary_hash160",
        config.get("beneficiary_hash160"),
        20
    )

    recovery_pkh = validate_hex(
        "recovery_hash160",
        config.get("recovery_hash160"),
        20
    )

    inactivity_period = config.get("inactivity_period_blocks")
    release_amount = config.get("release_amount_satoshis")

    if (
        isinstance(inactivity_period, bool)
        or not isinstance(inactivity_period, int)
        or inactivity_period <= 0
    ):
        raise ValueError("inactivity_period_blocks must be a positive integer.")

    if (
        isinstance(release_amount, bool)
        or not isinstance(release_amount, int)
        or release_amount < 546
    ):
        raise ValueError("release_amount_satoshis must be at least 546.")

    constructor_args = [
        owner_pk,
        beneficiary_pkh,
        inactivity_period,
        release_amount,
        recovery_pkh,
    ]

    return constructor_args


async def main():
    print("=" * 48)
    print("       DEAD MAN'S SWITCH - PYTHON SDK")
    print("=" * 48)

    try:
        # ----------------------------------------------------
        # 1. LOAD FILES
        # ----------------------------------------------------
        print("\n[1] Loading contract files...")

        source = CASH_PATH.read_text(encoding="utf-8")
        artifact = load_json(ARTIFACT_PATH)
        config = load_json(CONFIG_PATH)

        print("[OK] CASH source loaded.")
        print("[OK] JSON artifact loaded.")
        print("[OK] Configuration loaded.")

        # ----------------------------------------------------
        # 2. VALIDATE FILES AND CONFIGURATION
        # ----------------------------------------------------
        print("\n[2] Validating contract and configuration...")

        constructor_args = validate_files(
            source,
            artifact,
            config
        )

        print("[OK] Contract source and artifact match.")
        print("[OK] Contract name verified.")
        print("[OK] CashScript compiler version verified.")
        print("[OK] Constructor parameters verified.")
        print("[OK] Owner public key format verified.")
        print("[OK] Beneficiary HASH160 format verified.")
        print("[OK] Recovery HASH160 format verified.")
        print("[OK] Contract configuration validated.")

        # ----------------------------------------------------
        # 3. CONNECT TO CHIPNET
        # ----------------------------------------------------
        print("\n[3] Connecting to Bitcoin Cash CHIPNET...")

        provider = ElectrumNetworkProvider("chipnet")

        print("[OK] CHIPNET provider initialized.")

        # ----------------------------------------------------
        # 4. INITIALIZE CONTRACT
        # ----------------------------------------------------
        print("\n[4] Initializing smart contract...")

        contract = Contract(
            artifact,
            constructor_args,
            provider
        )

        print("[OK] Contract initialized.")

        # ----------------------------------------------------
        # 5. CONTRACT INFORMATION
        # ----------------------------------------------------
        print("\n[5] Contract information")

        print(f"Contract Name: {contract.name}")
        print("Network: CHIPNET")
        print(f"Contract Address: {contract.address}")
        print(f"Contract Size: {contract.bytesize} bytes")
        print(f"Opcode Count: {contract.opcount}")

        # ----------------------------------------------------
        # 6. AVAILABLE FUNCTIONS
        # ----------------------------------------------------
        print("\n[6] Available contract functions")

        for function in artifact["abi"]:
            function_name = function["name"]
            parameters = ", ".join(
                item["name"] for item in function["inputs"]
            )
            print(f"- {function_name}({parameters})")

        # ----------------------------------------------------
        # 7. CONTRACT BALANCE
        # ----------------------------------------------------
        print("\n[7] Checking contract balance...")

        balance = await contract.get_balance()

        print(f"Contract Balance: {balance} satoshis")
        print(f"Contract Balance: {balance / 100_000_000:.8f} BCH")

        # ----------------------------------------------------
        # 8. CONTRACT UTXOS
        # ----------------------------------------------------
        print("\n[8] Retrieving contract UTXOs...")

        utxos = await contract.get_utxos()

        if not utxos:
            print("[INFO] No UTXOs found.")
        else:
            print(f"[OK] Found {len(utxos)} UTXO(s).")

            for index, utxo in enumerate(utxos, start=1):
                print(f"\nUTXO #{index}")
                print(f"TXID: {utxo.txid}")
                print(f"VOUT: {utxo.vout}")
                print(f"Amount: {utxo.satoshis} satoshis")

        # ----------------------------------------------------
        # 9. FINAL RESULT
        # ----------------------------------------------------
        print("\n" + "=" * 48)
        print("          INSPECTION SUCCESSFUL")
        print("=" * 48)

        print("Contract: DeadMansSwitch")
        print("SDK: cashscript-py")
        print("Network: CHIPNET")
        print("Transaction Broadcast: NO")
        print("Private Keys Required: NO")
        print("\nRead-only inspection completed.")

    except FileNotFoundError as error:
        print(f"\n[ERROR] {error}")
        sys.exit(1)

    except json.JSONDecodeError as error:
        print(f"\n[ERROR] Invalid JSON file: {error}")
        sys.exit(1)

    except Exception as error:
        print(f"\n[ERROR] {type(error).__name__}: {error}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
