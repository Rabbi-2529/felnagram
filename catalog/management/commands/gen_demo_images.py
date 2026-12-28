"""Generate attractive demo product images with Pillow.

    python manage.py gen_demo_images [--force]

For every active product it renders one image per available colour (max 3): a
tinted fabric-style gradient with a pattern derived from the product's `pattern`
field, the product name, and a FelnaGram wordmark. Images are saved to
media/products/ and attached as ProductImage rows (first = primary).
"""
import io
import math

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont

from catalog.models import Product, ProductImage

W, H = 600, 800
RED = (240, 24, 76)
GREEN = (16, 185, 129)


def _font(size, bold=False):
    names = (['arialbd.ttf', 'Arialbd.ttf'] if bold else ['arial.ttf', 'Arial.ttf'])
    for n in names + ['DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf']:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _hex_to_rgb(h):
    h = h.lstrip('#')
    if len(h) != 6:
        return (150, 150, 160)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def _lum(c):
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255


def _gradient(top, bottom):
    base = Image.new('RGB', (W, H), top)
    draw = ImageDraw.Draw(base)
    for y in range(H):
        t = y / H
        draw.line([(0, y), (W, y)], fill=_mix(top, bottom, t))
    return base


def _pattern(draw, pattern, line_col):
    if pattern == 'striped':
        for x in range(-H, W, 46):
            draw.line([(x, 0), (x + H, H)], fill=line_col, width=14)
    elif pattern == 'checked':
        for x in range(0, W, 60):
            draw.line([(x, 0), (x, H)], fill=line_col, width=8)
        for y in range(0, H, 60):
            draw.line([(0, y), (W, y)], fill=line_col, width=8)
    elif pattern in ('floral', 'printed'):
        for gx in range(60, W, 110):
            for gy in range(60, H, 130):
                for a in range(0, 360, 60):
                    dx = 22 * math.cos(math.radians(a))
                    dy = 22 * math.sin(math.radians(a))
                    draw.ellipse([gx + dx - 12, gy + dy - 12,
                                  gx + dx + 12, gy + dy + 12], fill=line_col)
    elif pattern == 'embroidered':
        for gx in range(70, W, 120):
            for gy in range(80, H, 150):
                draw.line([(gx - 18, gy), (gx + 18, gy)], fill=line_col, width=5)
                draw.line([(gx, gy - 18), (gx, gy + 18)], fill=line_col, width=5)
    # 'solid' -> gradient only


def _render(product, color):
    rgb = _hex_to_rgb(color.hex_code) if color else (150, 150, 160)
    # Keep near-white/near-black readable
    if _lum(rgb) > 0.9:
        rgb = (225, 228, 235)
    top = _mix(rgb, (255, 255, 255), 0.72)
    bottom = _mix(rgb, (255, 255, 255), 0.42)
    line_col = _mix(rgb, (255, 255, 255), 0.30)
    dark_text = _lum(bottom) > 0.5

    img = _gradient(top, bottom)
    draw = ImageDraw.Draw(img, 'RGBA')
    _pattern(draw, product.pattern, line_col + (90,) if len(line_col) == 3 else line_col)

    ink = (25, 25, 32) if dark_text else (255, 255, 255)
    sub = (90, 90, 100) if dark_text else (240, 240, 245)

    # Centre label card
    card_w, card_h = 440, 150
    cx, cy = (W - card_w) // 2, (H - card_h) // 2
    draw.rounded_rectangle([cx, cy, cx + card_w, cy + card_h], radius=18,
                           fill=(255, 255, 255, 220))
    name = product.name if len(product.name) <= 24 else product.name[:22] + '…'
    f_name = _font(34, bold=True)
    f_sub = _font(20)
    draw.text((W // 2, cy + 48), name, font=f_name, fill=(25, 25, 32), anchor='mm')
    draw.text((W // 2, cy + 92), f'{product.category.name} · {color.name if color else ""}',
              font=f_sub, fill=(120, 120, 130), anchor='mm')
    draw.text((W // 2, cy + 120), f'Tk {product.current_price}', font=_font(22, bold=True),
              fill=RED, anchor='mm')

    # Wordmark watermark
    f_mark = _font(30, bold=True)
    fb = draw.textbbox((0, 0), 'FelnaGram', font=f_mark)
    mw = fb[2] - fb[0]
    mx = (W - mw) // 2
    draw.text((mx, H - 60), 'Felna', font=f_mark, fill=RED + (235,))
    fb2 = draw.textbbox((0, 0), 'Felna', font=f_mark)
    draw.text((mx + (fb2[2] - fb2[0]), H - 60), 'Gram', font=f_mark, fill=GREEN + (235,))

    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=86)
    return buf.getvalue()


class Command(BaseCommand):
    help = 'Generate demo product images with Pillow.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true',
                            help='Replace images even if a product already has some.')

    def handle(self, *args, **options):
        force = options['force']
        products = Product.objects.prefetch_related('variants__color', 'images')
        made = 0
        for p in products:
            if p.images.exists():
                if not force:
                    continue
                p.images.all().delete()
            colors = p.available_colors[:3] or [None]
            for idx, color in enumerate(colors):
                data = _render(p, color)
                pi = ProductImage(
                    product=p, color=color, is_primary=(idx == 0),
                    alt_text=f'{p.name} {color.name if color else ""}'.strip(),
                    ordering=idx,
                )
                fname = f'{p.sku}-{(color.name if color else "main")}.jpg'.replace(' ', '')
                pi.image.save(fname, ContentFile(data), save=True)
                made += 1
        self.stdout.write(self.style.SUCCESS(
            f'Generated {made} images for {products.count()} products.'))
