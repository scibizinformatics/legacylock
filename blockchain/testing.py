"""In-memory chain used by automated tests.

IMPORTANT: this is a SIMULATION. It emulates UTXO bookkeeping and a simplified BIP68
time-lock check against a controllable clock. It does NOT execute contract bytecode, so it
cannot prove the on-chain script is correct; only Chipnet tests can.
"""
from datetime import datetime, timedelta, timezone

from .bch_service import ChainTx, ChainUtxo
from .errors import BroadcastRejected, NotYetEligible, TxNotFound, UtxoAlreadySpent
from .tx_builder import Tx, TxInput, TxOutput, parse_tx_hex



class FakeChain:
    utxos = {}      # (txid, vout) -> dict(value, locking, height, spent)
    txs = {}        # txid -> dict(raw_hex, height)
    tip = 1000
    now = None
    start = None
    block_times = {}
    broadcast_error = None
    broadcasts = []
    network_down = False

    @classmethod
    def reset(cls):
        cls.utxos, cls.txs, cls.block_times, cls.broadcasts = {}, {}, {}, []
        cls.start = datetime.now(timezone.utc)
        cls.tip, cls.now, cls.broadcast_error, cls.network_down = 1000, cls.start, None, False

    # -- test controls
    @classmethod
    def advance(cls, seconds):
        cls.now += timedelta(seconds=seconds)

    @classmethod
    def _register(cls, raw_hex, height):
        tx = parse_tx_hex(raw_hex)
        txid = tx.txid()
        cls.txs[txid] = {"raw_hex": raw_hex, "height": height}
        for i, o in enumerate(tx.outputs):
            cls.utxos[(txid, i)] = {"value": o.value, "locking": o.locking_bytecode, "height": height, "spent": False}
        cls.block_times.setdefault(height, cls.now) if height else None
        return txid

    @classmethod
    def fund(cls, locking: bytes, value: int, confirmed=True):
        """Create a funding transaction paying `locking`; returns txid."""
        seed = (len(cls.txs) + 1).to_bytes(32, "big").hex()
        tx = Tx([TxInput(seed, 0)], [TxOutput(value, locking)])
        height = cls.tip + 1 if confirmed else 0
        if confirmed:
            cls.tip = height
        return cls._register(tx.serialize().hex(), height)

    @classmethod
    def confirm_all(cls):
        cls.tip += 1
        for txid, t in cls.txs.items():
            if t["height"] == 0:
                t["height"] = cls.tip
                cls.block_times[cls.tip] = cls.now
                for (tid, _), u in cls.utxos.items():
                    if tid == txid:
                        u["height"] = cls.tip

    # -- provider interface
    def _check(self):
        if self.network_down:
            from .errors import NetworkUnavailable
            raise NetworkUnavailable("simulated outage")

    def current_time(self):
        return self.now

    def get_tip_height(self):
        self._check()
        return self.tip

    def get_utxos(self, locking_bytecode):
        self._check()
        return [ChainUtxo(t, v, u["value"], u["height"]) for (t, v), u in self.utxos.items()
                if u["locking"] == locking_bytecode and not u["spent"]]

    def get_block_time(self, height):
        self._check()
        return self.block_times.get(height, self.start)

    def get_transaction(self, txid):
        self._check()
        if txid not in self.txs:
            raise TxNotFound("Transaction not found.")
        t = self.txs[txid]
        conf = (self.tip - t["height"] + 1) if t["height"] else 0
        bt = self.block_times.get(t["height"]) if t["height"] else None
        return ChainTx(txid, parse_tx_hex(t["raw_hex"]), t["raw_hex"], conf, bt)

    def broadcast(self, raw_hex):
        self._check()
        if self.broadcast_error:
            raise BroadcastRejected(self.broadcast_error)
        tx = parse_tx_hex(raw_hex)
        for inp in tx.inputs:
            u = self.utxos.get((inp.txid, inp.vout))
            if u is None or u["spent"]:
                raise UtxoAlreadySpent("input missing or spent")
            if tx.version >= 2 and not (inp.sequence & 0x80000000) and u["height"] >= 0:
                if u["height"] == 0:
                    raise NotYetEligible("input unconfirmed")
                units = inp.sequence & 0xFFFF
                if inp.sequence & (1 << 22):
                    matured = self.now - self.block_times.get(u["height"], self.start) >= timedelta(seconds=units * 512)
                else:
                    matured = self.tip - u["height"] + 1 >= units
                if not matured:
                    raise NotYetEligible("non-BIP68-final")
        for inp in tx.inputs:
            self.utxos[(inp.txid, inp.vout)]["spent"] = True
        self.broadcasts.append(raw_hex)
        return self._register(raw_hex, 0)
