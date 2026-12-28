"""Felnagram catalog models — fabric & clothing domain.

Hierarchy:  Department -> Category -> Product
A Product owns many ProductVariant rows (one per Color x Size), plus images.
"""
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Department(TimeStamped):
    """Top level grouping: Men / Women / Kids ..."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    ordering = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordering', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Category(TimeStamped):
    """e.g. Shirts, Sarees, Three-piece, Fabric by the yard."""

    department = models.ForeignKey(
        Department, on_delete=models.CASCADE, related_name='categories'
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['department', 'name']
        unique_together = [('department', 'name')]
        verbose_name_plural = 'Categories'

    def __str__(self):
        return f'{self.department} / {self.name}'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(f'{self.department.name}-{self.name}')
        super().save(*args, **kwargs)


class Brand(TimeStamped):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    logo = models.ImageField(upload_to='brands/', blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class FabricType(TimeStamped):
    """Cotton, Linen, Silk, Denim, Georgette ..."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Color(TimeStamped):
    name = models.CharField(max_length=60, unique=True)
    hex_code = models.CharField(
        max_length=7, default='#000000',
        help_text='Swatch colour, e.g. #E01E37',
    )

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Size(TimeStamped):
    """XS / S / M / L / XL, or free-length like '2.5 m' for fabric."""

    name = models.CharField(max_length=40, unique=True)
    ordering = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['ordering', 'name']

    def __str__(self):
        return self.name


class SizeChart(TimeStamped):
    """A reusable measurement chart attached to a category/product."""

    title = models.CharField(max_length=120)
    # Simple HTML table or structured notes; kept flexible for Phase 4 display.
    body = models.TextField(help_text='HTML or markdown table of measurements.')

    class Meta:
        ordering = ['title']

    def __str__(self):
        return self.title


class PatternChoices(models.TextChoices):
    SOLID = 'solid', 'Solid'
    PRINTED = 'printed', 'Printed'
    STRIPED = 'striped', 'Striped'
    CHECKED = 'checked', 'Checked'
    FLORAL = 'floral', 'Floral'
    EMBROIDERED = 'embroidered', 'Embroidered'
    OTHER = 'other', 'Other'


class Product(TimeStamped):
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name='products'
    )
    brand = models.ForeignKey(
        Brand, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='products',
    )
    fabric_type = models.ForeignKey(
        FabricType, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='products',
    )
    size_chart = models.ForeignKey(
        SizeChart, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='products',
    )

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    sku = models.CharField(max_length=40, unique=True, help_text='Base/style code')
    short_description = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)

    # Fabric attributes
    pattern = models.CharField(
        max_length=20, choices=PatternChoices.choices,
        default=PatternChoices.SOLID,
    )
    gsm = models.PositiveIntegerField(
        'GSM / weight', null=True, blank=True,
        help_text='Grams per square metre (fabric weight).',
    )
    care_instructions = models.TextField(blank=True)

    # Pricing (base; variants may override)
    price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
    )
    sale_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0'))],
    )

    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)

    # SEO
    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['is_active', 'is_featured']),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:220]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('storefront:product_detail', args=[self.slug])

    @property
    def current_price(self):
        return self.sale_price if self.sale_price else self.price

    @property
    def is_on_sale(self):
        return bool(self.sale_price and self.sale_price < self.price)

    @property
    def total_stock(self):
        return sum(v.stock for v in self.variants.all())

    @property
    def default_variant(self):
        """First in-stock (else first) active variant — for quick add from cards.
        Uses the prefetched variant cache, so no extra query in list views."""
        vs = [v for v in self.variants.all() if getattr(v, 'is_active', True)]
        for v in vs:
            if v.stock > 0:
                return v
        return vs[0] if vs else None

    @property
    def primary_image(self):
        img = self.images.filter(is_primary=True).first() or self.images.first()
        return img.image if img else None

    @property
    def avg_rating(self):
        approved = [r.rating for r in self.reviews.all() if r.is_approved]
        return round(sum(approved) / len(approved), 1) if approved else 0

    @property
    def review_count(self):
        return sum(1 for r in self.reviews.all() if r.is_approved)

    @property
    def rating_stars(self):
        """Rounded full-star count for simple display."""
        return range(int(round(self.avg_rating)))

    @property
    def available_colors(self):
        """Distinct colours across active variants (for swatch previews)."""
        seen, out = set(), []
        for v in self.variants.all():
            if v.is_active and v.color_id not in seen:
                seen.add(v.color_id)
                out.append(v.color)
        return out


class ProductImage(TimeStamped):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name='images'
    )
    color = models.ForeignKey(
        Color, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='images', help_text='Optional: image for a specific colour.',
    )
    image = models.ImageField(upload_to='products/')
    alt_text = models.CharField(max_length=160, blank=True)
    is_primary = models.BooleanField(default=False)
    ordering = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['ordering', 'id']

    def __str__(self):
        return f'Image for {self.product.name}'


class ProductVariant(TimeStamped):
    """A buyable unit: one Product in a specific Color + Size."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name='variants'
    )
    color = models.ForeignKey(
        Color, on_delete=models.PROTECT, related_name='variants'
    )
    size = models.ForeignKey(
        Size, on_delete=models.PROTECT, related_name='variants'
    )
    sku = models.CharField(max_length=60, unique=True)
    price_override = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0'))],
        help_text='Leave blank to use the product price.',
    )
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['product', 'color', 'size']
        unique_together = [('product', 'color', 'size')]

    def __str__(self):
        return f'{self.product.name} — {self.color} / {self.size}'

    @property
    def price(self):
        return self.price_override if self.price_override is not None else self.product.current_price

    @property
    def in_stock(self):
        return self.stock > 0


class Review(TimeStamped):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(
        'auth.User', on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(default=5)  # 1..5
    title = models.CharField(max_length=120, blank=True)
    body = models.TextField(blank=True)
    is_approved = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = [('product', 'user')]

    def __str__(self):
        return f'{self.rating}★ by {self.user} on {self.product}'

    @property
    def stars(self):
        return range(self.rating)

    @property
    def empty_stars(self):
        return range(5 - self.rating)
