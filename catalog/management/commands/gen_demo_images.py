"""Generate recognizable demo product images with Pillow.

    python manage.py gen_demo_images [--force]

Instead of a flat colour swatch, this draws a simple *garment silhouette* for
the product's category (shirt, t-shirt, tunic/kurti/panjabi, saree, frock, baby
set, fabric bolt) filled in the variant's real colour, on a light studio
background with a soft shadow and a subtle fabric pattern. No colour-name text —
you recognise the product from its shape and colour.

One image is produced per available colour (max 3) and attached as ProductImage.
"""
import io
import math

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 600, 800
RED = (240, 24, 76)
GREEN = (16, 185, 129)
CX = 300


# ---------------------------------------------------------------- helpers
def _font(size, bold=False):
    names = (['arialbd.ttf'] if bold else ['arial.ttf'])
    for n in names + (['DejaVuSans-Bold.ttf'] if bold else ['DejaVuSans.ttf']):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _hex_to_rgb(h):
    h = (h or '').lstrip('#')
    if len(h) != 6:
        return (150, 150, 160)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def _lum(c):
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255


def garment_for(cat_name):
    n = (cat_name or '').lower()
    if 'saree' in n:
        return 'saree'
    if 'three' in n or 'kurti' in n or 'panjabi' in n or 'kurta' in n:
        return 'tunic'
    if 't-shirt' in n or 'tshirt' in n or 't shirt' in n:
        return 'tshirt'
    if 'shirt' in n:
        return 'shirt'
    if 'frock' in n or 'dress' in n:
        return 'frock'
    if 'baby' in n:
        return 'baby'
    if 'fabric' in n or 'yard' in n:
        return 'fabric'
    return 'shirt'


# ---------------------------------------------------------------- shapes
def shape_tshirt(hem=610):
    return [[
        (235, 265), (180, 300), (152, 358), (203, 388), (218, 378),
        (214, hem), (386, hem), (382, 378), (397, 388), (448, 358),
        (420, 300), (365, 265), (330, 292), (300, 303), (270, 292),
    ]]


def shape_tunic():
    return shape_tshirt(hem=725)


def shape_frock():
    return [[
        (255, 272), (222, 300), (246, 334), (256, 430), (196, 648),
        (404, 648), (344, 430), (354, 334), (378, 300), (345, 272),
        (322, 296), (300, 304), (278, 296),
    ]]


def shape_baby():
    return [[
        (258, 305), (230, 325), (250, 352), (255, 470), (272, 500),
        (288, 476), (300, 500), (312, 476), (328, 500), (345, 470),
        (350, 352), (370, 325), (342, 305), (322, 320), (300, 326), (278, 320),
    ]]


def shape_fabric():
    # stacked folded layers (a fabric bolt) + a draped tail
    return [
        [(185, 345), (415, 345), (430, 392), (170, 392)],
        [(172, 402), (428, 402), (444, 450), (156, 450)],
        [(160, 460), (440, 460), (458, 516), (142, 516)],
        [(282, 516), (360, 516), (348, 648), (322, 602), (300, 652),
         (286, 604), (272, 648)],
    ]


def shape_saree():
    skirt = [(262, 420), (338, 420), (392, 690), (208, 690)]
    pallu = [(348, 300), (372, 318), (262, 480), (240, 462)]
    blouse = [(266, 352), (334, 352), (334, 420), (266, 420)]
    return [skirt, blouse, pallu]


SHAPES = {
    'tshirt': shape_tshirt, 'shirt': shape_tshirt, 'tunic': shape_tunic,
    'frock': shape_frock, 'baby': shape_baby, 'fabric': shape_fabric,
    'saree': shape_saree,
}


def _pattern_lines(draw, pattern, box, col):
    x0, y0, x1, y1 = box
    if pattern == 'striped':
        for x in range(int(x0) - int(y1 - y0), int(x1), 34):
            draw.line([(x, y0), (x + (y1 - y0), y1)], fill=col, width=9)
    elif pattern == 'checked':
        for x in range(int(x0), int(x1), 40):
            draw.line([(x, y0), (x, y1)], fill=col, width=6)
        for y in range(int(y0), int(y1), 40):
            draw.line([(x0, y), (x1, y)], fill=col, width=6)
    elif pattern in ('floral', 'printed'):
        for gx in range(int(x0) + 20, int(x1), 64):
            for gy in range(int(y0) + 20, int(y1), 74):
                for a in range(0, 360, 72):
                    dx = 12 * math.cos(math.radians(a))
                    dy = 12 * math.sin(math.radians(a))
                    draw.ellipse([gx + dx - 7, gy + dy - 7, gx + dx + 7, gy + dy + 7],
                                 fill=col)
    elif pattern == 'embroidered':
        for gx in range(int(x0) + 30, int(x1), 70):
            for gy in range(int(y0) + 30, int(y1), 90):
                draw.line([(gx - 12, gy), (gx + 12, gy)], fill=col, width=4)
                draw.line([(gx, gy - 12), (gx, gy + 12)], fill=col, width=4)


