from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel


class Claim(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending"
        CONFIRMED = "confirmed"
        FAILED = "failed"

    class Kind(models.TextChoices):
        PARTIAL = "partial"            # `amount` paid, remainder returned to the contract
        FINAL_SWEEP = "final_sweep"    # balance too small for covenant change; all sent to beneficiary

    contract = models.ForeignKey("contracts.ContractInstance", on_delete=models.PROTECT, related_name="claims")
    transaction = models.OneToOneField("transactions.Transaction", null=True, blank=True,
                                       on_delete=models.PROTECT, related_name="claim")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    beneficiary_address = models.CharField(max_length=100)
    amount_sats = models.BigIntegerField()
    remaining_balance_sats = models.BigIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    spent_utxo_txid = models.CharField(max_length=64)
    spent_utxo_vout = models.PositiveIntegerField()
    error_message = models.CharField(max_length=300, blank=True)
    beneficiary_verified = models.BooleanField(default=False)  # a valid signed challenge accompanied the request

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # at most one live claim per contract output: stops double-submission races
            models.UniqueConstraint(fields=["contract", "spent_utxo_txid", "spent_utxo_vout"],
                                    condition=~Q(status="failed"), name="uniq_live_claim_per_utxo"),
        ]


class ClaimChallenge(TimeStampedModel):
    """Single-use, short-lived message the beneficiary signs to prove control of the beneficiary address."""

    contract = models.ForeignKey("contracts.ContractInstance", on_delete=models.CASCADE,
                                 related_name="claim_challenges")
    nonce = models.CharField(max_length=64, unique=True)
    message = models.TextField()
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
