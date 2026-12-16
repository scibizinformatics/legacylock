"""Pure-Python tests (no Django needed): python -m unittest discover -s blockchain/tests -t ."""
import json
import unittest
from pathlib import Path

from blockchain import cashaddr, script
from blockchain.address_validator import (normalize_p2pkh, pkh_to_address, validate_p2pkh_address)
from blockchain.cashscript_service import (ContractParams, ContractSpec, build_claim_tx, build_owner_spend_tx,
                                           encode_time_period, finalize_owner_spend, owner_sighash,
                                           validate_covenant)
from blockchain.errors import ContractRuleViolation, InvalidAddress, InvalidTransaction
from blockchain.transaction_service import validate_txid
from blockchain.tx_builder import TxOutput, parse_tx, signature_hash

ARTIFACT = json.loads((Path(__file__).parent.parent / "fixtures" / "test_artifact.json").read_text())
PUBKEY = bytes.fromhex("0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798")
KNOWN_ADDR = "bitcoincash:qpm2qsznhks23z7629mms6s4cwef74vcwvy22gdx6a"
KNOWN_HASH = bytes.fromhex("76a04053bda0a88bda5177b86a15c3b29f559873")


def make_spec(period_seconds=3600, amount=100_000, fee=1000, address_type="p2sh32"):
    enc, _ = encode_time_period(period_seconds)
    params = ContractParams(script.hash160(PUBKEY), b"\x02" * 20, b"\x03" * 20, enc, amount, fee)
    return ContractSpec(ARTIFACT, params, "chipnet", address_type)


class TestOpcodes(unittest.TestCase):
    def test_known_values(self):
        for name, val in {"OP_DUP": 0x76, "OP_HASH160": 0xA9, "OP_EQUALVERIFY": 0x88, "OP_CHECKSIG": 0xAC,
                          "OP_CHECKSEQUENCEVERIFY": 0xB2, "OP_CHECKDATASIG": 0xBA, "OP_REVERSEBYTES": 0xBC,
                          "OP_INPUTINDEX": 0xC0, "OP_UTXOVALUE": 0xC6, "OP_OUTPUTBYTECODE": 0xCD,
                          "OP_OUTPUTTOKENAMOUNT": 0xD3, "OP_1": 0x51, "OP_16": 0x60, "OP_HASH256": 0xAA,
                          "OP_EQUAL": 0x87, "OP_DROP": 0x75}.items():
            self.assertEqual(script.OPCODES[name], val, name)

    def test_script_numbers_and_pushes(self):
        self.assertEqual(script.encode_script_num(0), b"")
        self.assertEqual(script.encode_script_num(127), b"\x7f")
        self.assertEqual(script.encode_script_num(128), b"\x80\x00")
        self.assertEqual(script.encode_script_num(-1), b"\x81")
        self.assertEqual(script.encode_script_num(256), b"\x00\x01")
        self.assertEqual(script.push_int(0), b"\x00")
        self.assertEqual(script.push_int(5), b"\x55")
        self.assertEqual(script.push_int(-1), b"\x4f")
        self.assertEqual(script.push_int(1000), b"\x02\xe8\x03")
        self.assertEqual(script.push_data(b"a" * 80)[:2], b"\x4c\x50")


