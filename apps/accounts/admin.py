from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class OwnerAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Wallet", {"fields": ("owner_pubkey",)}),)
    list_display = ("username", "email", "owner_pubkey", "is_staff")
