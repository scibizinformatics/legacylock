"""Minimal BCH script helpers: opcodes, pushes, script numbers, ASM assembly, hashes."""
import hashlib

from .errors import ArtifactError

OPCODES = {"OP_0": 0x00, "OP_FALSE": 0x00, "OP_PUSHDATA1": 0x4C, "OP_PUSHDATA2": 0x4D,
           "OP_PUSHDATA4": 0x4E, "OP_1NEGATE": 0x4F, "OP_TRUE": 0x51}
for _i in range(1, 17):
    OPCODES[f"OP_{_i}"] = 0x50 + _i

_MAIN = (
    "NOP VER IF NOTIF VERIF VERNOTIF ELSE ENDIF VERIFY RETURN TOALTSTACK FROMALTSTACK "
    "2DROP 2DUP 3DUP 2OVER 2ROT 2SWAP IFDUP DEPTH DROP DUP NIP OVER PICK ROLL ROT SWAP TUCK "
    "CAT SPLIT NUM2BIN BIN2NUM SIZE INVERT AND OR XOR EQUAL EQUALVERIFY RESERVED1 RESERVED2 "
    "1ADD 1SUB 2MUL 2DIV NEGATE ABS NOT 0NOTEQUAL ADD SUB MUL DIV MOD LSHIFT RSHIFT "
    "BOOLAND BOOLOR NUMEQUAL NUMEQUALVERIFY NUMNOTEQUAL LESSTHAN GREATERTHAN LESSTHANOREQUAL "
    "GREATERTHANOREQUAL MIN MAX WITHIN RIPEMD160 SHA1 SHA256 HASH160 HASH256 CODESEPARATOR "
    "CHECKSIG CHECKSIGVERIFY CHECKMULTISIG CHECKMULTISIGVERIFY NOP1 CHECKLOCKTIMEVERIFY "
    "CHECKSEQUENCEVERIFY NOP4 NOP5 NOP6 NOP7 NOP8 NOP9 NOP10 CHECKDATASIG CHECKDATASIGVERIFY "
    "REVERSEBYTES"
)
for _n, _name in enumerate(_MAIN.split()):
    OPCODES["OP_" + _name] = 0x61 + _n

_INTROSPECTION = (
    "INPUTINDEX ACTIVEBYTECODE TXVERSION TXINPUTCOUNT TXOUTPUTCOUNT TXLOCKTIME UTXOVALUE "
    "UTXOBYTECODE OUTPOINTTXHASH OUTPOINTINDEX INPUTBYTECODE INPUTSEQUENCENUMBER OUTPUTVALUE "
    "OUTPUTBYTECODE UTXOTOKENCATEGORY UTXOTOKENCOMMITMENT UTXOTOKENAMOUNT OUTPUTTOKENCATEGORY "
    "OUTPUTTOKENCOMMITMENT OUTPUTTOKENAMOUNT"
)
for _n, _name in enumerate(_INTROSPECTION.split()):
    OPCODES["OP_" + _name] = 0xC0 + _n


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def hash256(data: bytes) -> bytes:
    return sha256(sha256(data))


def hash160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", sha256(data)).digest()


def varint(n: int) -> bytes:
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xFFFFFFFF:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def encode_script_num(n: int) -> bytes:
    if n == 0:
        return b""
    neg, a, out = n < 0, abs(n), bytearray()
    while a:
        out.append(a & 0xFF)
        a >>= 8
    if out[-1] & 0x80:
        out.append(0x80 if neg else 0x00)
    elif neg:
        out[-1] |= 0x80
    return bytes(out)


def push_data(data: bytes) -> bytes:
    """Minimal data push."""
    n = len(data)
    if n == 0:
        return b"\x00"
    if n == 1 and 1 <= data[0] <= 16:
        return bytes([0x50 + data[0]])
    if n == 1 and data[0] == 0x81:
        return b"\x4f"
    if n <= 75:
        return bytes([n]) + data
    if n <= 0xFF:
        return b"\x4c" + bytes([n]) + data
    if n <= 0xFFFF:
        return b"\x4d" + n.to_bytes(2, "little") + data
    return b"\x4e" + n.to_bytes(4, "little") + data


def push_int(n: int) -> bytes:
    return push_data(encode_script_num(n))


def asm_to_bytecode(asm: str) -> bytes:
    """Assemble CashScript artifact ASM (OP_ names and hex data tokens)."""
    out = bytearray()
    for token in asm.split():
        if token.startswith("OP_"):
            if token not in OPCODES:
                raise ArtifactError(f"Unknown opcode in artifact: {token}")
            out.append(OPCODES[token])
        else:
            hex_str = token[2:] if token.startswith("0x") else token
            try:
                out += push_data(bytes.fromhex(hex_str))
            except ValueError:
                raise ArtifactError(f"Unrecognised artifact token: {token}")
    return bytes(out)


def p2pkh_locking_bytecode(pkh: bytes) -> bytes:
    return b"\x76\xa9\x14" + pkh + b"\x88\xac"


def p2sh32_locking_bytecode(hash32: bytes) -> bytes:
    return b"\xaa\x20" + hash32 + b"\x87"


def p2sh20_locking_bytecode(hash20: bytes) -> bytes:
    return b"\xa9\x14" + hash20 + b"\x87"


def scripthash(locking_bytecode: bytes) -> str:
    """Electrum-protocol script hash."""
    return sha256(locking_bytecode)[::-1].hex()
