from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedModel


class SwitchConfiguration(TimeStampedModel):
    """Owner-facing configuration. Period/amount/beneficiary/recovery become IMMUTABLE once a
    contract instance exists, because they are baked into the contract address."""

    class Status(models.TextChoices):
        DRAFT = "draft"                        # no contract instantiated yet
        AWAITING_FUNDING = "awaiting_funding"  # contract address derived, no verified funds
        ACTIVE = "active"                      # funding verified on-chain
        DEPLETED = "depleted"                  # contract output fully spent
        ARCHIVED = "archived"                  # owner removed it from the dashboard; chain untouched

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="switches")
    label = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    inactivity_period_seconds = models.PositiveIntegerField(
        validators=[MinValueValidator(512), MaxValueValidator(65535 * 512)])
    inactivity_value = models.PositiveIntegerField(null=True, blank=True)  # as entered, e.g. 6
    inactivity_unit = models.CharField(max_length=7, blank=True)           # e.g. "months"
    release_amount_sats = models.BigIntegerField(
        validators=[MinValueValidator(546), MaxValueValidator(21_000_000 * 10**8)])
    recovery_address = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Switch {self.id} ({self.status})"
