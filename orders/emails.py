"""Transactional order emails (Phase 7). Dev backend prints to the console."""
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string


def _recipient(order):
    email = order.email or (order.user.email if order.user else '')
    return [email] if email else []


def send_order_placed(order):
    to = _recipient(order)
    if not to:
        return
    body = render_to_string('orders/email/order_placed.txt', {'order': order})
    send_mail(
        subject=f'felnagram — order {order.order_number} received',
        message=body, from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=to, fail_silently=True,
    )


def send_status_update(order):
    to = _recipient(order)
    if not to:
        return
    body = render_to_string('orders/email/status_update.txt', {'order': order})
    send_mail(
        subject=f'felnagram — order {order.order_number} is now {order.get_status_display()}',
        message=body, from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=to, fail_silently=True,
    )
