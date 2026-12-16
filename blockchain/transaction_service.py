"""Chain-level transaction verification helpers (no database access)."""
import re
from dataclasses import dataclass

from . import cashaddr
from .address_validator import prefix_for
from .errors import InvalidTransaction
from .script import p2pkh_locking_bytecode  # noqa: F401  (re-export convenience)

TXID_RE = re.compile(r"^[0-9a-f]{64}$")


def validate_txid(txid: str) -> str:
    if not isinstance(txid, str) or not TXID_RE.match(txid.lower()):
        raise InvalidTransaction("Transaction id must be 64 hexadecimal characters.")
    return txid.lower()


@dataclass
class FundingInfo:
    amount: int
    outputs: list  # [(vout, value)]
    confirmations: int
    block_time: object


def verify_funding(chain_tx, locking_bytecode: bytes) -> FundingInfo:
    outs = [(i, o.value) for i, o in enumerate(chain_tx.tx.outputs) if o.locking_bytecode == locking_bytecode]
    if not outs:
        raise InvalidTransaction("Transaction does not pay to this contract address.")
    return FundingInfo(sum(v for _, v in outs), outs, chain_tx.confirmations, chain_tx.block_time)


def address_from_locking(locking: bytes, network: str) -> str:
    """Best-effort address for P2PKH / P2SH locking scripts; '' otherwise."""
    prefix = prefix_for(network)
    if len(locking) == 25 and locking[:3] == b"\x76\xa9\x14" and locking[-2:] == b"\x88\xac":
        return cashaddr.encode(prefix, cashaddr.TYPE_P2PKH, locking[3:23])
    if len(locking) == 23 and locking[:2] == b"\xa9\x14" and locking[-1:] == b"\x87":
        return cashaddr.encode(prefix, cashaddr.TYPE_P2SH, locking[2:22])
    if len(locking) == 35 and locking[:2] == b"\xaa\x20" and locking[-1:] == b"\x87":
        return cashaddr.encode(prefix, cashaddr.TYPE_P2SH, locking[2:34])
    return ""


def sender_address(chain, chain_tx, network: str) -> str:
    """Best effort: address that owned the first input's previous output."""
    try:
        first = chain_tx.tx.inputs[0]
        prev = chain.get_transaction(first.txid)
        return address_from_locking(prev.tx.outputs[first.vout].locking_bytecode, network)
    except Exception:  # noqa: BLE001 - informational field only
        return ""
