"""Liminal Worlds branding generator (editable source for every branding PNG).

  python3 branding/make_branding.py

Outputs (all new; nothing in the project is modified):
  branding/logo/liminal_worlds_logo.svg          vector source of the symbol (edit here)
  branding/logo/liminal_worlds_logo_2048.png     square master (1:1, circle-safe)
  branding/logo/liminal_worlds_logo_800.png      YouTube profile upload size
  branding/logo/preview_circle_sizes.png         circle-crop preview at 98 / 48 / 24 px
  branding/thumbnail/the_places_that_wait_cover_1080x1920.png   Shorts cover (9:16)
  branding/thumbnail/layers/*.png                 separate layers (graded plate, text, mark) for re-editing
Source plate: frame 300 of exports/p06-the-places-that-wait/vertical_kokoro/final_video.mp4 (our own render).
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
FONT = '/usr/share/fonts/opentype/inter/InterDisplay-{}.otf'
# restrained palette
BLACK = (9, 9, 11)
AMBER = (200, 150, 70)       # muted amber
AMBER_DIM = (120, 88, 44)
CYAN = (96, 196, 200)        # subtle cyan
OFFWHITE = (236, 232, 222)


# ------------------------------------------------------------------ the symbol: a corridor of doorways
def doorways(size):
    """A corridor of doorways in one-point perspective: each door is the outer door scaled toward an
    eye-level vanishing point, so five rectangles read as an endless hallway. Amber frames fade with
    depth; the cyan light at the end is the only cool colour. Returns [(box, width, colour)], glow, floor."""
    cx = size / 2
    W0, H0 = size * 0.40, size * 0.58
    top0, floor = size * 0.21, size * 0.79                # outer door, centred vertically
    vy = floor - H0 * 0.42                                # eye level (vanishing point height)
    scales = [1.0, 0.66, 0.44, 0.295, 0.2]
    out = []
    for i, s_ in enumerate(scales):
        box = (cx + (-W0 / 2) * s_, vy + (top0 - vy) * s_, cx + (W0 / 2) * s_, vy + (floor - vy) * s_)
        fade = 1.0 - 0.17 * i                             # depth: frames darken as they recede
        col = tuple(int(c * fade) for c in AMBER)
        out.append((box, size * (0.024 * (0.62 ** i) + 0.004), col))
    inner = out[-1][0]
    pad = (inner[2] - inner[0]) * 0.18
    glow = (inner[0] + pad, inner[1] + pad, inner[2] - pad, inner[3])
    return out, glow, floor


def draw_symbol(size, bg=True):
    ss = 4  # supersample for clean anti-aliased lines
    S = size * ss
    img = Image.new('RGB', (S, S), BLACK if bg else (0, 0, 0))
    if bg:  # very subtle radial lift so the black isn't dead
        yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
        r = np.sqrt((xx - .5) ** 2 + (yy - .52) ** 2)
        lift = np.clip(1 - r * 1.6, 0, 1) ** 2 * 14
        arr = np.asarray(img).astype(np.float32) + lift[..., None] * np.array([1.0, .9, .8])
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    doors, glow, floor = doorways(S)
    # light at the end of the corridor: cyan glow behind everything
    gl = Image.new('RGB', (S, S), (0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.rectangle(glow, fill=CYAN)
    gl = gl.filter(ImageFilter.GaussianBlur(S * 0.03))
    img = Image.fromarray(np.clip(np.asarray(img).astype(np.int32) + (np.asarray(gl).astype(np.int32) * 0.55).astype(np.int32), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.rectangle(glow, fill=tuple(int(c * 0.92) for c in CYAN))
    # floor line (a single horizon of the corridor)
    fl = doors[0][0]
    d.line([(fl[0] - S * 0.06, floor), (fl[2] + S * 0.06, floor)], fill=AMBER_DIM, width=int(S * 0.008))
    for box, w, col in doors:  # outermost first: thick amber, thinning toward cyan
        d.rectangle(box, outline=col, width=max(2, int(w)))
    return img.resize((size, size), Image.LANCZOS)


def write_svg(path, size=1024):
    doors, glow, floor = doorways(size)
    hexc = lambda c: '#%02x%02x%02x' % c
    fl = doors[0][0]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">',
             '<defs><radialGradient id="bg" cx="50%" cy="52%" r="60%"><stop offset="0" stop-color="#17161a"/><stop offset="1" stop-color="#09090b"/></radialGradient>',
             f'<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{size * 0.03:.1f}"/></filter></defs>',
             f'<rect width="{size}" height="{size}" fill="url(#bg)"/>',
             f'<rect x="{glow[0]:.1f}" y="{glow[1]:.1f}" width="{glow[2] - glow[0]:.1f}" height="{glow[3] - glow[1]:.1f}" fill="{hexc(CYAN)}" filter="url(#glow)" opacity="0.6"/>',
             f'<rect x="{glow[0]:.1f}" y="{glow[1]:.1f}" width="{glow[2] - glow[0]:.1f}" height="{glow[3] - glow[1]:.1f}" fill="{hexc(CYAN)}" opacity="0.92"/>',
             f'<line x1="{fl[0] - size * 0.06:.1f}" y1="{floor:.1f}" x2="{fl[2] + size * 0.06:.1f}" y2="{floor:.1f}" stroke="{hexc(AMBER_DIM)}" stroke-width="{size * 0.008:.1f}"/>']
    for box, w, col in doors:
        parts.append(f'<rect x="{box[0] + w / 2:.1f}" y="{box[1] + w / 2:.1f}" width="{box[2] - box[0] - w:.1f}" height="{box[3] - box[1] - w:.1f}" '
                     f'fill="none" stroke="{hexc(col)}" stroke-width="{w:.1f}"/>')
    parts.append('</svg>')
    path.write_text('\n'.join(parts))


def circle_preview(master, out):
    sizes = [256, 98, 48, 24]
    W = sum(sizes) + 40 * (len(sizes) + 1)
    sheet = Image.new('RGB', (W, 300), (238, 238, 238))
    x = 40
    for s in sizes:
        im = master.resize((s, s), Image.LANCZOS)
        mask = Image.new('L', (s * 4, s * 4), 0); ImageDraw.Draw(mask).ellipse((0, 0, s * 4 - 1, s * 4 - 1), fill=255)
        sheet.paste(im, (x, 150 - s // 2), mask.resize((s, s), Image.LANCZOS))
        x += s + 40
    sheet.save(out)


# ------------------------------------------------------------------ thumbnail / Shorts cover
def grade_plate(src):
    im = Image.open(src).convert('RGB')
    a = np.asarray(im).astype(np.float32) / 255
    H, W = a.shape[:2]
    # deepen: darker mids, keep the cyan beam bright
    l = (.2126 * a[..., 0] + .7152 * a[..., 1] + .0722 * a[..., 2])[..., None]
    a = np.clip((a - .04) / .9, 0, 1) ** 1.25
    cy = np.clip((a[..., 1] + a[..., 2]) / 2 - a[..., 0], 0, 1)[..., None]  # how cyan a pixel is
    a = a * (1 + cy * .35)                                                    # let the water glow
    # top-down darkening: the bright roof sinks into shadow where the text sits
    yy = np.linspace(0, 1, H)[:, None, None]
    top = np.clip(1 - yy / .56, 0, 1) ** 1.2
    a = a * (1 - .9 * top)
    # vignette + bottom fade (Shorts UI area)
    xx = np.linspace(-1, 1, W)[None, :, None]; vy = np.linspace(-1, 1, H)[:, None, None]
    a = a * (1 - .45 * np.clip(np.sqrt(xx ** 2 * .9 + vy ** 2 * .5) - .35, 0, 1) ** 1.3)
    a = a * (1 - .55 * np.clip((yy - .82) / .18, 0, 1))
    # fine grain
    g = np.random.default_rng(7).standard_normal((H, W, 1)).astype(np.float32) * .018
    a = np.clip(a + g * (1.1 - l), 0, 1)
    return Image.fromarray((a * 255 + .5).astype(np.uint8))


def text_layer(size):
    W, H = size
    layer = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lines = [('WHY DOES IT', 'ExtraBold', 92, OFFWHITE), ('FEEL', 'ExtraBold', 92, OFFWHITE), ('FAMILIAR?', 'Black', 148, AMBER)]
    y = int(H * 0.085)
    for text, weight, px, col in lines:
        f = ImageFont.truetype(FONT.format(weight), px)
        tw = d.textlength(text, font=f, features=None) if hasattr(d, 'textlength') else f.getsize(text)[0]
        # tracking: draw letter by letter for a wider, more cinematic spacing
        track = px * 0.06
        total = sum(d.textlength(ch, font=f) for ch in text) + track * (len(text) - 1)
        x = (W - total) / 2
        for ch in text:
            d.text((x, y), ch, font=f, fill=col + (255,))
            x += d.textlength(ch, font=f) + track
        y += int(px * 1.08)
    # soft dark shadow under the text for legibility at small sizes
    alpha = layer.split()[-1]
    shadow = Image.new('RGBA', size, (0, 0, 0, 0)); shadow.putalpha(alpha.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * .85)))
    out = Image.alpha_composite(shadow, layer)
    return out


def mark_layer(size, logo_master):
    W, H = size
    layer = Image.new('RGBA', size, (0, 0, 0, 0))
    s = 96
    logo = logo_master.resize((s, s), Image.LANCZOS).convert('RGBA')
    mask = Image.new('L', (s * 4, s * 4), 0); ImageDraw.Draw(mask).ellipse((0, 0, s * 4 - 1, s * 4 - 1), fill=255)
    logo.putalpha(mask.resize((s, s), Image.LANCZOS))
    f = ImageFont.truetype(FONT.format('SemiBold'), 34)
    d = ImageDraw.Draw(layer)
    label = 'LIMINAL WORLDS'
    track = 7
    tw = sum(d.textlength(c, font=f) for c in label) + track * (len(label) - 1)
    total = s + 18 + tw
    x0 = (W - total) / 2; y0 = int(H * 0.305)
    layer.alpha_composite(logo, (int(x0), y0))
    x = x0 + s + 18
    for c in label:
        d.text((x, y0 + s / 2 - 22), c, font=f, fill=OFFWHITE + (210,)); x += d.textlength(c, font=f) + track
    return layer


def main():
    (ROOT / 'logo').mkdir(exist_ok=True); (ROOT / 'thumbnail' / 'layers').mkdir(parents=True, exist_ok=True)
    master = draw_symbol(2048)
    master.save(ROOT / 'logo' / 'liminal_worlds_logo_2048.png')
    master.resize((800, 800), Image.LANCZOS).save(ROOT / 'logo' / 'liminal_worlds_logo_800.png')
    write_svg(ROOT / 'logo' / 'liminal_worlds_logo.svg')
    circle_preview(master, ROOT / 'logo' / 'preview_circle_sizes.png')
    plate = grade_plate(ROOT / 'source_frames' / 'p06_frame_300.png')
    plate.save(ROOT / 'thumbnail' / 'layers' / '01_graded_plate.png')
    txt = text_layer(plate.size); txt.save(ROOT / 'thumbnail' / 'layers' / '02_text.png')
    mark = mark_layer(plate.size, master); mark.save(ROOT / 'thumbnail' / 'layers' / '03_brand_mark.png')
    cover = Image.alpha_composite(Image.alpha_composite(plate.convert('RGBA'), txt), mark).convert('RGB')
    cover.save(ROOT / 'thumbnail' / 'the_places_that_wait_cover_1080x1920.png')
    print('ok')


if __name__ == '__main__':
    main()