def _details(draw, gtype, color, dark):
    """Collars, plackets, pleats drawn in a darker shade."""
    if gtype == 'shirt':
        draw.line([(300, 300), (300, 585)], fill=dark, width=3)          # placket
        draw.polygon([(270, 292), (300, 303), (285, 330)], fill=dark)     # collar L
        draw.polygon([(330, 292), (300, 303), (315, 330)], fill=dark)     # collar R
        for by in range(330, 580, 46):
            draw.ellipse([297, by, 303, by + 6], fill=dark)               # buttons
    elif gtype == 'tunic':
        draw.line([(300, 300), (300, 470)], fill=dark, width=3)
        draw.rectangle([286, 292, 314, 312], outline=dark, width=3)       # mandarin collar
    elif gtype == 'frock':
        draw.line([(256, 430), (344, 430)], fill=dark, width=4)           # waist
        for x in range(214, 404, 34):
            draw.line([(x + 6, 450), (x, 648)], fill=dark, width=2)       # pleats
    elif gtype == 'saree':
        for x in range(224, 392, 26):
            draw.line([(x, 470), (x - 10, 690)], fill=dark, width=2)      # pleats
    elif gtype == 'fabric':
        for y in (345, 400, 458):
            draw.line([(180, y + 6), (420, y + 6)], fill=dark, width=2)


def _render(product, color):
    rgb = _hex_to_rgb(color.hex_code) if color else (150, 150, 160)
    near_white = _lum(rgb) > 0.88
    draw_rgb = _mix(rgb, (230, 232, 238), 0.55) if near_white else rgb
    dark = _mix(draw_rgb, (0, 0, 0), 0.28)
    patt = (_mix(draw_rgb, (255, 255, 255), 0.35) if _lum(draw_rgb) < 0.5
            else _mix(draw_rgb, (0, 0, 0), 0.12))

    # Studio background (soft vertical gradient)
    bg = Image.new('RGB', (W, H), (250, 250, 252))
    bd = ImageDraw.Draw(bg)
    for y in range(H):
        bd.line([(0, y), (W, y)], fill=_mix((252, 252, 254), (235, 237, 243), y / H))

    gtype = garment_for(product.category.name)
    polys = SHAPES[gtype]()
    xs = [x for p in polys for x, _ in p]
    ys = [y for p in polys for _, y in p]
    box = (min(xs), min(ys), max(xs), max(ys))

    # Garment shape mask (used to clip everything to the silhouette)
    mask = Image.new('L', (W, H), 0)
    md = ImageDraw.Draw(mask)
    for p in polys:
        md.polygon(p, fill=255)

    # Soft drop shadow from the mask
    shadow = mask.filter(ImageFilter.GaussianBlur(12))
    shadow = ImageChops.offset(shadow, 10, 16)
    bg.paste((205, 205, 210), (0, 0), shadow.point(lambda v: int(v * 0.5)))

    # Garment: fill + pattern + details + outline (all OPAQUE — ImageDraw does
    # not alpha-blend, so translucent fills would punch holes).
    garment = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(garment)
    for p in polys:
        gd.polygon(p, fill=draw_rgb + (255,))
    _pattern_lines(gd, product.pattern, box, patt + (255,))
    _details(gd, gtype, draw_rgb, dark)
    for p in polys:
        gd.line(p + [p[0]], fill=dark + (255,), width=3)

    # Soft sheen highlight on a separate layer, blended with alpha_composite.
    hl = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(hl).polygon(
        [(box[0], box[1]), (box[0] + 80, box[1]),
         (box[0] + 30, box[3]), (box[0], box[3])], fill=(255, 255, 255, 45))
    garment = Image.alpha_composite(garment, hl)

    clipped_alpha = ImageChops.multiply(garment.getchannel('A'), mask)
    garment.putalpha(clipped_alpha)
    bg.paste(garment, (0, 0), garment)

    # Wordmark watermark
    d = ImageDraw.Draw(bg)
    f = _font(26, bold=True)
    fb = d.textbbox((0, 0), 'Felna', font=f)
    w1 = fb[2] - fb[0]
    tot = w1 + (d.textbbox((0, 0), 'Gram', font=f)[2])
    sx = (W - (w1 + d.textbbox((0, 0), 'Gram', font=f)[2] - d.textbbox((0, 0), 'Gram', font=f)[0])) // 2
    d.text((sx, H - 48), 'Felna', font=f, fill=RED)
    d.text((sx + w1, H - 48), 'Gram', font=f, fill=GREEN)

    buf = io.BytesIO()
    bg.save(buf, format='JPEG', quality=88)
    return buf.getvalue()


class Command(BaseCommand):
    help = 'Generate recognizable demo product images (garment silhouettes).'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true')

    def handle(self, *args, **options):
        from catalog.models import Product, ProductImage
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
                    alt_text=f'{p.name}', ordering=idx)
                fname = f'{p.sku}-{(color.name if color else "main")}.jpg'.replace(' ', '')
                pi.image.save(fname, ContentFile(data), save=True)
                made += 1
        self.stdout.write(self.style.SUCCESS(
            f'Generated {made} images for {products.count()} products.'))
