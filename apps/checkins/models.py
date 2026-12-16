from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class CheckInRecord(TimeStampedModel):
    """One owner check-in. It only counts as activity once its transaction is confirmed."""

    contract = models.ForeignKey("contracts.ContractInstance", on_delete=models.PROTECT, related_name="check_ins")
    transaction = models.OneToOneField("transactions.Transaction", on_delete=models.PROTECT, related_name="check_in")
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    spent_utxo_txid = models.CharField(max_length=64)
    spent_utxo_vout = models.PositiveIntegerField()
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