class TestCashAddr(unittest.TestCase):
    def test_known_vector(self):
        self.assertEqual(cashaddr.encode("bitcoincash", 0, KNOWN_HASH), KNOWN_ADDR)
        self.assertEqual(cashaddr.decode(KNOWN_ADDR, "bitcoincash"), ("bitcoincash", 0, KNOWN_HASH))
        self.assertEqual(cashaddr.decode(KNOWN_ADDR.split(":")[1], "bitcoincash")[2], KNOWN_HASH)

    def test_rejects_bad_checksum_and_mixed_case(self):
        with self.assertRaises(InvalidAddress):
            cashaddr.decode(KNOWN_ADDR[:-1] + "q", "bitcoincash")
        with self.assertRaises(InvalidAddress):
            cashaddr.decode("bitcoincash:Qpm2qsznhks23z7629mms6s4cwef74vcwvy22gdx6a", "bitcoincash")
        with self.assertRaises(InvalidAddress):
            cashaddr.decode("", "bitcoincash")

    def test_network_mismatch_and_roundtrip(self):
        with self.assertRaises(InvalidAddress):
            validate_p2pkh_address(KNOWN_ADDR, "chipnet")
        addr = pkh_to_address(KNOWN_HASH, "chipnet")
        self.assertTrue(addr.startswith("bchtest:"))
        self.assertEqual(normalize_p2pkh(addr, "chipnet"), addr)
        self.assertEqual(normalize_p2pkh(addr.split(":")[1], "chipnet"), addr)

    def test_rejects_p2sh_for_beneficiary(self):
        p2sh = cashaddr.encode("bchtest", 1, b"\x01" * 20)
        with self.assertRaises(InvalidAddress):
            validate_p2pkh_address(p2sh, "chipnet")

    def test_token_aware_is_normalised(self):
        token = cashaddr.encode("bchtest", 2, KNOWN_HASH)
        self.assertEqual(normalize_p2pkh(token, "chipnet"), cashaddr.encode("bchtest", 0, KNOWN_HASH))


class TestTimePeriod(unittest.TestCase):
    def test_encoding(self):
        enc, eff = encode_time_period(3600)
        self.assertEqual(enc, (1 << 22) | 8)
        self.assertEqual(eff, 8 * 512)
        self.assertEqual(encode_time_period(512)[1], 512)

    def test_bounds(self):
        with self.assertRaises(ContractRuleViolation):
            encode_time_period(0)
        with self.assertRaises(ContractRuleViolation):
            encode_time_period(65535 * 512 + 1)
        self.assertEqual(encode_time_period(65535 * 512)[1], 65535 * 512)


class TestSpec(unittest.TestCase):
    def test_deterministic_and_parameter_sensitive(self):
        a, b = make_spec(), make_spec()
        self.assertEqual(a.address, b.address)
        self.assertTrue(a.address.startswith("bchtest:p"))  # p2sh32 -> 'p' version char
        self.assertNotEqual(a.address, make_spec(amount=100_001).address)
        self.assertNotEqual(a.address, make_spec(period_seconds=7200).address)

    def test_p2sh20(self):
        s = make_spec(address_type="p2sh20")
        self.assertEqual(len(s.locking_bytecode), 23)
        self.assertTrue(s.address.startswith("bchtest:p"))
        self.assertEqual(cashaddr.decode(s.address, "bchtest")[1], 1)

    def test_constructor_args_are_prepended_in_reverse(self):
        s = make_spec()
        self.assertTrue(s.redeem_script.endswith(script.asm_to_bytecode(ARTIFACT["bytecode"])))
        self.assertTrue(s.redeem_script.startswith(script.push_int(1000)))  # minerFee is pushed first

    def test_selectors(self):
        s = make_spec()
        self.assertEqual([s.selector(n) for n in ("checkIn", "claim", "claimAll", "recover")], [0, 1, 2, 3])


