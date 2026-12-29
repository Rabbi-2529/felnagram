"""Dashboard forms — Phase A2 (products) + A5 (coupons)."""
from django import forms

from catalog.models import Product, ProductImage, ProductVariant
from orders.models import Coupon


_TEXT = {'class': 'f-in'}
_AREA = {'class': 'f-in', 'rows': 4}
_SEL = {'class': 'f-in'}
_CHK = {'class': 'f-chk'}


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            'name', 'sku', 'category', 'brand', 'fabric_type',
            'short_description', 'description',
            'pattern', 'gsm', 'care_instructions',
            'price', 'sale_price',
            'is_active', 'is_featured',
            'meta_title', 'meta_description',
        ]
        widgets = {
            'name': forms.TextInput(attrs=_TEXT),
            'sku': forms.TextInput(attrs=_TEXT),
            'category': forms.Select(attrs=_SEL),
            'brand': forms.Select(attrs=_SEL),
            'fabric_type': forms.Select(attrs=_SEL),
            'short_description': forms.TextInput(attrs=_TEXT),
            'description': forms.Textarea(attrs=_AREA),
            'pattern': forms.Select(attrs=_SEL),
            'gsm': forms.NumberInput(attrs=_TEXT),
            'care_instructions': forms.Textarea(attrs={'class': 'f-in', 'rows': 2}),
            'price': forms.NumberInput(attrs={'class': 'f-in', 'step': '0.01'}),
            'sale_price': forms.NumberInput(attrs={'class': 'f-in', 'step': '0.01'}),
            'is_active': forms.CheckboxInput(attrs=_CHK),
            'is_featured': forms.CheckboxInput(attrs=_CHK),
            'meta_title': forms.TextInput(attrs=_TEXT),
            'meta_description': forms.Textarea(attrs={'class': 'f-in', 'rows': 2}),
        }

    def clean(self):
        data = super().clean()
        price, sale = data.get('price'), data.get('sale_price')
        if sale is not None and price is not None and sale > price:
            self.add_error('sale_price', 'Sale price cannot exceed the regular price.')
        return data


class VariantForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = ['color', 'size', 'sku', 'price_override', 'stock', 'is_active']
        widgets = {
            'color': forms.Select(attrs={'class': 'f-in sm'}),
            'size': forms.Select(attrs={'class': 'f-in sm'}),
            'sku': forms.TextInput(attrs={'class': 'f-in sm'}),
            'price_override': forms.NumberInput(attrs={'class': 'f-in sm', 'step': '0.01'}),
            'stock': forms.NumberInput(attrs={'class': 'f-in sm'}),
            'is_active': forms.CheckboxInput(attrs=_CHK),
        }


class ImageForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ['image', 'color', 'alt_text', 'is_primary']
        widgets = {
            'image': forms.ClearableFileInput(attrs={'class': 'f-in', 'accept': 'image/*'}),
            'color': forms.Select(attrs={'class': 'f-in'}),
            'alt_text': forms.TextInput(attrs={'class': 'f-in'}),
            'is_primary': forms.CheckboxInput(attrs=_CHK),
        }


class CouponForm(forms.ModelForm):
    class Meta:
        model = Coupon
        fields = ['code', 'kind', 'value', 'min_spend', 'active',
                  'valid_from', 'valid_to', 'max_uses']
        widgets = {
            'code': forms.TextInput(attrs={'class': 'f-in', 'placeholder': 'e.g. WELCOME10',
                                           'style': 'text-transform:uppercase'}),
            'kind': forms.Select(attrs={'class': 'f-in'}),
            'value': forms.NumberInput(attrs={'class': 'f-in', 'step': '0.01'}),
            'min_spend': forms.NumberInput(attrs={'class': 'f-in', 'step': '0.01'}),
            'active': forms.CheckboxInput(attrs={'class': 'f-chk'}),
            'valid_from': forms.DateTimeInput(
                attrs={'class': 'f-in', 'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'valid_to': forms.DateTimeInput(
                attrs={'class': 'f-in', 'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'max_uses': forms.NumberInput(attrs={'class': 'f-in'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['valid_from'].input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S']
        self.fields['valid_to'].input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S']
        self.fields['valid_from'].required = False
        self.fields['valid_to'].required = False

    def clean_code(self):
        return self.cleaned_data['code'].strip().upper()

    def clean(self):
        data = super().clean()
        kind, value = data.get('kind'), data.get('value')
        if value is not None and value <= 0:
            self.add_error('value', 'Value must be greater than zero.')
        if kind == Coupon.Kind.PERCENT and value is not None and value > 100:
            self.add_error('value', 'A percentage cannot exceed 100.')
        vf, vt = data.get('valid_from'), data.get('valid_to')
        if vf and vt and vt < vf:
            self.add_error('valid_to', '“Valid to” must be after “valid from”.')
        return data


class StoreSettingForm(forms.ModelForm):
    class Meta:
        from dashboard.models import StoreSetting
        model = StoreSetting
        fields = ['shipping_flat_fee', 'free_shipping_threshold',
                  'support_phone', 'support_email', 'announcement']
        widgets = {
            'shipping_flat_fee': forms.NumberInput(attrs={'class': 'f-in', 'step': '0.01'}),
            'free_shipping_threshold': forms.NumberInput(attrs={'class': 'f-in', 'step': '0.01'}),
            'support_phone': forms.TextInput(attrs={'class': 'f-in'}),
            'support_email': forms.EmailInput(attrs={'class': 'f-in'}),
            'announcement': forms.TextInput(attrs={'class': 'f-in'}),
        }


class AccountForm(forms.ModelForm):
    class Meta:
        from django.contrib.auth import get_user_model
        model = get_user_model()
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'f-in'}),
            'last_name': forms.TextInput(attrs={'class': 'f-in'}),
            'email': forms.EmailInput(attrs={'class': 'f-in'}),
        }

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if email:
            User = self.Meta.model
            dupe = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
            if dupe.exists():
                raise forms.ValidationError('Another account already uses this email.')
        return email
