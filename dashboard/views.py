"""Custom admin dashboard — Phase A0 (auth) + A1 (home KPIs)."""
import json
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import (
    authenticate, get_user_model, login, logout, update_session_auth_hash,
)
from django.db.models import Count, DecimalField, F, Q, Sum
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


# ================================================================ A2: Products
from django.db.models import Prefetch  # noqa: E402
from catalog.models import (  # noqa: E402
    Category, Color, ProductImage, ProductVariant, Size,
)
from .forms import ImageForm, ProductForm, VariantForm  # noqa: E402


@staff_required
def products_list(request):
    return render(request, 'dashboard/products.html', {
        'active': 'products',
        'page_title': 'Products',
        'categories': Category.objects.select_related('department').all(),
    })


@staff_required
def products_data(request):
    base = Product.objects.select_related('category').prefetch_related('variants', 'images')
    qs = base
    cat = request.GET.get('category', '').strip()
    active = request.GET.get('active', '').strip()
    if cat:
        qs = qs.filter(category_id=cat)
    if active == '1':
        qs = qs.filter(is_active=True)
    elif active == '0':
        qs = qs.filter(is_active=False)

    search = request.GET.get('search[value]', '').strip()
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(sku__icontains=search))

    records_total = base.count()
    records_filtered = qs.count()

    columns = [None, 'name', 'sku', 'category__name', 'price', None, None, None]
    try:
        col = int(request.GET.get('order[0][column]', 1))
    except (TypeError, ValueError):
        col = 1
    field = columns[col] if 0 <= col < len(columns) else None
    field = field or 'name'
    if request.GET.get('order[0][dir]', 'asc') == 'desc':
        field = '-' + field
    qs = qs.order_by(field, '-id')

    try:
        start = int(request.GET.get('start', 0))
        length = int(request.GET.get('length', 25))
    except (TypeError, ValueError):
        start, length = 0, 25
    page = qs[start:start + length if length >= 0 else None]

    data = []
    for p in page:
        img = p.primary_image
        data.append({
            'id': p.id,
            'thumb': img.url if img else '',
            'name': p.name,
            'sku': p.sku,
            'category': str(p.category.name),
            'price': str(p.current_price),
            'on_sale': p.is_on_sale,
            'stock': p.total_stock,
            'variants': p.variants.count(),
            'active': p.is_active,
            'featured': p.is_featured,
            'url': reverse('dashboard:product_edit', args=[p.id]),
        })
    return JsonResponse({
        'draw': int(request.GET.get('draw', 1)),
        'recordsTotal': records_total,
        'recordsFiltered': records_filtered,
        'data': data,
    })


@staff_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save()
            messages.success(request, f'Created “{product.name}”. Now add images and variants.')
            return redirect('dashboard:product_edit', pk=product.pk)
    else:
        form = ProductForm()
    return render(request, 'dashboard/product_form.html', {
        'active': 'products',
        'page_title': 'New product',
        'form': form,
        'creating': True,
    })


@staff_required
def product_edit(request, pk):
    product = get_object_or_404(
        Product.objects.prefetch_related('variants__color', 'variants__size', 'images__color'),
        pk=pk)

    if request.method == 'POST':
        action = request.POST.get('action', 'save')
        resp = _handle_product_action(request, product, action)
        if resp:
            return resp
        return redirect('dashboard:product_edit', pk=product.pk)

    form = ProductForm(instance=product)
    return render(request, 'dashboard/product_form.html', {
        'active': 'products',
        'page_title': product.name,
        'form': form,
        'product': product,
        'variant_form': VariantForm(),
        'image_form': ImageForm(),
        'variants': product.variants.all(),
        'images': product.images.all(),
        'creating': False,
    })


