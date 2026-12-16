"""BCH address validation for the supported networks."""
from dataclasses import dataclass

from . import cashaddr
from .errors import InvalidAddress

NETWORK_PREFIX = {
    "mainnet": "bitcoincash",
    "chipnet": "bchtest",
    "testnet": "bchtest",
    "regtest": "bchreg",
}


@dataclass(frozen=True)
class ParsedAddress:
    prefix: str
    addr_type: int
    payload: bytes

    @property
    def is_p2pkh(self):
        return self.addr_type in (cashaddr.TYPE_P2PKH, cashaddr.TYPE_TOKEN_P2PKH) and len(self.payload) == 20


def prefix_for(network: str) -> str:
    try:
        return NETWORK_PREFIX[network]
    except KeyError:
        raise InvalidAddress(f"Unsupported network '{network}'.")


def parse_address(address: str, network: str) -> ParsedAddress:
    expected = prefix_for(network)
    prefix, addr_type, payload = cashaddr.decode(address, expected)
    if prefix != expected:
        raise InvalidAddress(f"Address belongs to a different network (expected prefix '{expected}').")
    return ParsedAddress(prefix, addr_type, payload)


def validate_p2pkh_address(address: str, network: str) -> ParsedAddress:
    """Beneficiary / recovery addresses must be P2PKH (plain or token-aware) for this contract."""
    parsed = parse_address(address, network)
    if not parsed.is_p2pkh:
        raise InvalidAddress("Only P2PKH addresses are supported.")
    return parsed


def normalize_p2pkh(address: str, network: str) -> str:
    """Return the canonical non-token-aware, prefixed form."""
    parsed = validate_p2pkh_address(address, network)
    return cashaddr.encode(parsed.prefix, cashaddr.TYPE_P2PKH, parsed.payload)


def pkh_to_address(pkh: bytes, network: str) -> str:
    return cashaddr.encode(prefix_for(network), cashaddr.TYPE_P2PKH, pkh)
