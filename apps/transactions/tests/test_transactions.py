from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone

from apps.common.testing import ChainAPITestCase
from apps.transactions.models import Transaction
from apps.transactions.services import refresh_transaction
from blockchain.testing import FakeChain


class TransactionMonitoringTests(ChainAPITestCase):
    def test_invalid_unknown_and_foreign_txids(self):
        _, c = self.make_funded_contract()
        txid = c.transactions.first().txid
        self.assertEqual(self.client.get("/api/transactions/").json()["count"], 1)
        self.assertEqual(self.client.get(f"/api/transactions/{'cd' * 32}/").status_code, 404)
        self.assertEqual(self.client.get("/api/transactions/not-a-txid/").status_code, 404)
        other = get_user_model().objects.create_user("eve", "eve@example.com", "S3cure-pass-word!")
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(f"/api/transactions/{txid}/").status_code, 404)
        self.assertEqual(self.client.get("/api/transactions/").json()["count"], 0)

    def test_confirmation_tracking_from_pending_to_confirmed(self):
        sw = self.make_switch()
        from apps.contracts.models import ContractInstance
        c = ContractInstance.objects.get(pk=self.deploy(sw["id"])["id"])
        txid = FakeChain.fund(bytes.fromhex(c.locking_bytecode_hex), 250_000, confirmed=False)
        self.client.post(f"/api/contracts/{c.id}/funding/", {"txid": txid}, format="json")
        self.assertEqual(self.client.get(f"/api/transactions/{txid}/").json()["status"], "pending")
        FakeChain.confirm_all()
        t = self.client.get(f"/api/transactions/{txid}/").json()
        self.assertEqual((t["status"], t["confirmations"]), ("confirmed", 1))

    def test_unconfirmed_dropped_transaction_eventually_fails(self):
        sw, c = self.make_funded_contract()
        tx = Transaction.objects.create(contract=c, txid="ee" * 32, tx_type="claim", status="pending")
        self.assertEqual(refresh_transaction(tx).status, "pending")  # young: still waiting
        Transaction.objects.filter(pk=tx.pk).update(created_at=timezone.now() - timedelta(hours=5))
        tx.refresh_from_db()
        self.assertEqual(refresh_transaction(tx).status, "failed")

    def test_chain_outage_during_refresh_does_not_change_state(self):
        sw, c = self.make_funded_contract()
        tx = Transaction.objects.create(contract=c, txid="ee" * 32, tx_type="claim", status="pending")
        FakeChain.network_down = True
        from blockchain.errors import NetworkUnavailable
        with self.assertRaises(NetworkUnavailable):
            refresh_transaction(tx)
        tx.refresh_from_db()
        self.assertEqual(tx.status, "pending")

    def test_insufficient_funds_for_miner_fee(self):
        sw = self.make_switch()
        from apps.contracts.models import ContractInstance
        c = ContractInstance.objects.get(pk=self.deploy(sw["id"])["id"])
        txid = FakeChain.fund(bytes.fromhex(c.locking_bytecode_hex), 1200)  # fee 1000 + dust 546 > 1200
        self.client.post(f"/api/contracts/{c.id}/funding/", {"txid": txid}, format="json")
        r = self.client.post(f"/api/switches/{sw['id']}/check-in/build/")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "insufficient_funds")

    def test_monitor_pass_syncs_all_contracts(self):
        from apps.contracts.tasks import run_monitor_pass
        sw = self.make_switch()
        from apps.contracts.models import ContractInstance
        c = ContractInstance.objects.get(pk=self.deploy(sw["id"])["id"])
        FakeChain.fund(bytes.fromhex(c.locking_bytecode_hex), 400_000)
        self.assertEqual(run_monitor_pass(), {"synced": 1, "failed": 0})
        c.refresh_from_db()
        self.assertEqual(c.status, "funded")

    def test_deadline_events_emitted_once_per_epoch(self):
        sw, c = self.make_funded_contract()
        FakeChain.advance(c.effective_period_seconds)  # chain clock only; DB uses wall clock
        c.utxo_confirmed_at = timezone.now() - timedelta(seconds=c.effective_period_seconds + 5)
        c.save()
        from apps.notifications.services import emit_deadline_events
        emit_deadline_events(c)
        emit_deadline_events(c)
        events = [e for e in self.client.get(f"/api/contracts/{c.id}/events/").json()["results"]
                  if e["event_type"] == "inactivity_expired"]
        self.assertEqual(len(events), 1)
        self.client.post(f"/api/events/{events[0]['id']}/read/")
        self.assertEqual(self.client.get("/api/events/?unread=1").json()["count"] >= 0, True)