def _handle_product_action(request, product, action):
    """Dispatch the many POST actions on the edit page. Returns a response
    only when it must short-circuit (an invalid main form re-render)."""
    if action == 'save':
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, 'Product saved.')
        else:
            messages.error(request, 'Please fix the errors below.')
            return render(request, 'dashboard/product_form.html', {
                'active': 'products', 'page_title': product.name,
                'form': form, 'product': product,
                'variant_form': VariantForm(), 'image_form': ImageForm(),
                'variants': product.variants.all(), 'images': product.images.all(),
                'creating': False,
            })

    elif action == 'add_image':
        form = ImageForm(request.POST, request.FILES)
        if form.is_valid():
            img = form.save(commit=False)
            img.product = product
            if img.is_primary:
                product.images.update(is_primary=False)
            img.save()
            messages.success(request, 'Image added.')
        else:
            messages.error(request, 'Could not add image (choose a valid image file).')

    elif action == 'delete_image':
        ProductImage.objects.filter(pk=request.POST.get('image_id'), product=product).delete()
        messages.success(request, 'Image removed.')

    elif action == 'set_primary':
        iid = request.POST.get('image_id')
        if product.images.filter(pk=iid).exists():
            product.images.update(is_primary=False)
            product.images.filter(pk=iid).update(is_primary=True)
            messages.success(request, 'Primary image updated.')

    elif action == 'add_variant':
        form = VariantForm(request.POST)
        if form.is_valid():
            v = form.save(commit=False)
            v.product = product
            if product.variants.filter(color=v.color, size=v.size).exists():
                messages.error(request, 'That colour/size combination already exists.')
            else:
                v.save()
                messages.success(request, 'Variant added.')
        else:
            messages.error(request, 'Could not add variant: ' + '; '.join(
                f'{k}: {", ".join(e)}' for k, e in form.errors.items()))

    elif action == 'update_variant':
        v = get_object_or_404(ProductVariant, pk=request.POST.get('variant_id'), product=product)
        try:
            v.stock = int(request.POST.get('stock', v.stock) or 0)
        except ValueError:
            pass
        po = request.POST.get('price_override', '').strip()
        v.price_override = po or None
        v.is_active = request.POST.get('is_active') == 'on'
        v.save()
        messages.success(request, f'Variant {v.color}/{v.size} updated.')

    elif action == 'delete_variant':
        ProductVariant.objects.filter(pk=request.POST.get('variant_id'), product=product).delete()
        messages.success(request, 'Variant removed.')

    return None


@staff_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        name = product.name
        try:
            product.delete()
            messages.success(request, f'Deleted “{name}”.')
            return redirect('dashboard:products')
        except Exception as e:
            messages.error(request, f'Could not delete: {e}')
            return redirect('dashboard:product_edit', pk=pk)
    return redirect('dashboard:product_edit', pk=pk)


# ================================================================ A5: Coupons
from orders.models import Coupon  # noqa: E402
from .forms import CouponForm  # noqa: E402


@staff_required
def coupons_list(request):
    coupons = Coupon.objects.all().order_by('-id')
    now = timezone.now()
    rows = []
    for c in coupons:
        valid, _ = c.is_valid(c.min_spend, now)  # structural validity (ignores spend)
        expired = bool(c.valid_to and now > c.valid_to)
        maxed = bool(c.max_uses and c.used_count >= c.max_uses)
        rows.append({'c': c, 'live': c.active and not expired and not maxed,
                     'expired': expired, 'maxed': maxed})
    return render(request, 'dashboard/coupons.html', {
        'active': 'coupons', 'page_title': 'Coupons', 'rows': rows,
    })


@staff_required
def coupon_create(request):
    if request.method == 'POST':
        form = CouponForm(request.POST)
        if form.is_valid():
            c = form.save()
            messages.success(request, f'Coupon “{c.code}” created.')
            return redirect('dashboard:coupons')
    else:
        form = CouponForm(initial={'kind': Coupon.Kind.PERCENT, 'active': True})
    return render(request, 'dashboard/coupon_form.html', {
        'active': 'coupons', 'page_title': 'New coupon', 'form': form, 'creating': True,
    })


