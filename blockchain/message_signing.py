"""Bitcoin-style signed-message verification, used for the optional beneficiary claim challenge.

Format: 65-byte compact signature (header 27..34, r, s), base64. Hash = double-SHA256 of
"\\x18Bitcoin Signed Message:\\n" + varint(len) + message. This is the format of the `signmessage`
convention shared by BCH wallets such as Electron Cash; compatibility with a specific wallet
(e.g. Paytaca) has NOT been verified.
"""
import base64
import binascii
import hmac

from . import secp256k1
from .script import hash160, hash256, varint

MAGIC = b"\x18Bitcoin Signed Message:\n"


def message_hash(message: str) -> bytes:
    raw = message.encode("utf-8")
    return hash256(MAGIC + varint(len(raw)) + raw)


def verify_message(pkh: bytes, message: str, signature_b64: str) -> bool:
    """True iff the signature was made by the key whose HASH160 is `pkh`."""
    try:
        sig = base64.b64decode(signature_b64, validate=True)
    except (binascii.Error, ValueError, TypeError):
        return False
    if len(sig) != 65 or not 27 <= sig[0] <= 34:
        return False
    recid, compressed = (sig[0] - 27) & 3, sig[0] >= 31
    r, s = int.from_bytes(sig[1:33], "big"), int.from_bytes(sig[33:], "big")
    point = secp256k1.recover(int.from_bytes(message_hash(message), "big"), r, s, recid)
    if point is None:
        return False
    return hmac.compare_digest(hash160(secp256k1.serialize_pubkey(point, compressed)), pkh)


def sign_message_for_tests(priv: int, message: str, compressed: bool = True) -> str:
    """TEST/TOOLING ONLY."""
    r, s, recid = secp256k1.sign(int.from_bytes(message_hash(message), "big"), priv)
    header = 27 + recid + (4 if compressed else 0)
    return base64.b64encode(bytes([header]) + r.to_bytes(32, "big") + s.to_bytes(32, "big")).decode()