class TestCovenantMirror(unittest.TestCase):
    TXID = "ab" * 32

    def setUp(self):
        self.spec = make_spec()
        self.value = 500_000

    def test_valid_claim_roundtrips_through_serialisation(self):
        tx, fn = build_claim_tx(self.spec, self.TXID, 0, self.value)
        self.assertEqual(fn, "claim")
        validate_covenant(self.spec, fn, tx, self.value)
        parsed = parse_tx(tx.serialize())
        self.assertEqual(parsed.txid(), tx.txid())
        self.assertEqual(parsed.outputs[0], TxOutput(100_000, self.spec.beneficiary_locking))
        self.assertEqual(parsed.outputs[1].value, self.value - 100_000 - 1000)
        self.assertEqual(parsed.inputs[0].sequence, self.spec.params.period)

    def test_claim_rejects_tampered_outputs(self):
        for mutate in (lambda t: setattr(t.outputs[0], "value", 100_001),
                       lambda t: setattr(t.outputs[0], "locking_bytecode", self.spec.recovery_locking),
                       lambda t: setattr(t.outputs[1], "locking_bytecode", self.spec.beneficiary_locking),
                       lambda t: setattr(t.outputs[1], "value", 1),
                       lambda t: t.outputs.pop(),
                       lambda t: setattr(t.inputs[0], "sequence", 0xFFFFFFFF),
                       lambda t: setattr(t.inputs[0], "sequence", self.spec.params.period - 1),
                       lambda t: setattr(t, "version", 1)):
            tx, fn = build_claim_tx(self.spec, self.TXID, 0, self.value)
            mutate(tx)
            with self.assertRaises(ContractRuleViolation):
                validate_covenant(self.spec, fn, tx, self.value)

    def test_final_sweep_when_balance_small(self):
        small = 100_000 + 1000 + 545
        tx, fn = build_claim_tx(self.spec, self.TXID, 0, small)
        self.assertEqual(fn, "claimAll")
        validate_covenant(self.spec, fn, tx, small)
        self.assertEqual(len(tx.outputs), 1)
        self.assertEqual(tx.outputs[0].value, small - 1000)
        with self.assertRaises(ContractRuleViolation):  # sweep not allowed on a large balance
            validate_covenant(self.spec, "claimAll", tx, self.value)

    def test_exact_threshold_is_normal_claim(self):
        v = 100_000 + 1000 + 546
        tx, fn = build_claim_tx(self.spec, self.TXID, 0, v)
        self.assertEqual(fn, "claim")
        self.assertEqual(tx.outputs[1].value, 546)

    def test_checkin_resets_via_self_output_and_recovery_goes_to_recovery(self):
        ci = build_owner_spend_tx(self.spec, "checkIn", self.TXID, 0, self.value)
        validate_covenant(self.spec, "checkIn", ci, self.value)
        self.assertEqual(ci.outputs[0].locking_bytecode, self.spec.locking_bytecode)
        rc = build_owner_spend_tx(self.spec, "recover", self.TXID, 0, self.value)
        validate_covenant(self.spec, "recover", rc, self.value)
        self.assertEqual(rc.outputs[0].locking_bytecode, self.spec.recovery_locking)
        rc.outputs[0].locking_bytecode = self.spec.beneficiary_locking
        with self.assertRaises(ContractRuleViolation):
            validate_covenant(self.spec, "recover", rc, self.value)

    def test_owner_signature_assembly_and_checks(self):
        tx = build_owner_spend_tx(self.spec, "checkIn", self.TXID, 0, self.value)
        digest = owner_sighash(self.spec, tx, self.value)
        self.assertEqual(digest, signature_hash(tx, 0, self.spec.redeem_script, self.value))
        self.assertEqual(len(digest), 32)
        sig = b"\x11" * 64 + b"\x41"
        finalize_owner_spend(self.spec, tx, "checkIn", PUBKEY, sig)
        us = tx.inputs[0].unlocking_script
        self.assertTrue(us.startswith(script.push_data(sig) + script.push_data(PUBKEY) + b"\x00"))
        for bad in (b"\x11" * 64, b"\x11" * 64 + b"\x01", b"\x11" * 10):
            with self.assertRaises(InvalidTransaction):
                finalize_owner_spend(self.spec, tx, "checkIn", PUBKEY, bad)
        with self.assertRaises(InvalidTransaction):  # wrong owner key
            other = bytes.fromhex("02" + "11" * 32)
            finalize_owner_spend(self.spec, tx, "checkIn", other, sig)

    def test_sighash_changes_with_outputs(self):
        tx = build_owner_spend_tx(self.spec, "checkIn", self.TXID, 0, self.value)
        d1 = owner_sighash(self.spec, tx, self.value)
        tx.outputs[0].value -= 1
        self.assertNotEqual(d1, owner_sighash(self.spec, tx, self.value))


class TestMisc(unittest.TestCase):
    def test_txid_validation(self):
        self.assertEqual(validate_txid("AB" * 32), "ab" * 32)
        for bad in ("", "xyz", "ab" * 31, None):
            with self.assertRaises(InvalidTransaction):
                validate_txid(bad)

    def test_parse_rejects_malformed(self):
        for raw in (b"", b"\x02\x00\x00\x00", b"\x02\x00\x00\x00\x00"):
            with self.assertRaises(InvalidTransaction):
                parse_tx(raw)


if __name__ == "__main__":
    unittest.main()
