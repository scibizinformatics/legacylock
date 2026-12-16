from django.conf import settings
from django.db import transaction
from rest_framework import serializers

from apps.beneficiaries.models import Beneficiary
from apps.common.exceptions import ImmutableParameter
from blockchain.address_validator import InvalidAddress, normalize_p2pkh
from blockchain.cashscript_service import encode_time_period
from blockchain.periods import UNIT_CHOICES, to_seconds

from .models import SwitchConfiguration

IMMUTABLE_AFTER_DEPLOY = ("inactivity_period_seconds", "release_amount_sats", "beneficiary_address",
                          "recovery_address")


def _address(value):
    try:
        return normalize_p2pkh(value, settings.BCH_NETWORK)
    except InvalidAddress as exc:
        raise serializers.ValidationError(str(exc))


class SwitchWriteSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=100, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    # Give EITHER inactivity_period_seconds OR inactivity_value + inactivity_unit
    inactivity_period_seconds = serializers.IntegerField(required=False)
    inactivity_value = serializers.IntegerField(required=False, min_value=1)
    inactivity_unit = serializers.ChoiceField(choices=UNIT_CHOICES, required=False)
    release_amount_sats = serializers.IntegerField()
    beneficiary_address = serializers.CharField(max_length=100)
    beneficiary_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    recovery_address = serializers.CharField(max_length=100, required=False, allow_blank=True)

    def validate_inactivity_period_seconds(self, value):
        lo, hi = settings.MIN_INACTIVITY_SECONDS, settings.MAX_INACTIVITY_SECONDS
        if value < lo:
            raise serializers.ValidationError(
                f"Too short: the minimum is {lo} seconds (the contract counts time in 512-second steps).")
        if value > hi:
            raise serializers.ValidationError(
                f"Too long: the maximum is {hi} seconds (about 388 days: 12 months, or 1 year). "
                "The contract's relative time-lock cannot represent longer periods.")
        return value

    def validate(self, attrs):
        has_seconds = "inactivity_period_seconds" in attrs
        has_unit_input = "inactivity_value" in attrs or "inactivity_unit" in attrs
        if has_seconds and has_unit_input:
            raise serializers.ValidationError(
                "Provide either inactivity_period_seconds or inactivity_value + inactivity_unit, not both.")
        if has_unit_input:
            if "inactivity_value" not in attrs or "inactivity_unit" not in attrs:
                raise serializers.ValidationError("inactivity_value and inactivity_unit must be given together.")
            try:
                seconds = to_seconds(attrs["inactivity_value"], attrs["inactivity_unit"])
            except ValueError as exc:
                raise serializers.ValidationError({"inactivity_value": str(exc)})
            try:
                attrs["inactivity_period_seconds"] = self.validate_inactivity_period_seconds(seconds)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"inactivity_value": exc.detail})
        elif not has_seconds and not self.partial:
            raise serializers.ValidationError(
                {"inactivity_period_seconds": "Provide inactivity_period_seconds or inactivity_value + inactivity_unit."})
        return attrs

    def validate_release_amount_sats(self, value):
        if not settings.MIN_RELEASE_SATS <= value <= 21_000_000 * 10**8:
            raise serializers.ValidationError(f"Must be at least {settings.MIN_RELEASE_SATS} satoshis.")
        return value

    def validate_beneficiary_address(self, value):
        return _address(value)

    def validate_recovery_address(self, value):
        return _address(value) if value else ""

    def _check_immutable(self, instance, data):
        contract = getattr(instance, "contract", None)
        if contract is None:
            return
        current = {"inactivity_period_seconds": instance.inactivity_period_seconds,
                   "release_amount_sats": instance.release_amount_sats,
                   "beneficiary_address": instance.beneficiary.address,
                   "recovery_address": instance.recovery_address}
        changed = [f for f in IMMUTABLE_AFTER_DEPLOY if f in data and data[f] != current[f]]
        if changed:
            raise ImmutableParameter(
                "These parameters are fixed in the deployed contract and cannot be changed: "
                + ", ".join(changed) + ". Create a new switch and migrate funds instead.",
                extra={"fields": changed})

    @transaction.atomic
    def create(self, validated):
        sw = SwitchConfiguration.objects.create(
            owner=self.context["request"].user, label=validated.get("label", ""), notes=validated.get("notes", ""),
            inactivity_period_seconds=validated["inactivity_period_seconds"],
            inactivity_value=validated.get("inactivity_value"), inactivity_unit=validated.get("inactivity_unit", ""),
            release_amount_sats=validated["release_amount_sats"],
            recovery_address=validated.get("recovery_address", ""))
        Beneficiary.objects.create(switch=sw, address=validated["beneficiary_address"],
                                   name=validated.get("beneficiary_name", ""))
        return sw

    @transaction.atomic
    def update(self, instance, validated):
        self._check_immutable(instance, validated)
        for f in ("label", "notes", "inactivity_period_seconds", "release_amount_sats", "recovery_address"):
            if f in validated:
                setattr(instance, f, validated[f])
        if "inactivity_period_seconds" in validated:  # keep the owner's chosen unit in sync with the seconds
            instance.inactivity_value = validated.get("inactivity_value")
            instance.inactivity_unit = validated.get("inactivity_unit", "")
        instance.save()
        ben = instance.beneficiary
        if "beneficiary_address" in validated:
            ben.address = validated["beneficiary_address"]
        if "beneficiary_name" in validated:
            ben.name = validated["beneficiary_name"]
        ben.save()
        return instance


class SwitchReadSerializer(serializers.ModelSerializer):
    beneficiary_address = serializers.CharField(source="beneficiary.address", read_only=True)
    beneficiary_name = serializers.CharField(source="beneficiary.name", read_only=True)
    contract_id = serializers.SerializerMethodField()
    contract_address = serializers.SerializerMethodField()
    activity_state = serializers.SerializerMethodField()
    last_activity_at = serializers.SerializerMethodField()
    deadline_at = serializers.SerializerMethodField()
    parameters_locked = serializers.SerializerMethodField()
    effective_period_seconds = serializers.SerializerMethodField()

    class Meta:
        model = SwitchConfiguration
        fields = ("id", "label", "notes", "status", "inactivity_period_seconds", "inactivity_value", "inactivity_unit",
                  "effective_period_seconds", "release_amount_sats",
                  "beneficiary_address", "beneficiary_name", "recovery_address", "contract_id", "contract_address",
                  "activity_state", "last_activity_at", "deadline_at", "parameters_locked", "created_at", "updated_at")

    def _contract(self, obj):
        return getattr(obj, "contract", None)

    def get_contract_id(self, obj):
        c = self._contract(obj)
        return str(c.id) if c else None

    def get_contract_address(self, obj):
        c = self._contract(obj)
        return c.contract_address if c else None

    def get_activity_state(self, obj):
        c = self._contract(obj)
        return c.activity_state() if c else "not_deployed"

    def get_last_activity_at(self, obj):
        c = self._contract(obj)
        return c.last_activity_at if c else None

    def get_deadline_at(self, obj):
        c = self._contract(obj)
        return c.deadline_at if c else None

    def get_effective_period_seconds(self, obj):
        """What the contract will really enforce: the period rounded UP to a 512-second multiple."""
        return encode_time_period(obj.inactivity_period_seconds)[1]

    def get_parameters_locked(self, obj):
        return self._contract(obj) is not None
