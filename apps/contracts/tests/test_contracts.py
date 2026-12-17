from datetime import timedelta

from django.utils import timezone

from apps.common.testing import ChainAPITestCase, PUBKEY
from apps.contracts.models import ContractInstance
from blockchain.errors import ArtifactError
from blockchain.testing import FakeChain


class DeployTests(ChainAPITestCase):
    def test_deploy_derives_deterministic_address_and_locks_parameters(self):
        sw = self.make_switch()
        c = self.deploy(sw["id"])
        self.assertTrue(c["contract_address"].startswith("bchtest:p"))
        self.assertEqual(c["status"], "instantiated")
        self.assertEqual(c["effective_period_seconds"], 8 * 512)
        self.assertEqual(self.client.get(f"/api/switches/{sw['id']}/").json()["status"], "awaiting_funding")

    def test_deploy_twice_conflicts(self):
        sw = self.make_switch()
        self.deploy(sw["id"])
        r = self.client.post("/api/contracts/deploy/", {"switch_id": sw["id"]}, format="json")
        self.assertEqual(r.status_code, 409)

    def test_identical_parameters_do_not_create_duplicate_address(self):
        self.deploy(self.make_switch()["id"])
        r = self.client.post("/api/contracts/deploy/", {"switch_id": self.make_switch()["id"]}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "duplicate_contract")

    def test_deploy_requires_owner_pubkey(self):
        self.user.owner_pubkey = ""
        self.user.save()
        sw = self.make_switch()
        r = self.client.post("/api/contracts/deploy/", {"switch_id": sw["id"]}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "owner_pubkey_required")

    def test_owner_key_cannot_change_after_contracts_exist(self):
        self.deploy(self.make_switch()["id"])
        r = self.client.patch("/api/auth/profile/", {"owner_pubkey": "02" + "22" * 32}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_missing_artifact_is_reported_without_leaking_paths(self):
        from django.test import override_settings
        sw = self.make_switch()
        with override_settings(CASHSCRIPT_ARTIFACT_PATH="/nonexistent/x.json"):
            r = self.client.post("/api/contracts/deploy/", {"switch_id": sw["id"]}, format="json")
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("nonexistent", r.content.decode())

    def test_tampered_artifact_detected(self):
        from apps.contracts.services import get_spec
        sw = self.make_switch()
        c = ContractInstance.objects.get(pk=self.deploy(sw["id"])["id"])
        c.artifact_hash = "0" * 64
        with self.assertRaises(ArtifactError):
            get_spec(c)


class FundingAndBalanceTests(ChainAPITestCase):
    def test_not_marked_funded_until_chain_verifies(self):
        sw = self.make_switch()
        c = ContractInstance.objects.get(pk=self.deploy(sw["id"])["id"])
        txid = FakeChain.fund(bytes.fromhex(c.locking_bytecode_hex), 300_000, confirmed=False)
        r = self.client.post(f"/api/contracts/{c.id}/funding/", {"txid": txid}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["status"], "pending")
        c.refresh_from_db()
        self.assertEqual(c.status, "instantiated")
        FakeChain.confirm_all()
        status = self.client.get(f"/api/contracts/{c.id}/status/").json()
        self.assertEqual(status["status"], "funded")
        self.assertEqual(status["balance_sats"], 300_000)
        self.assertEqual(self.client.get(f"/api/switches/{sw['id']}/").json()["status"], "active")
        events = self.client.get(f"/api/contracts/{c.id}/events/").json()["results"]
        self.assertIn("funding_confirmed", [e["event_type"] for e in events])

    def test_invalid_and_unknown_and_unrelated_transaction_references(self):
        sw = self.make_switch()
        c = self.deploy(sw["id"])
        url = f"/api/contracts/{c['id']}/funding/"
        self.assertEqual(self.client.post(url, {"txid": "zzz"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"txid": "ab" * 32}, format="json").status_code, 404)
        unrelated = FakeChain.fund(b"\x76\xa9\x14" + b"\x09" * 20 + b"\x88\xac", 1000)
        r = self.client.post(url, {"txid": unrelated}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "invalid_transaction")

    def test_funding_txid_cannot_be_attached_to_second_contract(self):
        _, c1 = self.make_funded_contract()
        sw2 = self.make_switch(release_amount_sats=200_000)
        c2 = self.deploy(sw2["id"])
        r = self.client.post(f"/api/contracts/{c2['id']}/funding/",
                             {"txid": c1.transactions.first().txid}, format="json")
        self.assertIn(r.status_code, (400, 409))

    def test_balance_and_transactions_endpoints(self):
        _, c = self.make_funded_contract(value=400_000)
        bal = self.client.get(f"/api/contracts/{c.id}/balance/").json()
        self.assertEqual((bal["confirmed_sats"], bal["unconfirmed_sats"]), (400_000, 0))
        txs = self.client.get(f"/api/contracts/{c.id}/transactions/").json()["results"]
        self.assertEqual(txs[0]["tx_type"], "funding")
        self.assertEqual(self.client.get(f"/api/transactions/{txs[0]['txid']}/").json()["status"], "confirmed")

    def test_network_outage_serves_cached_state_flagged_stale(self):
        _, c = self.make_funded_contract()
        FakeChain.network_down = True
        r = self.client.get(f"/api/contracts/{c.id}/status/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["stale"])
        self.assertEqual(self.client.get(f"/api/contracts/{c.id}/balance/").status_code, 503)


class ActivityStateTests(ChainAPITestCase):
    """Advisory state calculation (database side). On-chain enforcement is NOT tested here."""

    def test_states(self):
        _, c = self.make_funded_contract()
        c.refresh_from_db()
        now = timezone.now()
        period = c.effective_period_seconds
        cases = [(0, "active"), (period * 0.85, "approaching_expiration"), (period + 1, "inactive")]
        for elapsed, expected in cases:
            c.utxo_confirmed_at = now - timedelta(seconds=elapsed)
            self.assertEqual(c.activity_state(now), expected, elapsed)

    def test_unfunded_state(self):
        c = ContractInstance.objects.get(pk=self.deploy(self.make_switch()["id"])["id"])
        self.assertEqual(c.activity_state(), "unfunded")
