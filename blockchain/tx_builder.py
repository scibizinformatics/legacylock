"""BCH transaction model: serialisation, parsing, and FORKID signature hashing."""
from dataclasses import dataclass, field
from typing import List

from .errors import InvalidTransaction
from .script import hash256, varint

SIGHASH_ALL_FORKID = 0x41
SEQUENCE_FINAL = 0xFFFFFFFF


@dataclass
class TxInput:
    txid: str  # display (big-endian) hex
    vout: int
    sequence: int = SEQUENCE_FINAL
    unlocking_script: bytes = b""

    def outpoint(self) -> bytes:
        return bytes.fromhex(self.txid)[::-1] + self.vout.to_bytes(4, "little")


@dataclass
class TxOutput:
    value: int
    locking_bytecode: bytes

    def serialize(self) -> bytes:
        return self.value.to_bytes(8, "little") + varint(len(self.locking_bytecode)) + self.locking_bytecode


@dataclass
class Tx:
    inputs: List[TxInput]
    outputs: List[TxOutput]
    version: int = 2
    locktime: int = 0

    def serialize(self) -> bytes:
        out = self.version.to_bytes(4, "little") + varint(len(self.inputs))
        for i in self.inputs:
            out += i.outpoint() + varint(len(i.unlocking_script)) + i.unlocking_script
            out += i.sequence.to_bytes(4, "little")
        out += varint(len(self.outputs)) + b"".join(o.serialize() for o in self.outputs)
        return out + self.locktime.to_bytes(4, "little")

    def txid(self) -> str:
        return hash256(self.serialize())[::-1].hex()


class _Reader:
    def __init__(self, data: bytes):
        self.data, self.pos = data, 0

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise InvalidTransaction("Transaction is truncated or malformed.")
        chunk = self.data[self.pos:self.pos + n]
        self.pos += n
        return chunk

    def varint(self) -> int:
        first = self.take(1)[0]
        if first < 0xFD:
            return first
        size = {0xFD: 2, 0xFE: 4, 0xFF: 8}[first]
        return int.from_bytes(self.take(size), "little")


def parse_tx(raw: bytes) -> Tx:
    r = _Reader(raw)
    version = int.from_bytes(r.take(4), "little")
    n_in = r.varint()
    if n_in == 0 or n_in > 10_000:
        raise InvalidTransaction("Transaction has an invalid input count.")
    inputs = []
    for _ in range(n_in):
        txid = r.take(32)[::-1].hex()
        vout = int.from_bytes(r.take(4), "little")
        script = r.take(r.varint())
        seq = int.from_bytes(r.take(4), "little")
        inputs.append(TxInput(txid, vout, seq, script))
    n_out = r.varint()
    if n_out > 10_000:
        raise InvalidTransaction("Transaction has an invalid output count.")
    outputs = []
    for _ in range(n_out):
        value = int.from_bytes(r.take(8), "little")
        outputs.append(TxOutput(value, r.take(r.varint())))
    locktime = int.from_bytes(r.take(4), "little")
    if r.pos != len(raw):
        raise InvalidTransaction("Trailing bytes after transaction.")
    return Tx(inputs, outputs, version, locktime)


def parse_tx_hex(raw_hex: str) -> Tx:
    try:
        return parse_tx(bytes.fromhex(raw_hex))
    except ValueError:
        raise InvalidTransaction("Transaction is not valid hex.")


def sighash_preimage(tx: Tx, index: int, script_code: bytes, value: int,
                     hashtype: int = SIGHASH_ALL_FORKID) -> bytes:
    """BIP143-style serialisation used by BCH (SIGHASH_ALL | FORKID, fork id 0)."""
    inp = tx.inputs[index]
    hash_prevouts = hash256(b"".join(i.outpoint() for i in tx.inputs))
    hash_sequence = hash256(b"".join(i.sequence.to_bytes(4, "little") for i in tx.inputs))
    hash_outputs = hash256(b"".join(o.serialize() for o in tx.outputs))
    return (
        tx.version.to_bytes(4, "little") + hash_prevouts + hash_sequence + inp.outpoint()
        + varint(len(script_code)) + script_code + value.to_bytes(8, "little")
        + inp.sequence.to_bytes(4, "little") + hash_outputs + tx.locktime.to_bytes(4, "little")
        + hashtype.to_bytes(4, "little")
    )


def signature_hash(tx: Tx, index: int, script_code: bytes, value: int,
                   hashtype: int = SIGHASH_ALL_FORKID) -> bytes:
    return hash256(sighash_preimage(tx, index, script_code, value, hashtype))
