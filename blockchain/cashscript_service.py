"""CashScript integration: artifact loading, contract instantiation and spend-transaction building.

Instantiation (redeem script + address) is done in pure Python from a compiled artifact
(`cashc` output). The encoding rules mirror the CashScript SDK but have NOT yet been
cross-checked against it or against Chipnet; see docs/TECHNICAL.md ("Week 1 spike").
"""
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from . import cashaddr, script
from .address_validator import prefix_for
from .errors import ArtifactError, ContractRuleViolation, InsufficientFunds, InvalidTransaction
from .tx_builder import SEQUENCE_FINAL, SIGHASH_ALL_FORKID, Tx, TxInput, TxOutput, signature_hash

SECONDS_PER_UNIT = 512
MAX_UNITS = 0xFFFF
TIME_TYPE_FLAG = 1 << 22
DUST_SATS = 546
OWNER_FUNCTIONS = ("checkIn", "recover")


def load_artifact(path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise ArtifactError(
            f"Compiled CashScript artifact not found at {p}. Run scripts/compile_contract.sh first.")
    try:
        artifact = json.loads(p.read_text())
    except ValueError:
        raise ArtifactError("Artifact is not valid JSON.")
    for key in ("contractName", "constructorInputs", "abi", "bytecode"):
        if key not in artifact:
            raise ArtifactError(f"Artifact is missing '{key}'.")
    return artifact


def artifact_hash(artifact: dict) -> str:
    canonical = json.dumps(artifact, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(canonical).hexdigest()


def encode_time_period(seconds: int):
    """Seconds -> (BIP68 time-based sequence value, effective seconds). Rounds up to 512 s units."""
    units = math.ceil(seconds / SECONDS_PER_UNIT)
    if units < 1 or units > MAX_UNITS:
        raise ContractRuleViolation(
            f"Inactivity period must be between {SECONDS_PER_UNIT} and {MAX_UNITS * SECONDS_PER_UNIT} seconds.")
    return TIME_TYPE_FLAG | units, units * SECONDS_PER_UNIT


@dataclass(frozen=True)
class ContractParams:
    owner_pkh: bytes
    beneficiary_pkh: bytes
    recovery_pkh: bytes
    period: int  # encoded BIP68 value
    amount: int
    miner_fee: int

    def by_name(self) -> dict:
        return {"ownerPkh": self.owner_pkh, "beneficiaryPkh": self.beneficiary_pkh,
                "recoveryPkh": self.recovery_pkh, "period": self.period,
                "amount": self.amount, "minerFee": self.miner_fee}


class ContractSpec:
    def __init__(self, artifact: dict, params: ContractParams, network: str, address_type: str = "p2sh32"):
        if address_type not in ("p2sh32", "p2sh20"):
            raise ArtifactError("address_type must be p2sh32 or p2sh20.")
        self.artifact, self.params, self.network, self.address_type = artifact, params, network, address_type
        self.redeem_script = self._build_redeem_script()

    def _build_redeem_script(self) -> bytes:
        values, encoded = self.params.by_name(), []
        for inp in self.artifact["constructorInputs"]:
            name, typ = inp["name"], inp["type"]
            if name not in values:
                raise ArtifactError(f"Artifact constructor input '{name}' is not supported by the backend.")
            value = values[name]
            if typ.startswith("bytes"):
                size = int(typ[5:] or 0)
                if size and len(value) != size:
                    raise ArtifactError(f"Constructor input '{name}' must be {size} bytes.")
                encoded.append(script.push_data(value))
            elif typ == "int":
                encoded.append(script.push_int(value))
            else:
                raise ArtifactError(f"Unsupported constructor type '{typ}'.")
        # CashScript prepends constructor arguments in reverse order.
        return b"".join(reversed(encoded)) + script.asm_to_bytecode(self.artifact["bytecode"])

    @property
    def locking_bytecode(self) -> bytes:
        if self.address_type == "p2sh32":
            return script.p2sh32_locking_bytecode(script.hash256(self.redeem_script))
        return script.p2sh20_locking_bytecode(script.hash160(self.redeem_script))

    @property
    def address(self) -> str:
        payload = self.locking_bytecode[2:-1]  # the 32-byte (p2sh32) or 20-byte (p2sh20) script hash
        return cashaddr.encode(prefix_for(self.network), cashaddr.TYPE_P2SH, payload)

    def selector(self, function: str) -> int:
        names = [f["name"] for f in self.artifact["abi"]]
        if function not in names:
            raise ArtifactError(f"Artifact has no function '{function}'.")
        return names.index(function)

    def unlocking_script(self, function: str, args=()) -> bytes:
        """Args are raw byte strings (e.g. signature, pubkey) in declaration order."""
        out = b"".join(script.push_data(a) for a in reversed(list(args)))
        if len(self.artifact["abi"]) > 1:
            out += script.push_int(self.selector(function))
        return out + script.push_data(self.redeem_script)

    @property
    def beneficiary_locking(self) -> bytes:
        return script.p2pkh_locking_bytecode(self.params.beneficiary_pkh)

    @property
    def recovery_locking(self) -> bytes:
        return script.p2pkh_locking_bytecode(self.params.recovery_pkh)


# --------------------------------------------------------------------------- tx building
def build_claim_tx(spec: ContractSpec, utxo_txid: str, utxo_vout: int, utxo_value: int):
    """Return (tx, function_name). The claim path needs no signature."""
    p, fee = spec.params, spec.params.miner_fee
    sweep = utxo_value < p.amount + fee + DUST_SATS
    function = "claimAll" if sweep else "claim"
    if sweep and utxo_value <= fee + DUST_SATS:
        raise InsufficientFunds("Contract balance is too small to pay the miner fee.")
    outputs = ([TxOutput(utxo_value - fee, spec.beneficiary_locking)] if sweep else
               [TxOutput(p.amount, spec.beneficiary_locking),
                TxOutput(utxo_value - p.amount - fee, spec.locking_bytecode)])
    inp = TxInput(utxo_txid, utxo_vout, sequence=p.period,
                  unlocking_script=spec.unlocking_script(function))
    return Tx([inp], outputs), function


def build_owner_spend_tx(spec: ContractSpec, function: str, utxo_txid: str, utxo_vout: int, utxo_value: int) -> Tx:
    if function not in OWNER_FUNCTIONS:
        raise ArtifactError("Unsupported owner function.")
    fee = spec.params.miner_fee
    if utxo_value <= fee + DUST_SATS:
        raise InsufficientFunds("Contract balance is too small to pay the miner fee.")
    dest = spec.locking_bytecode if function == "checkIn" else spec.recovery_locking
    return Tx([TxInput(utxo_txid, utxo_vout, sequence=SEQUENCE_FINAL)], [TxOutput(utxo_value - fee, dest)])


def owner_sighash(spec: ContractSpec, tx: Tx, utxo_value: int) -> bytes:
    return signature_hash(tx, 0, spec.redeem_script, utxo_value, SIGHASH_ALL_FORKID)


def check_signature_format(signature: bytes):
    """Structural check only. Cryptographic validity is enforced by the BCH node when the
    contract script is evaluated at broadcast time."""
    if len(signature) == 65 and signature[-1] == SIGHASH_ALL_FORKID:
        return
    if 9 <= len(signature) <= 73 and signature[0] == 0x30 and signature[-1] == SIGHASH_ALL_FORKID:
        return
    raise InvalidTransaction("Signature must be 65-byte Schnorr or DER ECDSA with SIGHASH_ALL|FORKID (0x41).")


def finalize_owner_spend(spec: ContractSpec, tx: Tx, function: str, pubkey: bytes, signature: bytes) -> Tx:
    check_signature_format(signature)
    if script.hash160(pubkey) != spec.params.owner_pkh:
        raise InvalidTransaction("Public key does not match the contract owner.")
    # checkIn/recover declare (pubkey ownerPk, sig ownerSig)
    tx.inputs[0].unlocking_script = spec.unlocking_script(function, (pubkey, signature))
    return tx


# --------------------------------------------------------------------------- covenant mirror
def validate_covenant(spec: ContractSpec, function: str, tx: Tx, input_value: int):
    """Client-side mirror of the contract's output rules, used to reject bad transactions
    before broadcast. The on-chain script remains the only authority."""
    p, fee = spec.params, spec.params.miner_fee

    def fail(msg):
        raise ContractRuleViolation(f"{function}: {msg}")

    if len(tx.inputs) < 1:
        fail("transaction has no inputs")
    if function == "claim":
        if tx.version < 2:
            fail("transaction version must be >= 2 for relative time-locks")
        if tx.inputs[0].sequence < p.period or not (tx.inputs[0].sequence & TIME_TYPE_FLAG) \
                or tx.inputs[0].sequence & 0x80000000:
            fail("input sequence does not satisfy the relative time-lock")
        if input_value < p.amount + fee + DUST_SATS:
            fail("balance too small for a partial claim; use claimAll")
        if len(tx.outputs) != 2:
            fail("must have exactly two outputs")
        if tx.outputs[0] != TxOutput(p.amount, spec.beneficiary_locking):
            fail("output 0 must pay the release amount to the beneficiary")
        if tx.outputs[1] != TxOutput(input_value - p.amount - fee, spec.locking_bytecode):
            fail("output 1 must return the remaining balance to the contract")
    elif function == "claimAll":
        if tx.version < 2 or tx.inputs[0].sequence < p.period or tx.inputs[0].sequence & 0x80000000:
            fail("input sequence does not satisfy the relative time-lock")
        if input_value >= p.amount + fee + DUST_SATS:
            fail("balance is large enough for a normal claim")
        if len(tx.outputs) != 1 or tx.outputs[0].locking_bytecode != spec.beneficiary_locking \
                or tx.outputs[0].value < input_value - fee or tx.outputs[0].value > input_value:
            fail("must sweep the balance (minus miner fee) to the beneficiary")
    elif function == "checkIn":
        if tx.outputs[0].locking_bytecode != spec.locking_bytecode or tx.outputs[0].value < input_value - fee:
            fail("output 0 must return the funds to the contract")
    elif function == "recover":
        if len(tx.outputs) != 1 or tx.outputs[0].locking_bytecode != spec.recovery_locking \
                or tx.outputs[0].value < input_value - fee:
            fail("must send the balance to the recovery address")
    else:
        fail("unknown function")
