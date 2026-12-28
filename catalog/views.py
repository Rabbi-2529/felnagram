"""Catalog views.

`products_manager` + `products_datatable` form the Phase 2 admin product list
using DataTables **server-side processing**: the browser requests only the page
it needs, and the server does the search / sort / paginate in the database.
"""
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.shortcuts import render

from .models import Product


@staff_member_required
def products_manager(request):
    """Branded admin page that hosts the server-side DataTable."""
    return render(request, 'catalog/admin_products.html')


@staff_member_required
def products_datatable(request):
    """JSON endpoint consumed by DataTables (server-side mode)."""
    draw = int(request.GET.get('draw', 1))
    start = int(request.GET.get('start', 0))
    length = int(request.GET.get('length', 25))
    search_value = request.GET.get('search[value]', '').strip()

    # Column ordering from DataTables
    order_col_idx = request.GET.get('order[0][column]', '0')
    order_dir = request.GET.get('order[0][dir]', 'asc')
    columns = ['name', 'sku', 'category__name', 'brand__name', 'price', 'is_active']
    try:
        order_field = columns[int(order_col_idx)]
    except (ValueError, IndexError):
        order_field = 'name'
    if order_dir == 'desc':
        order_field = '-' + order_field

    base_qs = Product.objects.select_related('category', 'category__department', 'brand')
    total = base_qs.count()

    qs = base_qs
    if search_value:
        qs = qs.filter(
            Q(name__icontains=search_value)
            | Q(sku__icontains=search_value)
            | Q(category__name__icontains=search_value)
            | Q(brand__name__icontains=search_value)
        )
    filtered = qs.count()

    qs = qs.annotate(stock_total=Sum('variants__stock')).order_by(order_field)
    page = qs[start:start + length]

    data = []
    for p in page:
        data.append({
            'id': p.id,
            'name': p.name,
            'sku': p.sku,
            'category': str(p.category),
            'brand': p.brand.name if p.brand else '—',
            'price': f'{p.current_price:.2f}',
            'stock': p.stock_total or 0,
            'is_active': p.is_active,
            'edit_url': f'/admin/catalog/product/{p.id}/change/',
        })

    return JsonResponse({
        'draw': draw,
        'recordsTotal': total,
        'recordsFiltered': filtered,
        'data': data,
    })
