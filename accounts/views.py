"""Accounts & customer area (Phase 6)."""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import Product
from orders.models import Order

from .forms import AddressForm, ProfileForm, RegisterForm
from .models import Address, Profile, WishlistItem


def register(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Welcome to felnagram!')
        return redirect('accounts:dashboard')
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def dashboard(request):
    orders = Order.objects.filter(user=request.user)
    context = {
        'order_count': orders.count(),
        'recent_orders': orders[:5],
        'address_count': request.user.addresses.count(),
        'wishlist_count': request.user.wishlist.count(),
    }
    return render(request, 'accounts/dashboard.html', context)


@login_required
def order_history(request):
    return render(request, 'accounts/orders.html')


@login_required
def order_history_data(request):
    """Server-side DataTables feed of the signed-in user's orders."""
    draw = int(request.GET.get('draw', 1))
    start = int(request.GET.get('start', 0))
    length = int(request.GET.get('length', 10))
    search = request.GET.get('search[value]', '').strip()

    base = Order.objects.filter(user=request.user)
    total = base.count()
    qs = base
    if search:
        qs = qs.filter(order_number__icontains=search)
    filtered = qs.count()

    page = qs[start:start + length]
    data = [{
        'order_number': o.order_number,
        'date': o.created_at.strftime('%d %b %Y'),
        'items': o.item_count,
        'total': f'{o.total:.2f}',
        'status': o.get_status_display(),
        'status_key': o.status,
        'url': f'/order/{o.order_number}/',
    } for o in page]

    return JsonResponse({'draw': draw, 'recordsTotal': total,
                         'recordsFiltered': filtered, 'data': data})


# ------------------------------------------------------------------ wishlist
@login_required
def wishlist(request):
    items = request.user.wishlist.select_related('product', 'product__category') \
        .prefetch_related('product__images', 'product__variants__color')
    products = [i.product for i in items]
    return render(request, 'accounts/wishlist.html', {'products': products})


@login_required
def wishlist_toggle(request):
    if request.method != 'POST':
        return JsonResponse({'ok': False}, status=405)
    product = get_object_or_404(Product, id=request.POST.get('product_id'))
    item, created = WishlistItem.objects.get_or_create(
        user=request.user, product=product)
    if not created:
        item.delete()
    return JsonResponse({'ok': True, 'added': created,
                         'count': request.user.wishlist.count()})


# ------------------------------------------------------------------ addresses
@login_required
def addresses(request):
    return render(request, 'accounts/addresses.html',
                  {'addresses': request.user.addresses.all()})


@login_required
def address_form(request, pk=None):
    instance = get_object_or_404(Address, pk=pk, user=request.user) if pk else None
    form = AddressForm(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        addr = form.save(commit=False)
        addr.user = request.user
        addr.save()
        messages.success(request, 'Address saved.')
        return redirect('accounts:addresses')
    return render(request, 'accounts/address_form.html',
                  {'form': form, 'editing': instance is not None})


@login_required
def address_delete(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == 'POST':
        addr.delete()
        messages.success(request, 'Address removed.')
    return redirect('accounts:addresses')


# ------------------------------------------------------------------ profile
@login_required
def profile_edit(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profile updated.')
        return redirect('accounts:dashboard')
    # Select2 options for country / city
    countries = ['Bangladesh', 'India', 'Pakistan', 'Nepal', 'Sri Lanka',
                 'United States', 'United Kingdom', 'Canada', 'Australia']
    cities = ['Dhaka', 'Chattogram', 'Sylhet', 'Rajshahi', 'Khulna', 'Barishal',
              'Rangpur', 'Mymensingh', 'Comilla', 'Narayanganj', 'Gazipur']
    return render(request, 'accounts/profile.html',
                  {'form': form, 'countries': countries, 'cities': cities})
