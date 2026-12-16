from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class RecoveryRecord(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending"
        CONFIRMED = "confirmed"
        FAILED = "failed"

    contract = models.ForeignKey("contracts.ContractInstance", on_delete=models.PROTECT, related_name="recoveries")
    transaction = models.OneToOneField("transactions.Transaction", null=True, blank=True,
                                       on_delete=models.PROTECT, related_name="recovery")
    recovery_address = models.CharField(max_length=100)
    amount_sats = models.BigIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    spent_utxo_txid = models.CharField(max_length=64)
    spent_utxo_vout = models.PositiveIntegerField()

    class Meta:
        ordering = ["-created_at"]
