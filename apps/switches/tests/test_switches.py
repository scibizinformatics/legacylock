from django.contrib.auth import get_user_model

from apps.common.testing import BENEFICIARY, RECOVERY, ChainAPITestCase
from apps.switches.models import SwitchConfiguration
from blockchain.address_validator import pkh_to_address
from blockchain.testing import FakeChain

User = get_user_model()


class ConfigurationTests(ChainAPITestCase):
    def test_valid_creation(self):
        sw = self.make_switch()
        self.assertEqual(sw["status"], "draft")
        self.assertEqual(sw["beneficiary_address"], BENEFICIARY)
        self.assertEqual(sw["activity_state"], "not_deployed")
        self.assertFalse(sw["parameters_locked"])

    def test_optional_recovery_address(self):
        r = self.client.post("/api/switches/", {k: v for k, v in self.switch_payload().items()
                                                if k != "recovery_address"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_invalid_inactivity_period(self):
        for bad in (0, 100, 65535 * 512 + 1, -5):
            r = self.client.post("/api/switches/", self.switch_payload(inactivity_period_seconds=bad), format="json")
            self.assertEqual(r.status_code, 400, bad)

    def test_invalid_beneficiary_address(self):
        mainnet = pkh_to_address(b"\x05" * 20, "mainnet")
        for bad in ("notanaddress", mainnet, BENEFICIARY[:-1] + "q", ""):
            r = self.client.post("/api/switches/", self.switch_payload(beneficiary_address=bad), format="json")
            self.assertEqual(r.status_code, 400, bad)

    def test_invalid_release_amount(self):
        for bad in (0, 545, -1):
            r = self.client.post("/api/switches/", self.switch_payload(release_amount_sats=bad), format="json")
            self.assertEqual(r.status_code, 400, bad)

    def test_missing_required_parameters(self):
        r = self.client.post("/api/switches/", {"label": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "validation_error")

    def test_update_before_deploy_and_label_after_deploy(self):
        sw = self.make_switch()
        r = self.client.patch(f"/api/switches/{sw['id']}/", {"release_amount_sats": 200_000}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["release_amount_sats"], 200_000)
        self.deploy(sw["id"])
        self.assertEqual(self.client.patch(f"/api/switches/{sw['id']}/", {"label": "Renamed"}, format="json").status_code, 200)

    def test_deployed_parameters_are_immutable_not_silently_changed(self):
        sw = self.make_switch()
        self.deploy(sw["id"])
        for patch in ({"release_amount_sats": 1_000}, {"inactivity_period_seconds": 9999},
                      {"beneficiary_address": RECOVERY}, {"recovery_address": BENEFICIARY}):
            r = self.client.patch(f"/api/switches/{sw['id']}/", patch, format="json")
            self.assertEqual(r.status_code, 409, patch)
            self.assertEqual(r.json()["error"]["code"], "immutable_parameter")
        self.assertEqual(SwitchConfiguration.objects.get(pk=sw["id"]).release_amount_sats, 100_000)

    def test_put_with_unchanged_parameters_is_allowed(self):
        sw = self.make_switch()
        self.deploy(sw["id"])
        r = self.client.put(f"/api/switches/{sw['id']}/", self.switch_payload(label="New label"), format="json")
        self.assertEqual(r.status_code, 200)

    def test_cannot_access_or_modify_another_owners_switch(self):
        sw = self.make_switch()
        other = User.objects.create_user("mallory", "m@example.com", "S3cure-pass-word!")
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(f"/api/switches/{sw['id']}/").status_code, 404)
        self.assertEqual(self.client.patch(f"/api/switches/{sw['id']}/", {"label": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/switches/{sw['id']}/").status_code, 404)
        self.assertEqual(self.client.post("/api/contracts/deploy/", {"switch_id": sw["id"]}, format="json").status_code, 404)
        self.assertEqual(self.client.get("/api/switches/").json()["count"], 0)

    def test_delete_unfunded_removes_but_funded_is_archived(self):
        sw = self.make_switch()
        self.assertEqual(self.client.delete(f"/api/switches/{sw['id']}/").status_code, 204)
        sw2, contract = self.make_funded_contract()
        r = self.client.delete(f"/api/switches/{sw2['id']}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "archived")
        contract.refresh_from_db()
        self.assertEqual(contract.status, "funded")  # on-chain contract untouched
        self.assertTrue(FakeChain().get_utxos(bytes.fromhex(contract.locking_bytecode_hex)))


class InactivityPeriodUnitTests(ChainAPITestCase):
    def create(self, **period):
        payload = {k: v for k, v in self.switch_payload().items() if k != "inactivity_period_seconds"}
        payload.update(period)
        return self.client.post("/api/switches/", payload, format="json")

    def test_each_unit_is_accepted_and_reported(self):
        cases = [((10, "minutes"), 600, 1024), ((2, "hours"), 7200, 7680),
                 ((3, "days"), 259_200, 259_584), ((6, "months"), 15_552_000, 15_552_000),
                 ((1, "years"), 31_536_000, 61_594 * 512)]
        for (value, unit), seconds, effective in cases:
            r = self.create(inactivity_value=value, inactivity_unit=unit)
            self.assertEqual(r.status_code, 201, (unit, r.content))
            body = r.json()
            self.assertEqual(body["inactivity_period_seconds"], seconds, unit)
            self.assertEqual((body["inactivity_value"], body["inactivity_unit"]), (value, unit))
            self.assertEqual(body["effective_period_seconds"], effective, unit)
            self.assertEqual(body["effective_period_seconds"] % 512, 0)
            self.assertGreaterEqual(body["effective_period_seconds"], seconds)  # never earlier than requested

    def test_minimum_allows_testing_in_minutes(self):
        # The contract counts in 512 s steps, so the smallest period is 512 s (about 8.5 minutes):
        # 9 minutes works (rounded up to 1024 s); 1 minute is below the minimum.
        ok = self.create(inactivity_value=9, inactivity_unit="minutes")
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(ok.json()["effective_period_seconds"], 1024)
        for bad in (self.create(inactivity_value=1, inactivity_unit="minutes"),
                    self.create(inactivity_period_seconds=511)):
            self.assertEqual(bad.status_code, 400)
            self.assertIn("minimum", bad.content.decode())
        self.assertEqual(self.create(inactivity_period_seconds=512).status_code, 201)

    def test_beyond_contract_limit_is_rejected_with_explanation(self):
        for value, unit in ((2, "years"), (13, "months"), (389, "days")):
            r = self.create(inactivity_value=value, inactivity_unit=unit)
            self.assertEqual(r.status_code, 400, (value, unit))
            self.assertIn("maximum", r.content.decode())
        self.assertEqual(self.create(inactivity_value=12, inactivity_unit="months").status_code, 201)

    def test_malformed_period_input(self):
        for payload in ({"inactivity_value": 5}, {"inactivity_unit": "days"},
                        {"inactivity_value": 5, "inactivity_unit": "decades"},
                        {"inactivity_value": 0, "inactivity_unit": "days"},
                        {"inactivity_value": 5, "inactivity_unit": "days", "inactivity_period_seconds": 9999},
                        {}):
            self.assertEqual(self.create(**payload).status_code, 400, payload)

    def test_period_can_be_changed_before_deploy_in_a_new_unit_and_is_locked_after(self):
        sw = self.create(inactivity_value=10, inactivity_unit="minutes").json()
        r = self.client.patch(f"/api/switches/{sw['id']}/", {"inactivity_value": 2, "inactivity_unit": "days"},
                              format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual((r.json()["inactivity_period_seconds"], r.json()["inactivity_unit"]), (172_800, "days"))
        self.deploy(sw["id"])
        same = self.client.patch(f"/api/switches/{sw['id']}/", {"inactivity_value": 48, "inactivity_unit": "hours"},
                                 format="json")
        self.assertEqual(same.status_code, 200)  # same duration in another unit is not a change
        changed = self.client.patch(f"/api/switches/{sw['id']}/", {"inactivity_value": 3, "inactivity_unit": "days"},
                                    format="json")
        self.assertEqual(changed.status_code, 409)
        self.assertEqual(changed.json()["error"]["code"], "immutable_parameter")

    def test_deployed_contract_enforces_the_effective_period(self):
        sw = self.create(inactivity_value=10, inactivity_unit="minutes").json()
        c = self.deploy(sw["id"])
        self.assertEqual(c["effective_period_seconds"], sw["effective_period_seconds"])