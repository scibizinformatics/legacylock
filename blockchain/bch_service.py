"""Chain data provider: Electrum/Fulcrum JSON-RPC client plus provider loading."""
import importlib
import json
import socket
import ssl
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List

from .errors import (BroadcastRejected, ChainRpcError, NetworkUnavailable, NotYetEligible,
                     TxNotFound, UtxoAlreadySpent)
from .script import scripthash
from .tx_builder import Tx, parse_tx_hex


@dataclass(frozen=True)
class ChainUtxo:
    txid: str
    vout: int
    value: int
    height: int  # 0 = unconfirmed


@dataclass
class ChainTx:
    txid: str
    tx: Tx
    raw_hex: str
    confirmations: int
    block_time: datetime = None


def classify_broadcast_error(message: str) -> Exception:
    low = message.lower()
    if "non-bip68-final" in low or "non-final" in low:
        return NotYetEligible("The inactivity period has not matured on-chain yet.")
    if "missingorspent" in low or "txn-mempool-conflict" in low or "already spent" in low:
        return UtxoAlreadySpent("The contract output has already been spent or is being spent.")
    return BroadcastRejected(f"Node rejected the transaction: {message.strip()[:300]}")


class ElectrumProvider:
    """Short-lived connection per call: simple and robust, fine for this request volume."""

    def __init__(self, host, port, use_ssl=True, verify_tls=True, timeout=15):
        self.host, self.port, self.use_ssl, self.verify_tls, self.timeout = host, port, use_ssl, verify_tls, timeout

    def _call(self, method, params):
        lines = [{"jsonrpc": "2.0", "id": 1, "method": "server.version", "params": ["dms-backend", "1.4"]},
                 {"jsonrpc": "2.0", "id": 2, "method": method, "params": params}]
        sock = None
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
            if self.use_ssl:
                ctx = ssl.create_default_context()
                if not self.verify_tls:
                    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
                sock = ctx.wrap_socket(sock, server_hostname=self.host)
            sock.sendall("".join(json.dumps(m) + "\n" for m in lines).encode())
            buf, responses = b"", {}
            while 2 not in responses:
                chunk = sock.recv(1 << 16)
                if not chunk:
                    raise NetworkUnavailable("Connection closed by chain server.")
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        msg = json.loads(line)
                        if isinstance(msg, dict) and "id" in msg:
                            responses[msg["id"]] = msg
        except (OSError, ssl.SSLError, ValueError) as exc:
            raise NetworkUnavailable(f"Cannot reach chain server: {exc.__class__.__name__}")
        finally:
            if sock:
                sock.close()
        err = responses[2].get("error")
        if err:
            raise ChainRpcError(err.get("message", str(err)) if isinstance(err, dict) else str(err))
        return responses[2]["result"]

    # -- provider interface
    def current_time(self) -> datetime:
        return datetime.now(tz=timezone.utc)

    def get_tip_height(self) -> int:
        return self._call("blockchain.headers.subscribe", [])["height"]

    def get_utxos(self, locking_bytecode: bytes) -> List[ChainUtxo]:
        res = self._call("blockchain.scripthash.listunspent", [scripthash(locking_bytecode)])
        return [ChainUtxo(u["tx_hash"], u["tx_pos"], u["value"], max(u["height"], 0)) for u in res]

    def get_block_time(self, height: int) -> datetime:
        header = bytes.fromhex(self._call("blockchain.block.header", [height]))
        return datetime.fromtimestamp(int.from_bytes(header[68:72], "little"), tz=timezone.utc)

    def get_transaction(self, txid: str) -> ChainTx:
        try:
            res = self._call("blockchain.transaction.get", [txid, True])
        except ChainRpcError as exc:
            if "no such" in str(exc).lower() or "not found" in str(exc).lower() or "unknown" in str(exc).lower():
                raise TxNotFound("Transaction not found.")
            raise
        bt = res.get("blocktime")
        return ChainTx(txid, parse_tx_hex(res["hex"]), res["hex"], int(res.get("confirmations") or 0),
                       datetime.fromtimestamp(bt, tz=timezone.utc) if bt else None)

    def broadcast(self, raw_hex: str) -> str:
        try:
            return self._call("blockchain.transaction.broadcast", [raw_hex])
        except ChainRpcError as exc:
            raise classify_broadcast_error(str(exc))


def get_chain_provider():
    from django.conf import settings
    path = getattr(settings, "BCH_PROVIDER_CLASS", "blockchain.bch_service.ElectrumProvider")
    module, _, name = path.rpartition(".")
    cls = getattr(importlib.import_module(module), name)
    if cls is ElectrumProvider:
        return ElectrumProvider(settings.ELECTRUM_HOST, settings.ELECTRUM_PORT, settings.ELECTRUM_USE_SSL,
                                settings.ELECTRUM_VERIFY_TLS, settings.ELECTRUM_TIMEOUT)
    return cls()
