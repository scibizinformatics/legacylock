from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, override_settings

from apps.common.checks import check_bch_settings
from apps.common.testing import ChainAPITestCase
from blockchain.testing import FakeChain

User = get_user_model()


class HealthTests(ChainAPITestCase):
    def test_public_and_reports_database_ok(self):
        self.client.force_authenticate(None)
        r = self.client.get("/api/health/")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual((body["status"], body["database"], body["network"]), ("ok", "ok", "chipnet"))
        self.assertIsNone(body["monitor_lag_seconds"])  # nothing synced yet
        self.assertNotIn("chain", body)  # chain is only contacted on request

    def test_chain_probe(self):
        self.client.force_authenticate(None)
        r = self.client.get("/api/health/?chain=1").json()
        self.assertEqual(r["chain"], {"reachable": True, "tip_height": FakeChain.tip})
        FakeChain.network_down = True
        r = self.client.get("/api/health/?chain=1")
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["status"], r.json()["chain"]["reachable"]), ("degraded", False))

    def test_monitor_lag_reported_after_a_sync(self):
        self.make_funded_contract()
        body = self.client.get("/api/health/").json()
        self.assertIsNotNone(body["last_contract_sync_at"])
        self.assertLess(body["monitor_lag_seconds"], 60)


class ConfigurationCheckTests(SimpleTestCase):
    def ids(self):
        return {m.id for m in check_bch_settings(None)}

    @override_settings(BCH_NETWORK="chipnet", MIN_INACTIVITY_SECONDS=512, MINER_FEE_SATS=1000,
                       CASHSCRIPT_ARTIFACT_PATH=__file__, DEBUG=True)
    def test_good_configuration_has_no_problems(self):
        self.assertEqual(self.ids(), set())

    @override_settings(BCH_NETWORK="litecoin")
    def test_unknown_network_is_an_error(self):
        self.assertIn("dms.E001", self.ids())

    @override_settings(MIN_INACTIVITY_SECONDS=60)
    def test_minimum_below_contract_granularity_is_an_error(self):
        self.assertIn("dms.E002", self.ids())

    @override_settings(CASHSCRIPT_ARTIFACT_PATH="/does/not/exist.json")
    def test_missing_artifact_is_a_warning(self):
        self.assertIn("dms.W001", self.ids())

    @override_settings(DEBUG=False, ELECTRUM_VERIFY_TLS=False, MINER_FEE_SATS=100)
    def test_insecure_or_low_fee_settings_warn(self):
        self.assertTrue({"dms.W002", "dms.W003"} <= self.ids())


class RootViewTests(SimpleTestCase):
    def test_root_is_public_and_points_to_health(self):
        from rest_framework.test import APIClient
        r = APIClient().get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("/api/health/", r.json()["health"])
