"""Pure-Python tests: python -I -m unittest discover -s blockchain/tests -t ."""
import base64
import unittest

from blockchain import secp256k1
from blockchain.cashscript_service import encode_time_period
from blockchain.errors import ContractRuleViolation
from blockchain.message_signing import message_hash, sign_message_for_tests, verify_message
from blockchain.periods import UNIT_SECONDS, to_seconds
from blockchain.script import hash160

PRIV = 0x1A2B3C4D5E6F708192A3B4C5D6E7F8091A2B3C4D5E6F708192A3B4C5D6E7F809 % secp256k1.N
MAX_SECONDS = 65535 * 512


def pkh_of(priv, compressed=True):
    return hash160(secp256k1.serialize_pubkey(secp256k1.point_mul(priv, secp256k1.G), compressed))


class TestSecp256k1(unittest.TestCase):
    def test_generator_on_curve_and_known_vectors(self):
        gx, gy = secp256k1.G
        self.assertEqual(gy * gy % secp256k1.P, (pow(gx, 3, secp256k1.P) + 7) % secp256k1.P)
        two_g = secp256k1.point_mul(2, secp256k1.G)
        self.assertEqual(hex(two_g[0]), "0xc6047f9441ed7d6d3045406e95c07cd85c778e4b8cef3ca7abac09b95c709ee5")
        self.assertIsNone(secp256k1.point_mul(secp256k1.N, secp256k1.G))
        self.assertEqual(pkh_of(1).hex(), "751e76e8199196d454941c45d1b3a323f1433bd6")  # well-known hash160(G)


class TestMessageSigning(unittest.TestCase):
    MSG = "Dead Man's Switch claim\ncontract: bchtest:xyz\nnonce: abc"

    def test_roundtrip_compressed_and_uncompressed(self):
        for compressed in (True, False):
            sig = sign_message_for_tests(PRIV, self.MSG, compressed)
            self.assertTrue(verify_message(pkh_of(PRIV, compressed), self.MSG, sig))

    def test_rejections(self):
        sig = sign_message_for_tests(PRIV, self.MSG)
        pkh = pkh_of(PRIV)
        self.assertFalse(verify_message(pkh, self.MSG + "x", sig))          # altered message
        self.assertFalse(verify_message(pkh_of(PRIV + 1), self.MSG, sig))   # wrong key
        self.assertFalse(verify_message(pkh_of(PRIV, False), self.MSG, sig))  # wrong key encoding
        raw = bytearray(base64.b64decode(sig))
        raw[40] ^= 0x01
        self.assertFalse(verify_message(pkh, self.MSG, base64.b64encode(bytes(raw)).decode()))
        for junk in ("", "not base64!!", base64.b64encode(b"x" * 64).decode(), base64.b64encode(b"\x00" * 65).decode()):
            self.assertFalse(verify_message(pkh, self.MSG, junk), junk)

    def test_message_hash_depends_on_magic_and_length(self):
        self.assertNotEqual(message_hash("a"), message_hash("b"))
        self.assertEqual(len(message_hash("a")), 32)


class TestPeriodUnits(unittest.TestCase):
    def test_units(self):
        self.assertEqual(to_seconds(10, "minutes"), 600)
        self.assertEqual(to_seconds(2, "hours"), 7200)
        self.assertEqual(to_seconds(3, "days"), 259200)
        self.assertEqual(to_seconds(6, "months"), 6 * 30 * 86400)
        self.assertEqual(to_seconds(1, "years"), 365 * 86400)

    def test_invalid(self):
        for args in ((0, "days"), (-1, "days"), (1, "decades"), (True, "days"), (1.5, "days")):
            with self.assertRaises(ValueError):
                to_seconds(*args)

    def test_contract_limit_boundaries_per_unit(self):
        """Documents what the ~388-day BIP68 cap allows."""
        for value, unit in ((9, "minutes"), (1, "hours"), (365, "days"), (12, "months"), (1, "years")):
            encode_time_period(to_seconds(value, unit))  # fits
        for value, unit in ((389, "days"), (13, "months"), (2, "years")):
            with self.assertRaises(ContractRuleViolation):
                encode_time_period(to_seconds(value, unit))

    def test_short_periods_round_up_to_512_second_units(self):
        self.assertEqual(encode_time_period(to_seconds(1, "minutes"))[1], 512)
        self.assertEqual(encode_time_period(to_seconds(10, "minutes"))[1], 1024)
        self.assertEqual(encode_time_period(to_seconds(1, "years"))[1], 61594 * 512)
        self.assertEqual(len(UNIT_SECONDS), 6)


if __name__ == "__main__":
    unittest.main()
