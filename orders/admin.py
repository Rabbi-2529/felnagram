from django.contrib import admin
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import Coupon, Order, OrderItem, Payment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product_name', 'sku', 'color', 'size', 'unit_price',
                       'quantity', 'line_total')
    can_delete = False

    @admin.display(description='Line total')
    def line_total(self, obj):
        return obj.line_total


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'full_name', 'city', 'item_count',
                    'total', 'payment_method', 'paid_badge', 'status',
                    'invoice_link', 'created_at')
    list_filter = ('status', 'payment_method', 'is_paid', 'created_at')
    search_fields = ('order_number', 'full_name', 'phone', 'email')
    list_editable = ('status',)
    readonly_fields = ('order_number', 'subtotal', 'total', 'paid_at',
                       'created_at', 'updated_at', 'invoice_link')
    inlines = [OrderItemInline]
    date_hierarchy = 'created_at'
    actions = ['mark_paid', 'mark_shipped', 'mark_delivered']
    fieldsets = (
        ('Order', {'fields': ('order_number', ('status', 'payment_method'),
                              ('is_paid', 'paid_at'), 'user', 'invoice_link')}),
        ('Customer', {'fields': ('full_name', 'email', 'phone',
                                 'shipping_address', 'city')}),
        ('Totals', {'fields': ('subtotal', 'shipping_fee', 'total', 'note')}),
        ('Timestamps', {'classes': ('collapse',),
                        'fields': ('created_at', 'updated_at')}),
    )

    @admin.display(description='Paid')
    def paid_badge(self, obj):
        color = '#1DB954' if obj.is_paid else '#E01E37'
        return format_html('<b style="color:{}">{}</b>', color,
                           'Paid' if obj.is_paid else 'Unpaid')

    @admin.display(description='Invoice')
    def invoice_link(self, obj):
        if not obj.pk:
            return '—'
        url = reverse('orders:invoice', args=[obj.order_number])
        return format_html('<a href="{}" target="_blank">🧾 Invoice</a>', url)

    @admin.action(description='Mark selected as PAID')
    def mark_paid(self, request, queryset):
        queryset.update(is_paid=True, paid_at=timezone.now())

    @admin.action(description='Mark selected as SHIPPED (emails customer)')
    def mark_shipped(self, request, queryset):
        for o in queryset:
            o.status = 'shipped'
            o.save()  # triggers status-change email signal

    @admin.action(description='Mark selected as DELIVERED (emails customer)')
    def mark_delivered(self, request, queryset):
        for o in queryset:
            o.status = 'delivered'
            o.save()


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'kind', 'value', 'min_spend', 'active',
                    'used_count', 'max_uses', 'valid_to')
    list_filter = ('active', 'kind')
    search_fields = ('code',)
    list_editable = ('active',)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'order', 'gateway', 'amount', 'status',
                    'created_at')
    list_filter = ('status', 'gateway')
    search_fields = ('transaction_id', 'order__order_number')
    readonly_fields = ('order', 'gateway', 'amount', 'transaction_id',
                       'raw_response', 'created_at', 'updated_at')
