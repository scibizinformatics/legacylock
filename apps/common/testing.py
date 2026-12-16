"""Shared helpers for API tests. Uses the in-memory FakeChain: time-lock behaviour here is SIMULATED."""
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from blockchain import secp256k1
from blockchain.address_validator import pkh_to_address
from blockchain.script import hash160
from blockchain.testing import FakeChain

FIXTURE_ARTIFACT = str(Path(__file__).resolve().parents[2] / "blockchain" / "fixtures" / "test_artifact.json")
PUBKEY = "0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"
BENEFICIARY = pkh_to_address(b"\x02" * 20, "chipnet")
RECOVERY = pkh_to_address(b"\x03" * 20, "chipnet")
# a beneficiary whose private key the tests hold, so signed challenges can be produced
KEYED_BENEFICIARY_PRIV = 0x5A17C0FFEE5A17C0FFEE5A17C0FFEE5A17C0FFEE5A17C0FFEE5A17C0FFEE1234
KEYED_BENEFICIARY = pkh_to_address(
    hash160(secp256k1.serialize_pubkey(secp256k1.point_mul(KEYED_BENEFICIARY_PRIV, secp256k1.G))), "chipnet")
FAKE_SIG = "11" * 64 + "41"
PERIOD = 3600  # rounds up to 8 * 512 = 4096 s

User = get_user_model()


@override_settings(CASHSCRIPT_ARTIFACT_PATH=FIXTURE_ARTIFACT, BCH_PROVIDER_CLASS="blockchain.testing.FakeChain",
                   BCH_NETWORK="chipnet", MIN_INACTIVITY_SECONDS=512, MIN_CONFIRMATIONS=1)
class ChainAPITestCase(APITestCase):
    def setUp(self):
        FakeChain.reset()
        self.user = User.objects.create_user("owner", "owner@example.com", "S3cure-pass-word!", owner_pubkey=PUBKEY)
        self.client.force_authenticate(self.user)

    def switch_payload(self, **kw):
        base = {"label": "Savings", "inactivity_period_seconds": PERIOD, "release_amount_sats": 100_000,
                "beneficiary_address": BENEFICIARY, "recovery_address": RECOVERY}
        base.update(kw)
        return base

    def make_switch(self, **kw):
        r = self.client.post("/api/switches/", self.switch_payload(**kw), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def deploy(self, switch_id):
        r = self.client.post("/api/contracts/deploy/", {"switch_id": switch_id}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def make_funded_contract(self, value=500_000, **kw):
        from apps.contracts.models import ContractInstance
        sw = self.make_switch(**kw)
        c = self.deploy(sw["id"])
        contract = ContractInstance.objects.get(pk=c["id"])
        txid = FakeChain.fund(bytes.fromhex(contract.locking_bytecode_hex), value)
        r = self.client.post(f"/api/contracts/{c['id']}/funding/", {"txid": txid}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        contract.refresh_from_db()
        return sw, contract
