from django.contrib.auth import get_user_model

from apps.checkins.models import CheckInRecord
from apps.common.testing import FAKE_SIG, ChainAPITestCase
from blockchain.testing import FakeChain

User = get_user_model()


class CheckInTests(ChainAPITestCase):
    def build_and_submit(self, sw, sig=FAKE_SIG):
        b = self.client.post(f"/api/switches/{sw['id']}/check-in/build/")
        self.assertEqual(b.status_code, 200, b.content)
        u = b.json()["spent_utxo"]
        return b.json(), self.client.post(f"/api/switches/{sw['id']}/check-in/", {
            "utxo_txid": u["txid"], "utxo_vout": u["vout"], "signature_hex": sig}, format="json")

    def test_successful_check_in_resets_age_only_after_confirmation(self):
        sw, c = self.make_funded_contract()
        first_activity = c.utxo_confirmed_at
        FakeChain.advance(3000)
        req, r = self.build_and_submit(sw)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["status"], "pending")
        self.assertEqual(len(req["sighash_hex"]), 64)
        # not yet activity: the chain only restarts the age once the new output confirms
        self.client.get(f"/api/contracts/{c.id}/status/")
        c.refresh_from_db()
        self.assertEqual(c.utxo_confirmed_at, first_activity)
        FakeChain.confirm_all()
        self.client.get(f"/api/contracts/{c.id}/status/")
        c.refresh_from_db()
        self.assertGreater(c.utxo_confirmed_at, first_activity)
        self.assertEqual(c.utxo_value_sats, 500_000 - c.miner_fee_sats)
        record = CheckInRecord.objects.get(contract=c)
        self.assertIsNotNone(record.confirmed_at)
        activity = self.client.get(f"/api/switches/{sw['id']}/activity/").json()
        self.assertEqual(activity["state"], "active")
        self.assertEqual(activity["latest_confirmed_check_in_id"], str(record.id))
        events = [e["event_type"] for e in self.client.get(f"/api/contracts/{c.id}/events/").json()["results"]]
        self.assertIn("check_in_confirmed", events)

    def test_multiple_check_ins_are_recorded_in_history(self):
        sw, c = self.make_funded_contract()
        for _ in range(3):
            _, r = self.build_and_submit(sw)
            self.assertEqual(r.status_code, 201, r.content)
            FakeChain.confirm_all()
            self.client.get(f"/api/contracts/{c.id}/status/")
        history = self.client.get(f"/api/switches/{sw['id']}/check-ins/").json()
        self.assertEqual(history["count"], 3)
        self.assertTrue(all(h["status"] == "confirmed" for h in history["results"]))

    def test_unauthorized_check_in(self):
        sw, c = self.make_funded_contract()
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(f"/api/switches/{sw['id']}/check-in/build/").status_code, 401)
        other = User.objects.create_user("eve", "eve@example.com", "S3cure-pass-word!",
                                         owner_pubkey="02" + "22" * 32)
        self.client.force_authenticate(other)
        self.assertEqual(self.client.post(f"/api/switches/{sw['id']}/check-in/build/").status_code, 404)

    def test_wrong_owner_key_is_rejected(self):
        sw, c = self.make_funded_contract()
        self.user.owner_pubkey = "02" + "33" * 32  # key no longer matches the contract's ownerPkh
        self.user.save()
        _, r = self.build_and_submit(sw)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "invalid_transaction")
        self.assertEqual(CheckInRecord.objects.count(), 0)

    def test_malformed_signatures_rejected(self):
        sw, c = self.make_funded_contract()
        for bad in ("11" * 64 + "01", "11" * 10 + "41", "zz" * 65):
            _, r = self.build_and_submit(sw, sig=bad)
            self.assertEqual(r.status_code, 400, bad)
        self.assertEqual(CheckInRecord.objects.count(), 0)
        self.assertEqual(len(FakeChain.broadcasts), 0)

    def test_replay_of_old_signature_after_utxo_changed(self):
        sw, c = self.make_funded_contract()
        req, r = self.build_and_submit(sw)
        self.assertEqual(r.status_code, 201)
        FakeChain.confirm_all()
        u = req["spent_utxo"]
        replay = self.client.post(f"/api/switches/{sw['id']}/check-in/", {
            "utxo_txid": u["txid"], "utxo_vout": u["vout"], "signature_hex": FAKE_SIG}, format="json")
        self.assertEqual(replay.status_code, 409)
        self.assertEqual(replay.json()["error"]["code"], "stale_utxo")
        self.assertEqual(len(FakeChain.broadcasts), 1)

    def test_broadcast_failure_marks_rejected_and_notifies(self):
        sw, c = self.make_funded_contract()
        FakeChain.broadcast_error = "bad-txns-in-belowout"
        _, r = self.build_and_submit(sw)
        self.assertEqual(r.status_code, 422)
        tx = c.transactions.get(tx_type="check_in")
        self.assertEqual(tx.status, "rejected")
        events = [e["event_type"] for e in self.client.get(f"/api/contracts/{c.id}/events/").json()["results"]]
        self.assertIn("transaction_failed", events)
        FakeChain.broadcast_error = None  # retry of the identical transaction is possible
        _, retry = self.build_and_submit(sw)
        self.assertIn(retry.status_code, (200, 201))
        tx.refresh_from_db()
        self.assertEqual(tx.status, "pending")

    def test_check_in_before_funding_is_refused(self):
        sw = self.make_switch()
        self.deploy(sw["id"])
        r = self.client.post(f"/api/switches/{sw['id']}/check-in/build/")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "no_funds")

    def test_check_in_without_deployed_contract(self):
        sw = self.make_switch()
        self.assertEqual(self.client.post(f"/api/switches/{sw['id']}/check-in/build/").status_code, 409)
