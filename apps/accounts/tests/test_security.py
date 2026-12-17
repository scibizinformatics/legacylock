"""Regression tests for the security review (permissions, validation, throttling)."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.request import Request
from rest_framework.settings import api_settings
from rest_framework.test import APIRequestFactory
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common.testing import ChainAPITestCase
from apps.common.throttles import ChainThrottle

User = get_user_model()
OFF_CURVE_KEY = "02" + format(5, "064x")  # looks like a public key, but no private key can exist for it


class OwnerKeyValidationTests(ChainAPITestCase):
    def test_register_rejects_a_key_that_is_not_on_the_curve(self):
        self.client.force_authenticate(None)
        r = self.client.post("/api/auth/register/", {
            "username": "carol", "email": "carol@example.com", "password": "Correct-horse-9",
            "owner_pubkey": OFF_CURVE_KEY}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("owner_pubkey", r.json()["error"]["details"])
        self.assertFalse(User.objects.filter(username="carol").exists())

    def test_profile_rejects_a_key_that_is_not_on_the_curve(self):
        r = self.client.patch("/api/auth/profile/", {"owner_pubkey": OFF_CURVE_KEY}, format="json")
        self.assertEqual(r.status_code, 400)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.owner_pubkey, OFF_CURVE_KEY)

    def test_deploy_refuses_a_bad_key_even_if_it_got_into_the_database(self):
        sw = self.make_switch()
        User.objects.filter(pk=self.user.pk).update(owner_pubkey=OFF_CURVE_KEY)
        r = self.client.post("/api/contracts/deploy/", {"switch_id": sw["id"]}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "invalid_owner_pubkey")


class LogoutHardeningTests(ChainAPITestCase):
    def test_non_object_body_is_a_400_not_a_server_error(self):
        for body in ([], ["x"], "text", 5):
            r = self.client.post("/api/auth/logout/", body, format="json")
            self.assertEqual(r.status_code, 400, body)
        r = self.client.post("/api/auth/logout/", {"refresh": ["not", "a", "string"]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_cannot_revoke_another_users_refresh_token(self):
        other = User.objects.create_user("bob", "bob@example.com", "S3cure-pass-word!")
        theirs = str(RefreshToken.for_user(other))
        r = self.client.post("/api/auth/logout/", {"refresh": theirs}, format="json")
        self.assertEqual(r.status_code, 400)
        RefreshToken(theirs)  # still valid: raises TokenError if it had been blacklisted

    def test_own_refresh_token_is_revoked(self):
        mine = str(RefreshToken.for_user(self.user))
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": mine}, format="json").status_code, 204)


class ThrottlingTests(ChainAPITestCase):
    def test_forwarded_for_header_cannot_be_used_to_dodge_rate_limits(self):
        self.assertEqual(api_settings.NUM_PROXIES, 0)
        request = Request(APIRequestFactory().get("/", HTTP_X_FORWARDED_FOR="9.9.9.9, 8.8.8.8", REMOTE_ADDR="1.2.3.4"))
        self.assertEqual(AnonRateThrottle().get_ident(request), "1.2.3.4")

    def test_chain_endpoints_have_their_own_limit(self):
        sw, c = self.make_funded_contract()
        cache.clear()  # the funding call above already counted toward the "chain" limit
        with mock.patch.object(ChainThrottle, "get_rate", return_value="2/min"):
            codes = [self.client.get(f"/api/contracts/{c.pk}/balance/").status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])