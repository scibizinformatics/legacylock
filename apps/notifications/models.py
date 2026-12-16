from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class SystemEvent(TimeStampedModel):
    class Type(models.TextChoices):
        CHECK_IN_CONFIRMED = "check_in_confirmed"
        DEADLINE_APPROACHING = "deadline_approaching"
        INACTIVITY_EXPIRED = "inactivity_expired"
        FUNDING_CONFIRMED = "funding_confirmed"
        CLAIM_PENDING = "claim_pending"
        FUNDS_RELEASED = "funds_released"
        TRANSACTION_FAILED = "transaction_failed"
        RECOVERY_SUBMITTED = "recovery_submitted"
        RECOVERY_CONFIRMED = "recovery_confirmed"
        CONTRACT_CREATED = "contract_created"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="events")
    contract = models.ForeignKey("contracts.ContractInstance", null=True, blank=True, on_delete=models.CASCADE,
                                 related_name="events")
    event_type = models.CharField(max_length=30, choices=Type.choices)
    message = models.CharField(max_length=300)
    payload = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    dedupe_key = models.CharField(max_length=200, null=True, blank=True, unique=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["owner", "is_read"])]
