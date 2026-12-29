"""Courier adapters (Phase A4).

A small provider-agnostic layer so orders can be handed to a courier and have
their delivery status pulled back. Steadfast is implemented against its public
API; "manual" lets staff record a tracking number by hand. More providers
(Pathao, RedX) can be added by subclassing BaseCourier.

Uses urllib (stdlib) so no extra dependency is needed on the host.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings

from orders.models import Courier, ShipmentStatus


class CourierError(Exception):
    pass


class BaseCourier:
    key = Courier.MANUAL
    label = 'Manual / Other'

    def is_configured(self):
        return True

    def create_consignment(self, order, note=''):
        raise NotImplementedError

    def fetch_status(self, shipment):
        raise NotImplementedError


class ManualCourier(BaseCourier):
    key = Courier.MANUAL
    label = 'Manual / Other'
    # Handled directly in the view (staff types the tracking number).


class SteadfastCourier(BaseCourier):
    key = Courier.STEADFAST
    label = 'Steadfast'

    # Steadfast delivery_status -> our ShipmentStatus
    STATUS_MAP = {
        'pending': ShipmentStatus.PENDING,
        'in_review': ShipmentStatus.IN_REVIEW,
        'hold': ShipmentStatus.IN_REVIEW,
        'delivered_approval_pending': ShipmentStatus.IN_TRANSIT,
        'partial_delivered_approval_pending': ShipmentStatus.IN_TRANSIT,
        'cancelled_approval_pending': ShipmentStatus.IN_TRANSIT,
        'unknown_approval_pending': ShipmentStatus.IN_TRANSIT,
        'delivered': ShipmentStatus.DELIVERED,
        'partial_delivered': ShipmentStatus.PARTIAL,
        'cancelled': ShipmentStatus.CANCELLED,
        'unknown': ShipmentStatus.UNKNOWN,
    }

    def __init__(self):
        self.api_key = getattr(settings, 'STEADFAST_API_KEY', '')
        self.secret = getattr(settings, 'STEADFAST_SECRET_KEY', '')
        self.base = getattr(settings, 'STEADFAST_BASE_URL',
                            'https://portal.packzy.com/api/v1').rstrip('/')

    def is_configured(self):
        return bool(self.api_key and self.secret)

    def _request(self, method, path, body=None):
        url = f'{self.base}/{path.lstrip("/")}'
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            'Api-Key': self.api_key, 'Secret-Key': self.secret,
            'Content-Type': 'application/json', 'Accept': 'application/json',
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode() or '{}')
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors='ignore')
            raise CourierError(f'Steadfast HTTP {e.code}: {detail[:300]}')
        except urllib.error.URLError as e:
            raise CourierError(f'Steadfast unreachable: {e.reason}')
        except json.JSONDecodeError:
            raise CourierError('Steadfast returned an unexpected response.')

    def map_status(self, raw_status):
        return self.STATUS_MAP.get((raw_status or '').lower(), ShipmentStatus.PENDING)

    def create_consignment(self, order, note=''):
        address = ', '.join(p for p in [order.shipping_address, order.thana,
                                        order.district] if p)
        cod = float(order.total) if not order.is_paid else 0.0
        payload = {
            'invoice': order.order_number,
            'recipient_name': order.full_name,
            'recipient_phone': order.phone,
            'recipient_address': address,
            'cod_amount': cod,
            'note': note or '',
        }
        data = self._request('POST', 'create_order', payload)
        c = data.get('consignment') or {}
        if not c:
            raise CourierError(data.get('message') or 'Steadfast did not return a consignment.')
        return {
            'consignment_id': str(c.get('consignment_id', '')),
            'tracking_code': c.get('tracking_code', ''),
            'tracking_url': '',
            'status': self.map_status(c.get('status', 'pending')),
            'cod': cod,
            'raw': json.dumps(data),
        }

    def fetch_status(self, shipment):
        data = self._request('GET', f'status_by_cid/{shipment.consignment_id}')
        return self.map_status(data.get('delivery_status', '')), json.dumps(data)


_REGISTRY = {c.key: c for c in (ManualCourier, SteadfastCourier)}


def get_courier(key):
    cls = _REGISTRY.get(key, ManualCourier)
    return cls()


def courier_options():
    """[(value, label, configured)] for every known provider."""
    out = []
    for value, label in Courier.choices:
        inst = get_courier(value)
        out.append({'value': value, 'label': label,
                    'configured': inst.is_configured()})
    return out
