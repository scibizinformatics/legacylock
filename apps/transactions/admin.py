from django.contrib import admin

from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("txid", "tx_type", "status", "confirmations", "amount_sats", "created_at")
    list_filter = ("tx_type", "status")
    search_fields = ("txid",)
    readonly_fields = [f.name for f in Transaction._meta.fields]
