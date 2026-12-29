"""Custom admin dashboard — Phase A0 (auth) + A1 (home KPIs)."""
import json
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db.models import Count, DecimalField, Q, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from catalog.models import Product, ProductVariant, Review
from orders.models import (
    Order, OrderItem, OrderStatus, PaymentMethod,
)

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


# ================================================================ A3: Orders
@staff_required
def orders_list(request):
    return render(request, 'dashboard/orders.html', {
        'active': 'orders',
        'page_title': 'Orders',
        'status_choices': OrderStatus.choices,
        'payment_choices': PaymentMethod.choices,
    })


@staff_required
def orders_data(request):
    """Server-side DataTables feed for the orders table."""
    base = Order.objects.all()
    qs = base
    status = request.GET.get('status', '').strip()
    payment = request.GET.get('payment', '').strip()
    if status:
        qs = qs.filter(status=status)
    if payment:
        qs = qs.filter(payment_method=payment)

    search = request.GET.get('search[value]', '').strip()
    if search:
        qs = qs.filter(
            Q(order_number__icontains=search) |
            Q(full_name__icontains=search) |
            Q(phone__icontains=search) |
            Q(district__icontains=search))

    records_total = base.count()
    records_filtered = qs.count()

    columns = ['order_number', 'created_at', 'full_name', None,
               'total', 'payment_method', 'status', None]
    try:
        col = int(request.GET.get('order[0][column]', 1))
    except (TypeError, ValueError):
        col = 1
    field = columns[col] if 0 <= col < len(columns) else None
    field = field or 'created_at'
    if request.GET.get('order[0][dir]', 'desc') == 'desc':
        field = '-' + field
    qs = qs.order_by(field, '-id')

    try:
        start = int(request.GET.get('start', 0))
        length = int(request.GET.get('length', 25))
    except (TypeError, ValueError):
        start, length = 0, 25
    if length < 0:
        length = records_filtered
    page = qs[start:start + length]

    data = []
    for o in page:
        data.append({
            'order_number': o.order_number,
            'created': o.created_at.strftime('%d %b %Y, %H:%M'),
            'name': o.full_name,
            'phone': o.phone,
            'location': (f'{o.thana}, {o.district}' if o.district else o.city) or '—',
            'total': str(o.total),
            'payment': o.get_payment_method_display(),
            'paid': o.is_paid,
            'status': o.status,
            'status_label': o.get_status_display(),
            'url': reverse('dashboard:order_detail', args=[o.order_number]),
        })
    return JsonResponse({
        'draw': int(request.GET.get('draw', 1)),
        'recordsTotal': records_total,
        'recordsFiltered': records_filtered,
        'data': data,
    })


@staff_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items', 'payments'),
        order_number=order_number)
    shipment = getattr(order, 'shipment', None)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'status':
            new = request.POST.get('status')
            valid = dict(OrderStatus.choices)
            if new in valid and new != order.status:
                order.status = new
                order.save(update_fields=['status', 'updated_at'])
                messages.success(request, f'Status updated to “{valid[new]}”. Customer notified.')
            else:
                messages.info(request, 'No status change.')
        elif action == 'mark_paid':
            if not order.is_paid:
                order.is_paid = True
                order.paid_at = timezone.now()
                order.save(update_fields=['is_paid', 'paid_at', 'updated_at'])
                messages.success(request, 'Order marked as paid.')
        elif action == 'mark_unpaid':
            if order.is_paid:
                order.is_paid = False
                order.paid_at = None
                order.save(update_fields=['is_paid', 'paid_at', 'updated_at'])
                messages.success(request, 'Order marked as unpaid.')
        elif action == 'note':
            order.admin_note = request.POST.get('admin_note', '').strip()
            order.save(update_fields=['admin_note', 'updated_at'])
            messages.success(request, 'Internal note saved.')
        return redirect('dashboard:order_detail', order_number=order.order_number)

    return render(request, 'dashboard/order_detail.html', {
        'active': 'orders',
        'page_title': f'Order {order.order_number}',
        'order': order,
        'items': order.items.all(),
        'shipment': shipment,
        'status_choices': OrderStatus.choices,
        'couriers': courier_options(),
    })


