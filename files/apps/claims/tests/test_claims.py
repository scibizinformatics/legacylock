"""Claim workflow tests. Inactivity is SIMULATED by advancing FakeChain's clock; the fake applies a
simplified BIP68 check. Real OP_CHECKSEQUENCEVERIFY behaviour must be verified on Chipnet."""
from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

from apps.common.testing import (BENEFICIARY, KEYED_BENEFICIARY, KEYED_BENEFICIARY_PRIV, RECOVERY,
                                 ChainAPITestCase)
from apps.claims.models import ClaimChallenge
from blockchain.message_signing import sign_message_for_tests
from apps.claims.models import Claim
from blockchain.address_validator import pkh_to_address
from blockchain.testing import FakeChain
from blockchain.tx_builder import parse_tx_hex

PERIOD_EFF = 8 * 512


class ClaimTests(ChainAPITestCase):
    def claim(self, contract, **body):
        self.client.force_authenticate(None)  # claims are public
        r = self.client.post(f"/api/contracts/{contract.id}/claim/", body, format="json")
        self.client.force_authenticate(self.user)
        return r

    def test_claim_blocked_before_inactivity_period(self):
        _, c = self.make_funded_contract()
        FakeChain.advance(PERIOD_EFF - 10)
        r = self.claim(c)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "not_yet_claimable")
        self.assertEqual(FakeChain.broadcasts, [])
        self.assertEqual(Claim.objects.count(), 0)

    def test_claim_after_period_pays_beneficiary_and_returns_remainder(self):
        _, c = self.make_funded_contract(value=500_000)
        FakeChain.advance(PERIOD_EFF + 1)
        r = self.claim(c, beneficiary_address=BENEFICIARY)
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertEqual((body["kind"], body["status"], body["amount_sats"]), ("partial", "pending", 100_000))
        self.assertEqual(body["remaining_balance_sats"], 500_000 - 100_000 - c.miner_fee_sats)
        tx = parse_tx_hex(FakeChain.broadcasts[0])
        self.assertEqual(len(tx.outputs), 2)
        self.assertEqual(tx.outputs[0].value, 100_000)
        self.assertEqual(tx.outputs[1].locking_bytecode, bytes.fromhex(c.locking_bytecode_hex))
        FakeChain.confirm_all()
        t = self.client.get(f"/api/transactions/{body['txid']}/").json()
        self.assertEqual(t["status"], "confirmed")
        self.assertEqual(Claim.objects.get().status, "confirmed")
        events = [e["event_type"] for e in self.client.get(f"/api/contracts/{c.id}/events/").json()["results"]]
        self.assertIn("claim_pending", events)
        self.assertIn("funds_released", events)

    def test_waiting_period_resets_after_claim(self):
        _, c = self.make_funded_contract()
        FakeChain.advance(PERIOD_EFF + 1)
        self.assertEqual(self.claim(c).status_code, 201)
        FakeChain.confirm_all()
        self.client.get(f"/api/contracts/{c.id}/status/")  # sync: new change output, new age start
        again = self.claim(c)
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.json()["error"]["code"], "not_yet_claimable")
        FakeChain.advance(PERIOD_EFF + 1)
        self.assertEqual(self.claim(c).status_code, 201)
        self.assertEqual(Claim.objects.filter(status__in=["pending", "confirmed"]).count(), 2)

    def test_final_sweep_when_balance_cannot_cover_amount(self):
        _, c = self.make_funded_contract(value=100_000 + 1000 + 545)
        FakeChain.advance(PERIOD_EFF + 1)
        r = self.claim(c)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["kind"], "final_sweep")
        FakeChain.confirm_all()
        self.client.get(f"/api/contracts/{c.id}/status/")
        c.refresh_from_db()
        self.assertEqual(c.status, "depleted")

    def test_unauthorized_beneficiary_address_rejected(self):
        _, c = self.make_funded_contract()
        FakeChain.advance(PERIOD_EFF + 1)
        for addr in (RECOVERY, pkh_to_address(b"\x08" * 20, "chipnet"), "junk"):
            self.assertEqual(self.claim(c, beneficiary_address=addr).status_code, 403, addr)
        self.assertEqual(FakeChain.broadcasts, [])

    def test_funds_can_only_reach_the_beneficiary_even_if_caller_is_anyone(self):
        _, c = self.make_funded_contract()
        FakeChain.advance(PERIOD_EFF + 1)
        self.assertEqual(self.claim(c).status_code, 201)  # unauthenticated caller
        tx = parse_tx_hex(FakeChain.broadcasts[0])
        self.assertEqual(tx.outputs[0].locking_bytecode, b"\x76\xa9\x14" + b"\x02" * 20 + b"\x88\xac")

    def test_double_submission_is_idempotent(self):
        _, c = self.make_funded_contract()
        FakeChain.advance(PERIOD_EFF + 1)
        first = self.claim(c)
        FakeChain.utxos[next(iter(k for k, u in FakeChain.utxos.items()
                                if u["spent"] and u["locking"] == bytes.fromhex(c.locking_bytecode_hex)))]["spent"] = False
        # even if the same output looks spendable again, only one live claim can exist for it
        second = self.claim(c)
        self.assertEqual(Claim.objects.exclude(status="failed").count(), 1)
        self.assertEqual(second.json()["id"], first.json()["id"])

    def test_node_rejection_marks_claim_failed_and_allows_retry(self):
        _, c = self.make_funded_contract()
        FakeChain.advance(PERIOD_EFF + 1)
        FakeChain.broadcast_error = "mandatory-script-verify-flag-failed"
        r = self.claim(c)
        self.assertEqual(r.status_code, 422)
        self.assertEqual(Claim.objects.get().status, "failed")
        FakeChain.broadcast_error = None
        retry = self.claim(c)
        self.assertEqual(retry.status_code, 200)  # revived same claim record
        self.assertEqual(Claim.objects.get().status, "pending")

    def test_claim_with_no_funds(self):
        sw = self.make_switch()
        from apps.contracts.models import ContractInstance
        c = ContractInstance.objects.get(pk=self.deploy(sw["id"])["id"])
        r = self.claim(c)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "no_funds")

    def test_owner_sees_claims(self):
        _, c = self.make_funded_contract()
        FakeChain.advance(PERIOD_EFF + 1)
        cid = self.claim(c).json()["id"]
        self.assertEqual(self.client.get("/api/claims/").json()["count"], 1)
        self.assertEqual(self.client.get(f"/api/claims/{cid}/").json()["id"], cid)


