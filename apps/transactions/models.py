from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class Transaction(TimeStampedModel):
    class Type(models.TextChoices):
        FUNDING = "funding"
        CHECK_IN = "check_in"
        CLAIM = "claim"
        RECOVERY = "recovery"

    class Status(models.TextChoices):
        PENDING = "pending"
        CONFIRMED = "confirmed"
        FAILED = "failed"      # dropped / never seen on-chain within the TTL
        REJECTED = "rejected"  # node refused it at broadcast

    contract = models.ForeignKey("contracts.ContractInstance", on_delete=models.PROTECT, related_name="transactions")
    txid = models.CharField(max_length=64, unique=True)  # unique => replay / duplicate protection
    tx_type = models.CharField(max_length=10, choices=Type.choices)
    from_address = models.CharField(max_length=100, blank=True)
    to_address = models.CharField(max_length=100, blank=True)
    amount_sats = models.BigIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    confirmations = models.PositiveIntegerField(default=0)
    block_time = models.DateTimeField(null=True, blank=True)
    error_message = models.CharField(max_length=300, blank=True)
    raw_hex = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["contract", "tx_type"])]
