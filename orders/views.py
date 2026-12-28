"""Cart + checkout views (Phase 5)."""
import re

from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from catalog.models import ProductVariant

from . import emails
from .cart import Cart
from .models import (
    Order, OrderItem, OrderStatus, Payment, PaymentMethod, PaymentStatus,
)
from .payments import get_gateway


def _cart_json(cart):
    return {
        'ok': True,
        'count': len(cart),
        'subtotal': f'{cart.subtotal:.2f}',
        'discount': f'{cart.discount:.2f}',
        'shipping': f'{cart.shipping_fee:.2f}',
        'total': f'{cart.total:.2f}',
    }


def cart_add(request):
    """AJAX: add a variant (by colour+size of a product) to the cart."""
    if request.method != 'POST':
        return JsonResponse({'ok': False}, status=405)
    variant_id = request.POST.get('variant_id')
    quantity = int(request.POST.get('quantity', 1))
    variant = get_object_or_404(ProductVariant, id=variant_id, is_active=True)
    if variant.stock < quantity:
        return JsonResponse({'ok': False, 'error': 'Not enough stock.'}, status=400)

    cart = Cart(request)
    cart.add(variant.id, quantity)
    data = _cart_json(cart)
    data['message'] = f'Added {variant.product.name} ({variant.color}/{variant.size}).'
    return JsonResponse(data)


def cart_update(request):
    """AJAX: set the quantity of a line."""
    if request.method != 'POST':
        return JsonResponse({'ok': False}, status=405)
    variant_id = request.POST.get('variant_id')
    quantity = int(request.POST.get('quantity', 1))
    variant = get_object_or_404(ProductVariant, id=variant_id)
    if quantity > variant.stock:
        return JsonResponse({'ok': False, 'error': 'Not enough stock.',
                             'max': variant.stock}, status=400)
    cart = Cart(request)
    cart.set_quantity(variant.id, quantity)
    data = _cart_json(cart)
    # line total for the updated row
    data['line_total'] = f'{variant.price * max(quantity, 0):.2f}'
    return JsonResponse(data)


def cart_remove(request):
    if request.method != 'POST':
        return JsonResponse({'ok': False}, status=405)
    cart = Cart(request)
    cart.remove(request.POST.get('variant_id'))
    return JsonResponse(_cart_json(cart))


def cart_detail(request):
    return render(request, 'orders/cart.html', {'cart': Cart(request)})


def coupon_apply(request):
    if request.method != 'POST':
        return JsonResponse({'ok': False}, status=405)
    from .models import Coupon
    code = request.POST.get('code', '').strip()
    cart = Cart(request)
    coupon = Coupon.objects.filter(code__iexact=code).first()
    if not coupon:
        return JsonResponse({'ok': False, 'error': 'Invalid code.'}, status=400)
    ok, msg = coupon.is_valid(cart.subtotal)
    if not ok:
        return JsonResponse({'ok': False, 'error': msg}, status=400)
    cart.apply_coupon(coupon.code)
    data = _cart_json(cart)
    data['discount'] = f'{cart.discount:.2f}'
    data['code'] = coupon.code
    return JsonResponse(data)


def coupon_remove(request):
    cart = Cart(request)
    cart.clear_coupon()
    data = _cart_json(cart)
    data['discount'] = '0.00'
    return JsonResponse(data)