class RecoveryTests(ChainAPITestCase):
    def test_owner_recovery_goes_to_recovery_address_only(self):
        _, c = self.make_funded_contract(value=300_000)
        b = self.client.post(f"/api/contracts/{c.id}/recovery/build/").json()
        self.assertEqual(b["outputs"][0]["address"], RECOVERY)
        u = b["spent_utxo"]
        r = self.client.post(f"/api/contracts/{c.id}/recovery/", {
            "utxo_txid": u["txid"], "utxo_vout": u["vout"], "signature_hex": "11" * 64 + "41"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        tx = parse_tx_hex(FakeChain.broadcasts[0])
        self.assertEqual(len(tx.outputs), 1)
        self.assertEqual(tx.outputs[0].locking_bytecode, b"\x76\xa9\x14" + b"\x03" * 20 + b"\x88\xac")
        FakeChain.confirm_all()
        self.client.get(f"/api/contracts/{c.id}/status/")
        listing = self.client.get(f"/api/contracts/{c.id}/recovery/").json()
        self.assertEqual((len(listing), listing[0]["status"]), (1, "confirmed"))

    def test_recovery_requires_owner(self):
        _, c = self.make_funded_contract()
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(f"/api/contracts/{c.id}/recovery/build/").status_code, 401)
        from django.contrib.auth import get_user_model
        other = get_user_model().objects.create_user("eve", "eve@example.com", "S3cure-pass-word!")
        self.client.force_authenticate(other)
        self.assertEqual(self.client.post(f"/api/contracts/{c.id}/recovery/build/").status_code, 404)

    def test_default_recovery_is_owner_key(self):
        sw, c = self.make_funded_contract(recovery_address="")
        self.assertEqual(c.recovery_pkh, c.owner_pkh)


class SignedChallengeTests(ChainAPITestCase):
    """Optional API-level check. The covenant, not this check, is what protects the funds."""

    def setUp(self):
        super().setUp()
        _, self.c = self.make_funded_contract(beneficiary_address=KEYED_BENEFICIARY)
        FakeChain.advance(PERIOD_EFF + 1)
        self.client.force_authenticate(None)

    def challenge(self, contract=None):
        r = self.client.post(f"/api/contracts/{(contract or self.c).id}/claim/challenge/")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def post_claim(self, **body):
        return self.client.post(f"/api/contracts/{self.c.id}/claim/", body, format="json")

    def signed(self, priv=KEYED_BENEFICIARY_PRIV):
        ch = self.challenge()
        return {"challenge_nonce": ch["nonce"], "signature": sign_message_for_tests(priv, ch["message"])}

    def test_valid_signed_challenge_marks_claim_verified(self):
        r = self.post_claim(**self.signed())
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.json()["beneficiary_verified"])
        self.assertEqual(Claim.objects.get().beneficiary_verified, True)

    def test_unsigned_claim_still_allowed_by_default_and_flagged_unverified(self):
        r = self.post_claim()
        self.assertEqual(r.status_code, 201)
        self.assertFalse(r.json()["beneficiary_verified"])

    @override_settings(REQUIRE_BENEFICIARY_SIGNATURE=True)
    def test_signature_can_be_made_mandatory(self):
        self.assertEqual(self.post_claim().status_code, 403)
        self.assertEqual(FakeChain.broadcasts, [])
        self.assertEqual(self.post_claim(**self.signed()).status_code, 201)

    def test_wrong_key_is_rejected(self):
        r = self.post_claim(**self.signed(priv=KEYED_BENEFICIARY_PRIV + 1))
        self.assertEqual(r.status_code, 403)
        self.assertEqual(FakeChain.broadcasts, [])
        self.assertEqual(Claim.objects.count(), 0)

    def test_challenge_is_single_use(self):
        body = self.signed()
        self.assertEqual(self.post_claim(**body).status_code, 201)
        replay = self.post_claim(**body)
        self.assertEqual(replay.status_code, 403)

    def test_expired_challenge_rejected(self):
        body = self.signed()
        ClaimChallenge.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.post_claim(**body).status_code, 403)

    def test_challenge_cannot_be_used_on_another_contract(self):
        body = self.signed()  # issued for self.c
        self.client.force_authenticate(self.user)
        _, other = self.make_funded_contract(beneficiary_address=KEYED_BENEFICIARY, release_amount_sats=200_000)
        self.client.force_authenticate(None)
        r = self.client.post(f"/api/contracts/{other.id}/claim/", body, format="json")
        self.assertEqual(r.status_code, 403)

    def test_nonce_and_signature_must_come_together(self):
        ch = self.challenge()
        self.assertEqual(self.post_claim(challenge_nonce=ch["nonce"]).status_code, 400)
        self.assertEqual(self.post_claim(signature="AAAA").status_code, 400)

    def test_malformed_signature_rejected(self):
        ch = self.challenge()
        self.assertEqual(self.post_claim(challenge_nonce=ch["nonce"], signature="not-base64!!").status_code, 403)

    def test_challenge_endpoint_is_public_and_does_not_leak_other_data(self):
        ch = self.challenge()
        self.assertEqual(set(ch), {"nonce", "message", "expires_at"})
        self.assertIn(self.c.contract_address, ch["message"])


