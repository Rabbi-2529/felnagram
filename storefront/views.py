"""Storefront views — Phase 3 catalog + Phase 4 product detail.

- home            : hero + featured + new arrivals + shop-by-department
- product_list    : filterable/sortable grid (department, category, fabric,
                    colour, size, price) with Select2-driven filters
- live_search     : JSON endpoint for the Select2 AJAX search box
- product_detail  : full product page (gallery, colour/size picker, size chart)
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Max, Min, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import (
    Category, Color, Department, FabricType, Product, Review, Size,
)


def _active_products():
    return (
        Product.objects.filter(is_active=True)
        .select_related('category', 'category__department', 'brand', 'fabric_type')
        .prefetch_related('images', 'variants__color', 'variants__size')
    )


def home(request):
    products = _active_products()
    context = {
        'featured': products.filter(is_featured=True)[:8],
        'new_arrivals': products.order_by('-created_at')[:8],
        'departments': Department.objects.filter(is_active=True)
                                 .prefetch_related('categories'),
    }
    return render(request, 'storefront/home.html', context)


def terms(request):
    return render(request, 'storefront/page_terms.html')


def privacy(request):
    return render(request, 'storefront/page_privacy.html')


def track_order(request):
    """Guest invoice/order lookup by order number (from the footer box)."""
    from orders.models import Order
    q = request.GET.get('q', '').strip()
    order = None
    searched = bool(q)
    if q:
        order = (Order.objects.filter(order_number__iexact=q)
                 .prefetch_related('items').first())
    return render(request, 'storefront/track.html',
                  {'q': q, 'order': order, 'searched': searched})


def product_list(request):
    qs = _active_products()

    # --- Filters (all optional, driven by Select2 widgets) ---
    department = request.GET.get('department')
    category = request.GET.get('category')
    fabric = request.GET.get('fabric')
    color = request.GET.get('color')
    size = request.GET.get('size')
    pattern = request.GET.get('pattern')
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    q = request.GET.get('q', '').strip()
    sort = request.GET.get('sort', 'newest')

    if department:
        qs = qs.filter(category__department__slug=department)
    if category:
        qs = qs.filter(category__slug=category)
    if fabric:
        qs = qs.filter(fabric_type__slug=fabric)
    if color:
        qs = qs.filter(variants__color__name=color).distinct()
    if size:
        qs = qs.filter(variants__size__name=size).distinct()
    if pattern:
        qs = qs.filter(pattern=pattern)
    if min_price:
        qs = qs.filter(price__gte=min_price)
    if max_price:
        qs = qs.filter(price__lte=max_price)
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(short_description__icontains=q)
            | Q(category__name__icontains=q)
            | Q(fabric_type__name__icontains=q)
        )

    sort_map = {
        'newest': '-created_at',
        'price_low': 'price',
        'price_high': '-price',
        'name': 'name',
    }
    qs = qs.order_by(sort_map.get(sort, '-created_at'))

    price_range = Product.objects.filter(is_active=True).aggregate(
        lo=Min('price'), hi=Max('price'))

    context = {
        'products': qs,
        'departments': Department.objects.filter(is_active=True),
        'categories': Category.objects.filter(is_active=True)
                               .select_related('department'),
        'fabrics': FabricType.objects.all(),
        'colors': Color.objects.all(),
        'sizes': Size.objects.all(),
        'selected': {
            'department': department, 'category': category, 'fabric': fabric,
            'color': color, 'size': size, 'pattern': pattern,
            'min_price': min_price, 'max_price': max_price, 'q': q, 'sort': sort,
        },
        'price_range': price_range,
        'result_count': qs.count(),
    }
    return render(request, 'storefront/product_list.html', context)


def live_search(request):
    """Select2 AJAX feed for the header search box."""
    term = request.GET.get('q', '').strip()
    results = []
    if term:
        matches = (
            Product.objects.filter(is_active=True)
            .filter(Q(name__icontains=term) | Q(category__name__icontains=term)
                    | Q(fabric_type__name__icontains=term))
            .select_related('category')[:10]
        )
        for p in matches:
            img = p.primary_image
            results.append({
                'id': p.slug,
                'text': p.name,
                'category': str(p.category),
                'price': f'{p.current_price:.2f}',
                'image': img.url if img else '',
                'url': p.get_absolute_url(),
            })
    return JsonResponse({'results': results})


def product_detail(request, slug):
    product = get_object_or_404(_active_products(), slug=slug)

    variants = product.variants.filter(is_active=True).select_related('color', 'size')
    # Group stock so the template can enable/disable size chips per colour.
    colors, sizes, stock_map, variant_map = [], [], {}, {}
    seen_c, seen_s = set(), set()
    for v in variants:
        if v.color_id not in seen_c:
            seen_c.add(v.color_id)
            colors.append(v.color)
        if v.size_id not in seen_s:
            seen_s.add(v.size_id)
            sizes.append(v.size)
        stock_map[f'{v.color_id}-{v.size_id}'] = v.stock
        variant_map[f'{v.color_id}-{v.size_id}'] = v.id

    related = (
        _active_products()
        .filter(category=product.category)
        .exclude(pk=product.pk)[:4]
    )

    context = {
        'product': product,
        'images': product.images.all(),
        'colors': colors,
        'sizes': sorted(sizes, key=lambda s: s.ordering),
        'stock_map': stock_map,
        'variant_map': variant_map,
        'variants': variants,
        'related': related,
        'in_wishlist': (request.user.is_authenticated and
                        request.user.wishlist.filter(product=product).exists()),
        'reviews': product.reviews.filter(is_approved=True).select_related('user'),
        'user_review': (product.reviews.filter(user=request.user).first()
                        if request.user.is_authenticated else None),
    }
    return render(request, 'storefront/product_detail.html', context)


@login_required
def add_review(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    if request.method == 'POST':
        rating = max(1, min(5, int(request.POST.get('rating', 5))))
        Review.objects.update_or_create(
            product=product, user=request.user,
            defaults={
                'rating': rating,
                'title': request.POST.get('title', '').strip()[:120],
                'body': request.POST.get('body', '').strip(),
            },
        )
        messages.success(request, 'Thanks for your review!')
    return redirect(product.get_absolute_url() + '#reviews')
