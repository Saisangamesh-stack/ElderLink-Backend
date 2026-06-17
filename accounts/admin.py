from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import OTPRequest, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("phone", "email", "name", "role", "is_active", "date_joined")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("phone", "email", "name")
    ordering = ("-date_joined",)
    fieldsets = (
        (None, {"fields": ("phone", "email", "password")}),
        ("Personal info", {"fields": ("name",)}),
        ("Permissions", {"fields": ("role", "is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("date_joined", "last_login")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("phone", "email", "name", "role", "password1", "password2")}),
    )
    readonly_fields = ("date_joined", "last_login")


@admin.register(OTPRequest)
class OTPRequestAdmin(admin.ModelAdmin):
    list_display = ("phone", "email", "is_used", "expires_at", "created_at")
    list_filter = ("is_used",)
    search_fields = ("phone", "email")
    readonly_fields = ("hashed_otp",)
