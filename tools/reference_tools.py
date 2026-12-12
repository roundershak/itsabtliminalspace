"""Reference-library helpers: measure an image (palette + tonal statistics) and render palette swatches.

  python3 tools/reference_tools.py measure <image> [...]      -> JSON stats
  python3 tools/reference_tools.py swatch  <out.png> <image> [...]
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def measure(path, k=6):
    im = Image.open(path).convert('RGB')
    small = im.resize((160, int(160 * im.height / im.width)))
    a = np.asarray(small).astype(np.float32) / 255
    luma = (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])
    mx, mn = a.max(-1), a.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    q = small.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[:k * 3]
    counts = sorted(q.getcolors(), reverse=True)
    palette = [{'hex': '#%02x%02x%02x' % tuple(pal[i * 3:i * 3 + 3]), 'share': round(c / luma.size, 3)} for c, i in counts]
    return {'file': str(path), 'size': list(im.size), 'palette': palette,
            'luma_mean': round(float(luma.mean()), 3), 'black_point_p5': round(float(np.percentile(luma, 5)), 3),
            'white_point_p95': round(float(np.percentile(luma, 95)), 3), 'contrast_std': round(float(luma.std()), 3),
            'saturation_mean': round(float(sat.mean()), 3), 'warm_minus_cool': round(float((a[..., 0] - a[..., 2]).mean()), 3),
            'clipped_highlights_pct': round(float((mx > .985).mean() * 100), 2), 'crushed_shadows_pct': round(float((mx < .02).mean() * 100), 2)}


def swatch(out, items, title=None):
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
    row_h, w = 56, 900
    img = Image.new('RGB', (w, row_h * len(items) + (34 if title else 0)), '#111')
    d = ImageDraw.Draw(img)
    y = 0
    if title:
        d.text((10, 8), title, fill='#ddd', font=font); y = 34
    for label, m in items:
        x = 220
        d.text((8, y + 8), label[:30], fill='#ccc', font=font)
        d.text((8, y + 28), f"L {m['luma_mean']:.2f}  S {m['saturation_mean']:.2f}  W {m['warm_minus_cool']:+.2f}", fill='#888', font=font)
        for p in m['palette']:
            ww = max(4, int(p['share'] * (w - 230)))
            d.rectangle([x, y + 6, x + ww, y + row_h - 6], fill=p['hex']); x += ww
        y += row_h
    img.save(out)


TARGETS = Path(__file__).resolve().parents[1] / 'references' / '00_MASTER_VISUAL_IDENTITY' / 'visual_rules' / 'visual_targets.json'


def check(path, mode):
    """Compare a frame's measured statistics with the mode's targets. Returns (measure, [findings])."""
    t = json.loads(TARGETS.read_text())
    rules = {**{k: v for k, v in t['global'].items()}, **t[mode]}
    m = measure(path)
    out = []
    for k, v in rules.items():
        if k.endswith('_max'):
            key = k[:-4]
            if m[key] > v:
                out.append(f'{key} {m[key]} > {v}')
        elif isinstance(v, list) and m[k] is not None and not (v[0] <= m[k] <= v[1]):
            out.append(f'{k} {m[k]} outside {v}')
    return m, out


if __name__ == '__main__':
    if sys.argv[1] == 'check':
        mode = sys.argv[2]
        for p in sys.argv[3:]:
            m, f = check(p, mode)
            print(f"{Path(p).name}: {'OK' if not f else '; '.join(f)}")
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd == 'measure':
        print(json.dumps([measure(p) for p in sys.argv[2:]], indent=1))
    elif cmd == 'swatch':
        swatch(sys.argv[2], [(Path(p).stem, measure(p)) for p in sys.argv[3:]])
