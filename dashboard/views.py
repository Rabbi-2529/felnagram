"""Custom admin dashboard — Phase A0 (auth) + A1 (home KPIs)."""
import json
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db.models import Count, DecimalField, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.shortcuts import redirect, render
from django.utils import timezone

from catalog.models import Product, ProductVariant, Review
from orders.models import Order, OrderItem, OrderStatus

from .decorators import staff_required

LOW_STOCK = 5


# ----------------------------------------------------------------- auth
def login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('dashboard:home')
    error = None
    email = ''
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=email, password=password)
        if user is not None and user.is_staff:
            login(request, user)
            nxt = request.POST.get('next') or request.GET.get('next')
            return redirect(nxt or 'dashboard:home')
        if user is not None and not user.is_staff:
            error = 'This account does not have admin access.'
        else:
            error = 'Invalid email or password.'
    return render(request, 'dashboard/login.html', {
        'error': error, 'email': email,
        'next': request.GET.get('next', ''),
    })


def logout_view(request):
    logout(request)
    return redirect('dashboard:login')


# ----------------------------------------------------------------- home
@staff_required
def home(request):
    now = timezone.now()
    today = timezone.localdate()
    month_start = today.replace(day=1)
    User = get_user_model()
    money = DecimalField(max_digits=12, decimal_places=2)

    paid = Order.objects.filter(is_paid=True)
    revenue_total = paid.aggregate(s=Coalesce(Sum('total'), Decimal('0'), output_field=money))['s']
    revenue_month = paid.filter(created_at__date__gte=month_start).aggregate(
        s=Coalesce(Sum('total'), Decimal('0'), output_field=money))['s']

    orders = Order.objects.all()
    status_counts = {row['status']: row['n'] for row in
                     orders.values('status').annotate(n=Count('id'))}
    status_rows = [(label, status_counts.get(value, 0), value)
                   for value, label in OrderStatus.choices]

    # 14-day sales series (paid orders) for the chart
    since = today - timedelta(days=13)
    by_day = {row['d']: row['s'] for row in
              paid.filter(created_at__date__gte=since)
                   .annotate(d=TruncDate('created_at'))
                   .values('d')
                   .annotate(s=Coalesce(Sum('total'), Decimal('0'), output_field=money))}
    series = []
    for i in range(14):
        d = since + timedelta(days=i)
        series.append({'label': d.strftime('%d %b'), 'value': float(by_day.get(d, 0))})

    # Best sellers (by quantity ordered)
    top = (OrderItem.objects.values('product_name')
           .annotate(qty=Sum('quantity'))
           .order_by('-qty')[:5])

    ctx = {
        'active': 'home',
        'page_title': 'Dashboard',
        'revenue_total': revenue_total,
        'revenue_month': revenue_month,
        'orders_total': orders.count(),
        'orders_today': orders.filter(created_at__date=today).count(),
        'orders_pending': status_counts.get(OrderStatus.PENDING, 0),
        'orders_unpaid': orders.filter(is_paid=False).count(),
        'status_rows': status_rows,
        'products_active': Product.objects.filter(is_active=True).count(),
        'low_stock': ProductVariant.objects.filter(stock__lte=LOW_STOCK).count(),
        'customers': User.objects.filter(is_staff=False).count(),
        'new_customers': User.objects.filter(
            is_staff=False, date_joined__gte=now - timedelta(days=30)).count(),
        'reviews_pending': Review.objects.filter(is_approved=False).count(),
        'recent_orders': orders.select_related('user').order_by('-created_at')[:8],
        'top_products': top,
        'chart_labels': json.dumps([s['label'] for s in series]),
        'chart_values': json.dumps([s['value'] for s in series]),
    }
    return render(request, 'dashboard/home.html', ctx)