def checkout(request):
    cart = Cart(request)
    if len(cart) == 0:
        messages.info(request, 'Your cart is empty.')
        return redirect('storefront:product_list')

    # Prefill from the user's default address if signed in
    initial = {}
    if request.user.is_authenticated:
        addr = request.user.addresses.filter(is_default=True).first() \
            or request.user.addresses.first()
        initial['email'] = request.user.email
        if addr:
            initial.update({
                'full_name': addr.full_name, 'phone': addr.phone,
                'shipping_address': addr.one_line, 'city': addr.city,
            })

    if request.method == 'POST':
        district = request.POST.get('district', '').strip()
        thana = request.POST.get('thana', '').strip()
        phone = request.POST.get('phone', '').strip()

        # Server-side validation (the HTML pattern can be bypassed).
        if not re.match(r'^(\+?880|0)1[3-9]\d{8}$', phone):
            messages.error(request, 'Please enter a valid Bangladeshi mobile number (e.g. 01712345678).')
            initial = {k: request.POST.get(k, '') for k in
                       ('full_name', 'email', 'phone', 'shipping_address')}
            initial['district'] = district
            initial['thana'] = thana
            return render(request, 'orders/checkout.html', {
                'cart': cart, 'initial': initial,
                'payment_methods': PaymentMethod.choices,
            })

        with transaction.atomic():
            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                full_name=request.POST.get('full_name', '').strip(),
                email=request.POST.get('email', '').strip(),
                phone=phone,
                shipping_address=request.POST.get('shipping_address', '').strip(),
                district=district,
                thana=thana,
                city=request.POST.get('city', '').strip() or district,
                payment_method=request.POST.get('payment_method', PaymentMethod.COD),
                note=request.POST.get('note', '').strip(),
                shipping_fee=cart.shipping_fee,
                discount=cart.discount,
                coupon_code=cart.coupon_code or '',
            )
            # Count the coupon use.
            applied = cart.coupon
            if applied and cart.discount > 0:
                type(applied).objects.filter(pk=applied.pk).update(
                    used_count=applied.used_count + 1)
            # Snapshot each line + decrement stock
            for row in cart:
                v = row['variant']
                OrderItem.objects.create(
                    order=order, variant=v,
                    product_name=v.product.name, sku=v.sku,
                    color=v.color.name, size=v.size.name,
                    unit_price=row['unit_price'], quantity=row['quantity'],
                )
                ProductVariant.objects.filter(pk=v.pk).update(
                    stock=max(v.stock - row['quantity'], 0))
            order.recalc()

        cart.clear()

        # Online payment -> hand off to the (sandbox) gateway before confirming.
        if order.payment_method == PaymentMethod.ONLINE:
            gateway = get_gateway()
            pay_url = gateway.initiate(order, request)
            return redirect(pay_url)

        # Cash on delivery -> confirm immediately.
        emails.send_order_placed(order)
        messages.success(request, f'Order {order.order_number} placed!')
        return redirect('orders:complete', order_number=order.order_number)

    return render(request, 'orders/checkout.html', {
        'cart': cart, 'initial': initial,
        'payment_methods': PaymentMethod.choices,
    })


def order_complete(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    # Only the owner (or an anonymous session that just placed it) may view.
    if order.user and order.user != request.user:
        if not request.user.is_staff:
            return redirect('storefront:home')
    return render(request, 'orders/complete.html', {'order': order})


# ---------------------------------------------------------------- payments
def pay_sandbox(request, txn):
    """Fake hosted gateway page — a real provider hosts this themselves."""
    payment = get_object_or_404(
        Payment.objects.select_related('order'), transaction_id=txn)
    return render(request, 'orders/pay_sandbox.html', {'payment': payment})


def payment_callback(request, txn):
    """Gateway returns the customer here (success or cancel)."""
    result = request.GET.get('result')
    gateway = get_gateway()
    payment = gateway.mark(txn, success=(result == 'success'))
    order = payment.order

    if payment.status == PaymentStatus.SUCCESS:
        order.is_paid = True
        order.paid_at = timezone.now()
        order.status = OrderStatus.CONFIRMED
        order.save(update_fields=['is_paid', 'paid_at', 'status'])
        emails.send_order_placed(order)
        messages.success(request, f'Payment received — order {order.order_number} confirmed!')
        return redirect('orders:complete', order_number=order.order_number)

    messages.error(request, 'Payment was cancelled or failed. Your order is unpaid.')
    return redirect('orders:complete', order_number=order.order_number)


def invoice(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if order.user and order.user != request.user and not request.user.is_staff:
        return redirect('storefront:home')
    return render(request, 'orders/invoice.html', {'order': order})
