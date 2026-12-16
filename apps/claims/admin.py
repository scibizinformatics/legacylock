from django.contrib import admin

from .models import Claim


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ("id", "contract", "kind", "amount_sats", "status", "beneficiary_verified", "created_at")
    list_filter = ("status", "kind")
