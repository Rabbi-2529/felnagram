"""Dashboard forms — Phase A2 (product management)."""
from django import forms

from catalog.models import Product, ProductImage, ProductVariant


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
