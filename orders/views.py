"""Cart + checkout views (Phase 5)."""
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import ProductVariant

from .cart import Cart
from .models import Order, OrderItem, PaymentMethod


def _cart_json(cart):
    return {
        'ok': True,
        'count': len(cart),
        'subtotal': f'{cart.subtotal:.2f}',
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
        with transaction.atomic():
            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                full_name=request.POST.get('full_name', '').strip(),
                email=request.POST.get('email', '').strip(),
                phone=request.POST.get('phone', '').strip(),
                shipping_address=request.POST.get('shipping_address', '').strip(),
                city=request.POST.get('city', '').strip(),
                payment_method=request.POST.get('payment_method', PaymentMethod.COD),
                note=request.POST.get('note', '').strip(),
                shipping_fee=cart.shipping_fee,
            )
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
