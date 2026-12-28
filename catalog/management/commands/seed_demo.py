"""Populate Felnagram with demo clothing/fabric data.

    python manage.py seed_demo

Idempotent-ish: uses get_or_create so re-running won't duplicate lookups.
"""
import random
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from django.contrib.auth.models import User

from catalog.models import (
    Brand, Category, Color, Department, FabricType, Product, ProductVariant,
    Review, Size, SizeChart,
)

DEPARTMENTS = ['Men', 'Women', 'Kids']

CATEGORIES = {
    'Men': ['Shirts', 'Panjabi', 'T-Shirts', 'Fabric by the Yard'],
    'Women': ['Sarees', 'Three-Piece', 'Kurti', 'Fabric by the Yard'],
    'Kids': ['Frocks', 'Baby Sets'],
}

BRANDS = ['Felna Signature', 'Aarong Style', 'Deshi Weave', 'Urban Thread']
FABRICS = ['Cotton', 'Linen', 'Silk', 'Georgette', 'Denim', 'Khadi', 'Muslin']
COLORS = [
    ('Red', '#E01E37'), ('Green', '#1DB954'), ('Black', '#111111'),
    ('White', '#FFFFFF'), ('Navy', '#1B2A4A'), ('Maroon', '#7B1E28'),
    ('Beige', '#D8C3A5'), ('Mustard', '#E1A91B'),
]
SIZES = [('XS', 1), ('S', 2), ('M', 3), ('L', 4), ('XL', 5), ('XXL', 6),
         ('2.5 m', 10), ('3 m', 11)]


class Command(BaseCommand):
    help = 'Seed the catalog with demo fabric & clothing data.'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Seeding Felnagram demo data...')

        depts = {}
        for i, name in enumerate(DEPARTMENTS):
            depts[name], _ = Department.objects.get_or_create(
                name=name, defaults={'ordering': i})

        cats = []
        for dept_name, cat_names in CATEGORIES.items():
            for cname in cat_names:
                cat, _ = Category.objects.get_or_create(
                    department=depts[dept_name], name=cname)
                cats.append(cat)

        brands = [Brand.objects.get_or_create(name=b)[0] for b in BRANDS]
        fabrics = [FabricType.objects.get_or_create(name=f)[0] for f in FABRICS]
        colors = [Color.objects.get_or_create(name=n, defaults={'hex_code': h})[0]
                  for n, h in COLORS]
        sizes = [Size.objects.get_or_create(name=n, defaults={'ordering': o})[0]
                 for n, o in SIZES]

        chart, _ = SizeChart.objects.get_or_create(
            title='Standard Apparel Chart',
            defaults={'body': '<table><tr><th>Size</th><th>Chest</th></tr>'
                              '<tr><td>M</td><td>38"</td></tr>'
                              '<tr><td>L</td><td>40"</td></tr></table>'},
        )

        patterns = ['solid', 'printed', 'striped', 'checked', 'floral', 'embroidered']
        created = 0
        for n in range(1, 41):
            cat = random.choice(cats)
            price = Decimal(random.choice([490, 790, 990, 1290, 1890, 2490, 3200]))
            on_sale = random.random() < 0.3
            product, was_new = Product.objects.get_or_create(
                sku=f'FG-{n:04d}',
                defaults={
                    'name': f'{random.choice(["Classic", "Premium", "Festive", "Everyday", "Signature"])} '
                            f'{cat.name[:-1] if cat.name.endswith("s") else cat.name} {n}',
                    'category': cat,
                    'brand': random.choice(brands),
                    'fabric_type': random.choice(fabrics),
                    'size_chart': chart,
                    'pattern': random.choice(patterns),
                    'gsm': random.choice([120, 150, 180, 200, 240]),
                    'price': price,
                    'sale_price': (price - Decimal(random.choice([100, 200, 300]))) if on_sale else None,
                    'short_description': 'Premium fabric, crafted for everyday comfort.',
                    'description': 'Soft, breathable and durable. Ethically sourced fabric.',
                    'care_instructions': 'Machine wash cold. Do not bleach. Iron medium.',
                    'is_active': True,
                    'is_featured': random.random() < 0.25,
                },
            )
            if not was_new:
                continue
            created += 1

            # 2-3 colours x 2-4 sizes of variants
            vcolors = random.sample(colors, k=random.randint(2, 3))
            if 'Yard' in cat.name:
                vsizes = [s for s in sizes if 'm' in s.name]
            else:
                vsizes = random.sample([s for s in sizes if 'm' not in s.name],
                                       k=random.randint(2, 4))
            for c in vcolors:
                for s in vsizes:
                    ProductVariant.objects.get_or_create(
                        product=product, color=c, size=s,
                        defaults={
                            'sku': f'{product.sku}-{c.name[:2].upper()}-{s.name.replace(" ", "")}',
                            'stock': random.randint(0, 40),
                        },
                    )

        # Demo coupons
        from orders.models import Coupon
        Coupon.objects.get_or_create(
            code='WELCOME10', defaults={'kind': 'percent', 'value': 10, 'min_spend': 500})
        Coupon.objects.get_or_create(
            code='FELNA200', defaults={'kind': 'fixed', 'value': 200, 'min_spend': 1500})

        # Demo reviews from a demo customer
        demo_user, _ = User.objects.get_or_create(
            username='demo_customer', defaults={'first_name': 'Rima', 'email': 'rima@x.test'})
        sample = [
            (5, 'Lovely fabric', 'Soft, true to the photos, and arrived quickly.'),
            (4, 'Good value', 'Nice quality for the price. Colour slightly lighter.'),
            (5, 'Will buy again', 'Perfect fit and great stitching.'),
        ]
        for p in Product.objects.all()[:12]:
            rating, title, body = random.choice(sample)
            Review.objects.get_or_create(
                product=p, user=demo_user,
                defaults={'rating': rating, 'title': title, 'body': body})

        self.stdout.write(self.style.SUCCESS(
            f'Done. {created} new products created '
            f'({Product.objects.count()} total, '
            f'{ProductVariant.objects.count()} variants, '
            f'{Coupon.objects.count()} coupons, {Review.objects.count()} reviews).'
        ))
