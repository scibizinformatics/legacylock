from django.contrib import admin

from .models import ContractInstance


@admin.register(ContractInstance)
class ContractAdmin(admin.ModelAdmin):
    """Read-only: contract parameters are baked into the on-chain address and must never be edited."""
    list_display = ("contract_address", "status", "balance_sats", "network", "last_synced_at")
    list_filter = ("status", "network")
    search_fields = ("contract_address",)

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