class ClaimStateTests(ChainAPITestCase):
    """How the cached contract state behaves while a claim is still unconfirmed."""

    def claim(self, contract):
        self.client.force_authenticate(None)
        r = self.client.post(f"/api/contracts/{contract.id}/claim/", {}, format="json")
        self.client.force_authenticate(self.user)
        return r

    def status(self, contract):
        return self.client.get(f"/api/contracts/{contract.id}/status/").json()

    def test_not_depleted_while_final_sweep_is_unconfirmed(self):
        _, c = self.make_funded_contract(value=100_000 + 1000 + 545)
        FakeChain.advance(PERIOD_EFF + 1)
        self.assertEqual(self.claim(c).status_code, 201)
        self.assertEqual(self.status(c)["status"], "funded")      # sweep still in the mempool
        FakeChain.confirm_all()
        self.assertEqual(self.status(c)["status"], "depleted")    # now it is really empty
        self.assertEqual(self.client.get(f"/api/contracts/{c.id}/").json()["activity_state"], "depleted")

    def test_balance_not_shown_as_zero_while_partial_claim_is_unconfirmed(self):
        _, c = self.make_funded_contract(value=500_000)
        FakeChain.advance(PERIOD_EFF + 1)
        self.assertEqual(self.claim(c).status_code, 201)
        self.assertEqual(self.status(c)["balance_sats"], 500_000)   # last confirmed balance kept
        FakeChain.confirm_all()
        self.assertEqual(self.status(c)["balance_sats"], 500_000 - 100_000 - c.miner_fee_sats)
