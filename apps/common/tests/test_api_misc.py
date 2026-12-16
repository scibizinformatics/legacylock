from django.contrib.auth import get_user_model

from apps.common.testing import ChainAPITestCase
from blockchain.testing import FakeChain

User = get_user_model()


class EventsApiTests(ChainAPITestCase):
    def test_events_list_filter_and_mark_read(self):
        self.deploy(self.make_switch()["id"])
        events = self.client.get("/api/events/").json()
        self.assertGreaterEqual(events["count"], 1)
        first = events["results"][0]
        self.assertEqual((first["event_type"], first["is_read"]), ("contract_created", False))
        self.assertEqual(self.client.get("/api/events/?unread=1").json()["count"], events["count"])
        r = self.client.post(f"/api/events/{first['id']}/read/")
        self.assertEqual((r.status_code, r.json()["is_read"]), (200, True))
        self.assertEqual(self.client.get("/api/events/?unread=1").json()["count"], events["count"] - 1)
        self.assertEqual(self.client.post("/api/events/read-all/").status_code, 200)
        self.assertEqual(self.client.get("/api/events/?unread=1").json()["count"], 0)

    def test_events_are_private_to_their_owner(self):
        self.deploy(self.make_switch()["id"])
        event_id = self.client.get("/api/events/").json()["results"][0]["id"]
        other = User.objects.create_user("eve", "eve@example.com", "S3cure-pass-word!")
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get("/api/events/").json()["count"], 0)
        self.assertEqual(self.client.get(f"/api/events/{event_id}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/events/{event_id}/read/").status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/events/").status_code, 401)


class ProfileTests(ChainAPITestCase):
    def test_update_email_but_not_username(self):
        r = self.client.patch("/api/auth/profile/", {"email": "NEW@Example.com", "username": "hacker"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["email"], r.json()["username"]), ("new@example.com", "owner"))

    def test_duplicate_email_rejected(self):
        User.objects.create_user("bob", "bob@example.com", "S3cure-pass-word!")
        r = self.client.patch("/api/auth/profile/", {"email": "bob@example.com"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_logout_with_invalid_refresh_token(self):
        r = self.client.post("/api/auth/logout/", {"refresh": "garbage"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "invalid_token")


class ActivityAndFilterTests(ChainAPITestCase):
    def test_activity_endpoint_serves_cached_state_when_chain_is_down(self):
        sw, c = self.make_funded_contract()
        FakeChain.network_down = True
        r = self.client.get(f"/api/switches/{sw['id']}/activity/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["stale"])
        self.assertEqual(r.json()["state"], "active")
        self.assertGreater(r.json()["remaining_seconds"], 0)

    def test_activity_for_undeployed_switch_is_a_clean_conflict(self):
        sw = self.make_switch()
        r = self.client.get(f"/api/switches/{sw['id']}/activity/")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (409, "not_deployed"))

    def test_transaction_type_filter(self):
        self.make_funded_contract()
        self.assertEqual(self.client.get("/api/transactions/?type=funding").json()["count"], 1)
        self.assertEqual(self.client.get("/api/transactions/?type=claim").json()["count"], 0)
