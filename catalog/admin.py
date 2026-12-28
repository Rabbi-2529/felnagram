"""Felnagram admin — branded, Select2-powered (autocomplete), variant inlines.

Django's admin ships Select2; declaring ``autocomplete_fields`` turns the
relevant dropdowns into AJAX Select2 widgets automatically.
"""
from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Brand, Category, Color, Department, FabricType, Product, ProductImage,
    ProductVariant, Review, Size, SizeChart,
)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'ordering', 'is_active')
    list_editable = ('ordering', 'is_active')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'is_active')
    list_filter = ('department', 'is_active')
    search_fields = ('name', 'department__name')
    autocomplete_fields = ('department',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(FabricType)
class FabricTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Color)
class ColorAdmin(admin.ModelAdmin):
    list_display = ('swatch', 'name', 'hex_code')
    search_fields = ('name',)

    @admin.display(description='Swatch')
    def swatch(self, obj):
        return format_html(
            '<span style="display:inline-block;width:18px;height:18px;'
            'border-radius:3px;border:1px solid #ccc;background:{}"></span>',
            obj.hex_code,
        )


@admin.register(Size)
class SizeAdmin(admin.ModelAdmin):
    list_display = ('name', 'ordering')
    list_editable = ('ordering',)
    search_fields = ('name',)


@admin.register(SizeChart)
class SizeChartAdmin(admin.ModelAdmin):
    list_display = ('title',)
    search_fields = ('title',)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    autocomplete_fields = ('color',)
    fields = ('preview', 'image', 'color', 'alt_text', 'is_primary', 'ordering')
    readonly_fields = ('preview',)

    @admin.display(description='Preview')
    def preview(self, obj):
        if obj.pk and obj.image:
            return format_html(
                '<img src="{}" style="height:56px;border-radius:4px;" />', obj.image.url
            )
        return '—'


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1
    autocomplete_fields = ('color', 'size')
    fields = ('color', 'size', 'sku', 'price_override', 'stock', 'is_active')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'thumb', 'name', 'sku', 'category', 'brand', 'current_price_display',
        'stock_badge', 'is_active', 'is_featured',
    )
    list_display_links = ('thumb', 'name')
    list_filter = (
        'is_active', 'is_featured', 'pattern',
        'category__department', 'category', 'brand', 'fabric_type',
    )
    list_editable = ('is_active', 'is_featured')
    search_fields = ('name', 'sku', 'category__name', 'brand__name')
    autocomplete_fields = ('category', 'brand', 'fabric_type', 'size_chart')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductVariantInline, ProductImageInline]
    save_on_top = True
    list_per_page = 25
    fieldsets = (
        ('Basics', {
            'fields': ('name', 'slug', 'sku', 'category', 'brand',
                       ('is_active', 'is_featured')),
        }),
        ('Descriptions', {
            'fields': ('short_description', 'description'),
        }),
        ('Fabric details', {
            'fields': ('fabric_type', 'pattern', 'gsm', 'care_instructions',
                       'size_chart'),
        }),
        ('Pricing', {
            'fields': ('price', 'sale_price'),
        }),
        ('SEO', {
            'classes': ('collapse',),
            'fields': ('meta_title', 'meta_description'),
        }),
    )

    @admin.display(description='')
    def thumb(self, obj):
        img = obj.primary_image
        if img:
            return format_html(
                '<img src="{}" style="height:40px;width:40px;object-fit:cover;'
                'border-radius:5px;" />', img.url
            )
        return format_html('<span style="color:#bbb;">no image</span>')

    @admin.display(description='Price')
    def current_price_display(self, obj):
        if obj.is_on_sale:
            return format_html(
                '<span style="color:#E01E37;font-weight:600;">{}</span> '
                '<s style="color:#999;">{}</s>', obj.sale_price, obj.price,
            )
        return obj.price

    @admin.display(description='Stock')
    def stock_badge(self, obj):
        total = obj.total_stock
        color = '#1DB954' if total > 10 else ('#E8A200' if total > 0 else '#E01E37')
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:10px;font-size:11px;">{}</span>', color, total,
        )


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'title', 'is_approved', 'created_at')
    list_filter = ('is_approved', 'rating', 'created_at')
    search_fields = ('product__name', 'user__username', 'title', 'body')
    list_editable = ('is_approved',)
    autocomplete_fields = ('product', 'user')
    actions = ['approve', 'unapprove']

    @admin.action(description='Approve selected reviews')
    def approve(self, request, queryset):
        queryset.update(is_approved=True)

    @admin.action(description='Unapprove selected reviews')
    def unapprove(self, request, queryset):
        queryset.update(is_approved=False)


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ('sku', 'product', 'color', 'size', 'price', 'stock', 'is_active')
    list_filter = ('is_active', 'color', 'size')
    search_fields = ('sku', 'product__name')
    autocomplete_fields = ('product', 'color', 'size')
    list_editable = ('stock', 'is_active')
