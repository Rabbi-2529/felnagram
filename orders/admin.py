from django.contrib import admin

from .models import Order, OrderItem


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
                    'total', 'payment_method', 'status', 'created_at')
    list_filter = ('status', 'payment_method', 'created_at')
    search_fields = ('order_number', 'full_name', 'phone', 'email')
    list_editable = ('status',)
    readonly_fields = ('order_number', 'subtotal', 'total', 'created_at', 'updated_at')
    inlines = [OrderItemInline]
    date_hierarchy = 'created_at'
    fieldsets = (
        ('Order', {'fields': ('order_number', ('status', 'payment_method'), 'user')}),
        ('Customer', {'fields': ('full_name', 'email', 'phone',
                                 'shipping_address', 'city')}),
        ('Totals', {'fields': ('subtotal', 'shipping_fee', 'total', 'note')}),
        ('Timestamps', {'classes': ('collapse',),
                        'fields': ('created_at', 'updated_at')}),
    )
