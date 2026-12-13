from django.contrib import admin
from .models import Profile, SocialLink

# Register your models here.

class SocialLinkInline(admin.TabularInline):
    model = SocialLink
    extra = 1
    fields = ('title', 'url', 'created_at')
    readonly_fields = ('created_at',)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'first_name',
        'last_name',
        'email',
        'city',
        'created_at',
    )

    list_filter = ('city', 'created_at')
    search_fields = (
        'user__phone',
        'first_name',
        'last_name',
        'email',
    )

    readonly_fields = ('created_at', 'updated_at')

    inlines = [SocialLinkInline]


@admin.register(SocialLink)
class SocialLinkAdmin(admin.ModelAdmin):
    list_display = (
        'profile',
        'title',
        'url',
        'created_at',
    )

    search_fields = (
        'title',
        'url',
        'profile__user__phone',
    )

    list_filter = ('created_at',)
    readonly_fields = ('created_at',)