@staff_required
def coupon_edit(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    if request.method == 'POST':
        form = CouponForm(request.POST, instance=coupon)
        if form.is_valid():
            form.save()
            messages.success(request, 'Coupon updated.')
            return redirect('dashboard:coupons')
    else:
        form = CouponForm(instance=coupon)
    return render(request, 'dashboard/coupon_form.html', {
        'active': 'coupons', 'page_title': coupon.code, 'form': form,
        'coupon': coupon, 'creating': False,
    })


@staff_required
def coupon_delete(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    if request.method == 'POST':
        code = coupon.code
        coupon.delete()
        messages.success(request, f'Deleted coupon “{code}”.')
    return redirect('dashboard:coupons')


# ================================================================ A6: Reviews
@staff_required
def reviews_list(request):
    status = request.GET.get('status', '')
    qs = Review.objects.select_related('product', 'user').all()
    if status == 'approved':
        qs = qs.filter(is_approved=True)
    elif status == 'pending':
        qs = qs.filter(is_approved=False)
    return render(request, 'dashboard/reviews.html', {
        'active': 'reviews', 'page_title': 'Reviews', 'reviews': qs, 'status': status,
        'count_all': Review.objects.count(),
        'count_pending': Review.objects.filter(is_approved=False).count(),
    })


@staff_required
def review_action(request, pk):
    r = get_object_or_404(Review, pk=pk)
    if request.method == 'POST':
        a = request.POST.get('action')
        if a == 'approve':
            r.is_approved = True
            r.save(update_fields=['is_approved'])
            messages.success(request, 'Review approved.')
        elif a == 'unapprove':
            r.is_approved = False
            r.save(update_fields=['is_approved'])
            messages.success(request, 'Review hidden.')
        elif a == 'delete':
            r.delete()
            messages.success(request, 'Review deleted.')
    nxt = request.POST.get('next') or reverse('dashboard:reviews')
    return redirect(nxt)


# ================================================================ A6: Customers
@staff_required
def customers_list(request):
    User = get_user_model()
    search = request.GET.get('q', '').strip()
    qs = User.objects.filter(is_staff=False).annotate(
        order_count=Count('orders', distinct=True),
        spent=Coalesce(Sum('orders__total'), 0, output_field=DecimalField(max_digits=12, decimal_places=2)),
    ).order_by('-spent', '-date_joined')
    if search:
        qs = qs.filter(Q(username__icontains=search) | Q(email__icontains=search) |
                       Q(first_name__icontains=search) | Q(last_name__icontains=search))
    return render(request, 'dashboard/customers.html', {
        'active': 'customers', 'page_title': 'Customers', 'customers': qs[:300],
        'search': search, 'total': qs.count(),
    })


@staff_required
def customer_detail(request, pk):
    User = get_user_model()
    customer = get_object_or_404(User, pk=pk)
    orders = customer.orders.all().order_by('-created_at')
    spent = sum((o.total for o in orders if o.is_paid), 0) or 0
    return render(request, 'dashboard/customer_detail.html', {
        'active': 'customers', 'page_title': customer.get_full_name() or customer.username,
        'customer': customer, 'orders': orders,
        'order_count': orders.count(),
        'spent': spent,
        'reviews': Review.objects.filter(user=customer).select_related('product'),
    })


# ================================================================ A7: Settings
from django.contrib.auth.forms import SetPasswordForm  # noqa: E402
from .forms import AccountForm, StoreSettingForm  # noqa: E402
from .models import StoreSetting  # noqa: E402


@staff_required
def settings_page(request):
    User = get_user_model()
    setting = StoreSetting.load()
    store_form = StoreSettingForm(instance=setting)
    account_form = AccountForm(instance=request.user)
    password_form = SetPasswordForm(request.user)

    if request.method == 'POST':
        which = request.POST.get('form')
        if which == 'store':
            store_form = StoreSettingForm(request.POST, instance=setting)
            if store_form.is_valid():
                store_form.save()
                messages.success(request, 'Store settings saved.')
                return redirect('dashboard:settings')
        elif which == 'account':
            account_form = AccountForm(request.POST, instance=request.user)
            if account_form.is_valid():
                account_form.save()
                messages.success(request, 'Account updated.')
                return redirect('dashboard:settings')
        elif which == 'password':
            password_form = SetPasswordForm(request.user, request.POST)
            if password_form.is_valid():
                password_form.save()
                update_session_auth_hash(request, request.user)
                messages.success(request, 'Password changed.')
                return redirect('dashboard:settings')

    return render(request, 'dashboard/settings.html', {
        'active': 'settings', 'page_title': 'Settings',
        'store_form': store_form, 'account_form': account_form,
        'password_form': password_form,
        'staff': User.objects.filter(is_staff=True).order_by('-is_superuser', 'username'),
    })


# ================================================================ A8: Reports
import csv  # noqa: E402
from datetime import datetime  # noqa: E402
from django.http import HttpResponse  # noqa: E402


def _report_range(request):
    today = timezone.localdate()
    try:
        start = datetime.strptime(request.GET.get('from', ''), '%Y-%m-%d').date()
    except ValueError:
        start = today - timedelta(days=29)
    try:
        end = datetime.strptime(request.GET.get('to', ''), '%Y-%m-%d').date()
    except ValueError:
        end = today
    if end < start:
        start, end = end, start
    return start, end


@staff_required
def reports_page(request):
    start, end = _report_range(request)
    orders = Order.objects.filter(created_at__date__gte=start, created_at__date__lte=end)
    paid = orders.filter(is_paid=True)
    agg = orders.aggregate(
        revenue=Coalesce(Sum('total'), 0, output_field=DecimalField(max_digits=12, decimal_places=2)),
        count=Count('id'))
    units = OrderItem.objects.filter(order__in=orders).aggregate(u=Coalesce(Sum('quantity'), 0))['u']
    avg = (agg['revenue'] / agg['count']) if agg['count'] else 0

    # daily revenue series
    by_day = {r['d']: r['v'] for r in orders.annotate(d=TruncDate('created_at'))
              .values('d').annotate(v=Sum('total')).order_by('d')}
    labels, values, cur = [], [], start
    while cur <= end:
        labels.append(cur.strftime('%d %b'))
        values.append(float(by_day.get(cur, 0) or 0))
        cur += timedelta(days=1)

    status_rows = [(dict(OrderStatus.choices)[s['status']], s['n'], float(s['v'] or 0))
                   for s in orders.values('status').annotate(n=Count('id'), v=Sum('total')).order_by('-n')]
    top = (OrderItem.objects.filter(order__in=orders).values('product_name')
           .annotate(qty=Sum('quantity'),
                     rev=Sum(F('unit_price') * F('quantity'),
                             output_field=DecimalField(max_digits=12, decimal_places=2)))
           .order_by('-qty')[:10])

    return render(request, 'dashboard/reports.html', {
        'active': 'reports', 'page_title': 'Reports',
        'start': start, 'end': end,
        'revenue': agg['revenue'], 'order_count': agg['count'],
        'paid_count': paid.count(), 'units': units, 'avg': avg,
        'chart_labels': json.dumps(labels), 'chart_values': json.dumps(values),
        'status_rows': status_rows, 'top': top,
    })


@staff_required
def reports_export(request):
    start, end = _report_range(request)
    orders = Order.objects.filter(
        created_at__date__gte=start, created_at__date__lte=end).order_by('created_at')
    resp = HttpResponse(content_type='text/csv')
    resp['Content-Disposition'] = f'attachment; filename="felnagram-orders-{start}_{end}.csv"'
    w = csv.writer(resp)
    w.writerow(['Order', 'Date', 'Customer', 'Phone', 'District', 'Payment',
                'Paid', 'Status', 'Subtotal', 'Discount', 'Shipping', 'Total'])
    for o in orders:
        w.writerow([o.order_number, o.created_at.strftime('%Y-%m-%d %H:%M'),
                    o.full_name, o.phone, o.district or o.city,
                    o.get_payment_method_display(), 'Yes' if o.is_paid else 'No',
                    o.get_status_display(), o.subtotal, o.discount,
                    o.shipping_fee, o.total])
    return resp
