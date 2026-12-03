from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, OTP

# Register your models here.

@admin.register(User)
class CustomUserAdmin(UserAdmin):

    model = User
    ordering = ("created_at",)
    list_display = (
        "phone",
        "role",
        "is_active",
        "is_staff",
        "created_at",
    )
    list_filter = (
        "role",
        "is_active",
        "is_staff",
    )
    search_fields = ("phone",)
    fieldsets = (
        ("User Information", {
            "fields": ("phone", "password")
        }),
        ("Permissions", {
            "fields": (
                "role",
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at")
        }),
    )
    readonly_fields = ("created_at", "updated_at")
    add_fieldsets = (
        ("Create User", {
            "classes": ("wide",),
            "fields": (
                "phone",
                "password1",
                "password2",
                "role",
                "is_active",
                "is_staff",
                "is_superuser",
            ),
        }),
    )

@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):

    list_display = (
        "phone",
        "purpose",
        "otp_code",
        "is_used",
        "created_at",
    )
    list_filter = (
        "purpose",
        "is_used",
    )
    search_fields = ("phone",)
    readonly_fields = ("created_at",)