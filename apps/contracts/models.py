from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel


class ContractInstance(TimeStampedModel):
    class Status(models.TextChoices):
        INSTANTIATED = "instantiated"  # address derived, nothing verified on-chain yet
        FUNDED = "funded"              # a confirmed UTXO exists
        DEPLETED = "depleted"          # previously funded, no UTXO remains

    switch = models.OneToOneField("switches.SwitchConfiguration", on_delete=models.PROTECT, related_name="contract")
    network = models.CharField(max_length=10)
    address_type = models.CharField(max_length=6, default="p2sh32")
    artifact_hash = models.CharField(max_length=64)

    # constructor arguments (public data only)
    owner_pkh = models.CharField(max_length=40)
    beneficiary_pkh = models.CharField(max_length=40)
    recovery_pkh = models.CharField(max_length=40)
    period_encoded = models.BigIntegerField()
    effective_period_seconds = models.PositiveIntegerField()
    amount_sats = models.BigIntegerField()
    miner_fee_sats = models.PositiveIntegerField()

    redeem_script_hex = models.TextField()
    locking_bytecode_hex = models.CharField(max_length=80)
    contract_address = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.INSTANTIATED, db_index=True)
    ever_funded = models.BooleanField(default=False)

    # cache of chain state, reconciled by sync_contract(); the chain is the source of truth
    balance_sats = models.BigIntegerField(default=0)
    utxo_txid = models.CharField(max_length=64, blank=True)
    utxo_vout = models.PositiveIntegerField(null=True, blank=True)
    utxo_value_sats = models.BigIntegerField(null=True, blank=True)
    utxo_height = models.PositiveIntegerField(null=True, blank=True)
    utxo_confirmed_at = models.DateTimeField(null=True, blank=True)
    extra_utxo_count = models.PositiveIntegerField(default=0)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_sync_error = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def owner(self):
        return self.switch.owner

    @property
    def last_activity_at(self):
        """Confirmation time of the current contract UTXO = start of the on-chain age counter."""
        return self.utxo_confirmed_at

    @property
    def deadline_at(self):
        if not self.utxo_confirmed_at:
            return None
        return self.utxo_confirmed_at + timedelta(seconds=self.effective_period_seconds)

    def activity_state(self, now=None):
        """Advisory only: the chain enforces the real lock using median-time-past."""
        if self.status == self.Status.INSTANTIATED:
            return "unfunded"
        if self.status == self.Status.DEPLETED:
            return "depleted"
        deadline = self.deadline_at
        if deadline is None:
            return "unknown"
        now = now or timezone.now()
        remaining = (deadline - now).total_seconds()
        if remaining <= 0:
            return "inactive"
        if remaining <= self.effective_period_seconds * settings.APPROACHING_FRACTION:
            return "approaching_expiration"
        return "active"