# ================================================================ A4: Couriers
from orders.models import Courier, Shipment, ShipmentStatus  # noqa: E402
from .couriers import CourierError, courier_options, get_courier  # noqa: E402


@staff_required
def order_send_courier(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if request.method != 'POST':
        return redirect('dashboard:order_detail', order_number=order_number)
    if hasattr(order, 'shipment'):
        messages.info(request, 'This order already has a shipment.')
        return redirect('dashboard:order_detail', order_number=order_number)

    courier_key = request.POST.get('courier', Courier.MANUAL)
    note = request.POST.get('courier_note', '').strip()
    cod = order.total if not order.is_paid else 0

    if courier_key == Courier.MANUAL:
        Shipment.objects.create(
            order=order, courier=Courier.MANUAL,
            tracking_code=request.POST.get('tracking_code', '').strip(),
            status=ShipmentStatus.PENDING, cod_amount=cod, note=note)
        _advance_to_shipped(order)
        messages.success(request, 'Recorded shipment (manual courier).')
        return redirect('dashboard:order_detail', order_number=order_number)

    courier = get_courier(courier_key)
    if not courier.is_configured():
        messages.error(request, f'{courier.label} is not configured. Add its API keys first.')
        return redirect('dashboard:order_detail', order_number=order_number)
    try:
        res = courier.create_consignment(order, note=note)
    except CourierError as e:
        messages.error(request, str(e))
        return redirect('dashboard:order_detail', order_number=order_number)

    Shipment.objects.create(
        order=order, courier=courier_key,
        consignment_id=res['consignment_id'], tracking_code=res['tracking_code'],
        tracking_url=res.get('tracking_url', ''), status=res['status'],
        cod_amount=res.get('cod', cod), note=note, raw_response=res['raw'])
    _advance_to_shipped(order)
    messages.success(request, f'Sent to {courier.label}. Tracking: {res["tracking_code"] or res["consignment_id"]}')
    return redirect('dashboard:order_detail', order_number=order_number)


@staff_required
def shipment_refresh(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    sh = getattr(order, 'shipment', None)
    if not sh:
        messages.info(request, 'No shipment to refresh.')
        return redirect('dashboard:order_detail', order_number=order_number)
    if sh.courier == Courier.MANUAL or not sh.consignment_id:
        messages.info(request, 'Manual shipments have no automatic status.')
        return redirect('dashboard:order_detail', order_number=order_number)
    try:
        status, raw = get_courier(sh.courier).fetch_status(sh)
    except CourierError as e:
        messages.error(request, str(e))
        return redirect('dashboard:order_detail', order_number=order_number)
    sh.status = status
    sh.raw_response = raw
    sh.save(update_fields=['status', 'raw_response', 'updated_at'])
    if status == ShipmentStatus.DELIVERED and order.status != OrderStatus.DELIVERED:
        order.status = OrderStatus.DELIVERED
        order.save(update_fields=['status', 'updated_at'])
    messages.success(request, f'Delivery status: {sh.get_status_display()}')
    return redirect('dashboard:order_detail', order_number=order_number)


def _advance_to_shipped(order):
    if order.status in (OrderStatus.PENDING, OrderStatus.CONFIRMED, OrderStatus.PROCESSING):
        order.status = OrderStatus.SHIPPED
        order.save(update_fields=['status', 'updated_at'])


@staff_required
def couriers_page(request):
    shipments = Shipment.objects.select_related('order').all()[:60]
    return render(request, 'dashboard/couriers.html', {
        'active': 'couriers',
        'page_title': 'Couriers',
        'providers': courier_options(),
        'shipments': shipments,
        'total_shipments': Shipment.objects.count(),
    })
