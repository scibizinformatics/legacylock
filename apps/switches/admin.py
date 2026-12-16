from django.contrib import admin

from .models import SwitchConfiguration


@admin.register(SwitchConfiguration)
class SwitchAdmin(admin.ModelAdmin):
    list_display = ("id", "owner", "label", "status", "inactivity_period_seconds", "release_amount_sats", "created_at")
    list_filter = ("status",)
    search_fields = ("label", "owner__username")
