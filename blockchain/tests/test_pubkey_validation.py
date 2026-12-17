import unittest

from blockchain import secp256k1 as k

OFF_CURVE = "02" + format(5, "064x")  # x = 5 has no matching y on secp256k1, yet looks like a valid key
GENERATOR = "0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"


class PubkeyValidationTests(unittest.TestCase):
    def test_real_keys_are_valid(self):
        self.assertTrue(k.is_valid_pubkey(GENERATOR))
        for d in (2, 3, 12345, k.N - 1):
            self.assertTrue(k.is_valid_pubkey(k.serialize_pubkey(k.point_mul(d, k.G)).hex()), d)

    def test_well_formed_but_off_curve_key_is_rejected(self):
        self.assertFalse(k.is_valid_pubkey(OFF_CURVE))
        self.assertFalse(k.is_valid_pubkey("03" + format(5, "064x")))

    def test_malformed_input_is_rejected(self):
        for bad in ("", "zz", None, "04" + "11" * 32, "02" + "11" * 31, "02" + "ff" * 32, GENERATOR + "00"):
            self.assertFalse(k.is_valid_pubkey(bad), bad)


if __name__ == "__main__":
    unittest.main()
