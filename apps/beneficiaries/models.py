from django.db import models

from apps.common.models import TimeStampedModel


class Beneficiary(TimeStampedModel):
    """The single address a switch pays to (the contract supports exactly one beneficiary)."""

    switch = models.OneToOneField("switches.SwitchConfiguration", on_delete=models.CASCADE,
                                  related_name="beneficiary")
    address = models.CharField(max_length=100)
    name = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name_plural = "beneficiaries"
        indexes = [models.Index(fields=["address"])]
