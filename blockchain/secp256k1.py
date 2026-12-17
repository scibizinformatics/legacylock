"""Minimal pure-Python secp256k1 (public-key recovery for message-signature checks).

Variable-time arithmetic: acceptable for verifying PUBLIC signatures. `sign` exists for tests
and tooling only and must never be used with real keys.
"""
import hashlib
import hmac

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def point_add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    x1, y1 = a
    x2, y2 = b
    if x1 == x2:
        if (y1 + y2) % P == 0:
            return None
        lam = 3 * x1 * x1 * pow(2 * y1, -1, P) % P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (lam * lam - x1 - x2) % P
    return x3, (lam * (x1 - x3) - y1) % P


def point_mul(k, pt):
    k %= N
    result = None
    while k:
        if k & 1:
            result = point_add(result, pt)
        pt = point_add(pt, pt)
        k >>= 1
    return result


def is_valid_pubkey(pubkey_hex: str) -> bool:
    """True only for a 33-byte compressed key whose x-coordinate lies on secp256k1.

    A key that merely *looks* right (02/03 + 64 hex) but is not a curve point has no private key,
    so a contract built from it could never be checked in to or recovered by its owner.
    """
    try:
        raw = bytes.fromhex(pubkey_hex)
    except (ValueError, TypeError):
        return False
    if len(raw) != 33 or raw[0] not in (2, 3):
        return False
    x = int.from_bytes(raw[1:], "big")
    if x >= P:
        return False
    rhs = (pow(x, 3, P) + 7) % P
    y = pow(rhs, (P + 1) // 4, P)  # P % 4 == 3, so this is a square root when one exists
    return (y * y) % P == rhs


def serialize_pubkey(pt, compressed=True) -> bytes:
    x, y = pt
    if compressed:
        return bytes([2 + (y & 1)]) + x.to_bytes(32, "big")
    return b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")


def recover(z: int, r: int, s: int, recid: int):
    """Recover the public key point from an ECDSA signature over hash z, or None."""
    if not (1 <= r < N and 1 <= s < N) or recid not in (0, 1, 2, 3):
        return None
    x = r + (recid >> 1) * N
    if x >= P:
        return None
    y2 = (pow(x, 3, P) + 7) % P
    y = pow(y2, (P + 1) // 4, P)
    if y * y % P != y2:
        return None
    if (y & 1) != (recid & 1):
        y = P - y
    r_inv = pow(r, -1, N)
    q = point_add(point_mul(-z * r_inv % N, G), point_mul(s * r_inv % N, (x, y)))
    return q


def sign(z: int, priv: int):
    """TEST/TOOLING ONLY. Deterministic-ish nonce; returns (r, s, recid) with low-S."""
    counter = 0
    while True:
        k_bytes = hmac.new(priv.to_bytes(32, "big"), z.to_bytes(32, "big") + bytes([counter]),
                           hashlib.sha256).digest()
        k = int.from_bytes(k_bytes, "big") % (N - 1) + 1
        r_pt = point_mul(k, G)
        r = r_pt[0] % N
        s = pow(k, -1, N) * (z + r * priv) % N
        if r and s:
            recid = (r_pt[1] & 1) | (2 if r_pt[0] >= N else 0)
            if s > N // 2:
                s, recid = N - s, recid ^ 1
            return r, s, recid
        counter += 1
