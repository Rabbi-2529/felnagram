from django.contrib import admin

from .models import Address, Profile, WishlistItem


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'city', 'country')
    search_fields = ('user__username', 'user__email', 'phone')


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('label', 'user', 'full_name', 'city', 'is_default')
    list_filter = ('is_default', 'country', 'city')
    search_fields = ('full_name', 'user__username', 'phone', 'city')


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'created_at')
    search_fields = ('user__username', 'product__name')
    autocomplete_fields = ('product',)
