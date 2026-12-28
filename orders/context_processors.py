from .cart import Cart


def cart(request):
    """Expose cart item-count + subtotal to every template (header badge)."""
    c = Cart(request)
    return {'cart_count': len(c), 'cart_subtotal': c.subtotal}
