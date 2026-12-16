"""CashAddr encoding/decoding (pure Python, checksum verified)."""
from .errors import InvalidAddress

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
KNOWN_PREFIXES = ("bitcoincash", "bchtest", "bchreg")
# size code -> payload length in bytes
SIZE_BY_CODE = {0: 20, 1: 24, 2: 28, 3: 32, 4: 40, 5: 48, 6: 56, 7: 64}
CODE_BY_SIZE = {v: k for k, v in SIZE_BY_CODE.items()}

TYPE_P2PKH = 0
TYPE_P2SH = 1
TYPE_TOKEN_P2PKH = 2
TYPE_TOKEN_P2SH = 3


def _polymod(values):
    c = 1
    for d in values:
        c0 = c >> 35
        c = ((c & 0x07FFFFFFFF) << 5) ^ d
        if c0 & 0x01:
            c ^= 0x98F2BC8E61
        if c0 & 0x02:
            c ^= 0x79B76D99E2
        if c0 & 0x04:
            c ^= 0xF33E5FB3C4
        if c0 & 0x08:
            c ^= 0xAE2EABE2A8
        if c0 & 0x10:
            c ^= 0x1E4F43E470
    return c ^ 1


def _prefix_expand(prefix):
    return [ord(ch) & 0x1F for ch in prefix] + [0]


def _convertbits(data, frombits, tobits, pad):
    acc, bits, ret = 0, 0, []
    maxv = (1 << tobits) - 1
    max_acc = (1 << (frombits + tobits - 1)) - 1
    for value in data:
        if value < 0 or (value >> frombits):
            raise ValueError("invalid value")
        acc = ((acc << frombits) | value) & max_acc
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad:
        if bits:
            ret.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or ((acc << (tobits - bits)) & maxv):
        raise ValueError("invalid padding")
    return ret


def encode(prefix: str, addr_type: int, payload: bytes) -> str:
    if len(payload) not in CODE_BY_SIZE:
        raise InvalidAddress("Unsupported hash size.")
    version = (addr_type << 3) | CODE_BY_SIZE[len(payload)]
    data5 = _convertbits(bytes([version]) + payload, 8, 5, True)
    checksum = _polymod(_prefix_expand(prefix) + data5 + [0] * 8)
    check5 = [(checksum >> 5 * (7 - i)) & 0x1F for i in range(8)]
    return prefix + ":" + "".join(CHARSET[d] for d in data5 + check5)


def decode(address: str, default_prefix: str):
    """Return (prefix, addr_type, payload). Prefix may be omitted by the caller's input."""
    if not isinstance(address, str):
        raise InvalidAddress("Address must be a string.")
    address = address.strip()
    if not address:
        raise InvalidAddress("Address is empty.")
    if address != address.lower() and address != address.upper():
        raise InvalidAddress("Address must not use mixed case.")
    address = address.lower()
    if ":" in address:
        prefix, body = address.split(":", 1)
    else:
        prefix, body = default_prefix, address
    if prefix not in KNOWN_PREFIXES:
        raise InvalidAddress("Unknown address prefix.")
    if any(ch not in CHARSET for ch in body):
        raise InvalidAddress("Address contains invalid characters.")
    data5 = [CHARSET.index(ch) for ch in body]
    if len(data5) < 9 or _polymod(_prefix_expand(prefix) + data5) != 0:
        raise InvalidAddress("Address checksum is invalid.")
    try:
        raw = bytes(_convertbits(data5[:-8], 5, 8, False))
    except ValueError:
        raise InvalidAddress("Address payload is malformed.")
    version = raw[0]
    if version & 0x80:
        raise InvalidAddress("Reserved address version bit is set.")
    addr_type, size_code = version >> 3, version & 0x07
    payload = raw[1:]
    if len(payload) != SIZE_BY_CODE[size_code]:
        raise InvalidAddress("Address payload length does not match version byte.")
    return prefix, addr_type, payload
