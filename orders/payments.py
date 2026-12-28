"""Pluggable payment gateway (Phase 7).

A sandbox gateway simulates a real redirect-based provider (e.g. SSLCommerz /
bKash) without credentials: initiate() creates a Payment and returns a URL to a
fake gateway page; the user "pays" or "cancels" there, and the callback marks the
Payment + Order. Swap SandboxGateway for a real provider by implementing the same
two methods and returning the provider's hosted checkout URL from initiate().
"""
import uuid

from django.urls import reverse

from .models import Payment, PaymentStatus


class SandboxGateway:
    name = 'sandbox'

    def initiate(self, order, request):
        txn = 'TXN' + uuid.uuid4().hex[:16].upper()
        Payment.objects.create(
            order=order, gateway=self.name, amount=order.total,
            transaction_id=txn, status=PaymentStatus.INITIATED,
        )
        # In a real gateway this would be the provider's hosted page URL.
        return request.build_absolute_uri(
            reverse('orders:pay_sandbox', args=[txn]))

    def mark(self, txn, success):
        payment = Payment.objects.select_related('order').get(transaction_id=txn)
        payment.status = PaymentStatus.SUCCESS if success else PaymentStatus.FAILED
        payment.raw_response = f'sandbox: {"paid" if success else "declined"}'
        payment.save(update_fields=['status', 'raw_response', 'updated_at'])
        return payment


def get_gateway(name='sandbox'):
    return SandboxGateway()
