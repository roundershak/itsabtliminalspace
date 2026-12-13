"""P07 relax cut - calm Shorts cover from a frame of the relax video (our own render). New files only:
branding/thumbnail/p07_relax/the_poolrooms_relax_cover_1080x1920.png (+ layers/). Reuses the channel mark."""
import subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT / 'branding'))
from make_branding import FONT, OFFWHITE, draw_symbol, mark_layer  # noqa: E402
VIDEO = ROOT / 'exports/p07-the-poolrooms-have-no-exit/relax/ThePoolrooms_Relax_vertical.mp4'
OUT = ROOT / 'branding/thumbnail/p07_relax'; (OUT / 'layers').mkdir(parents=True, exist_ok=True)
t = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
src = OUT / 'layers' / '00_source.png'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', str(VIDEO), '-frames:v', '1', str(src)], check=True)
a = np.asarray(Image.open(src).convert('RGB')).astype(np.float32) / 255; H, W = a.shape[:2]
yy = np.linspace(0, 1, H)[:, None, None]
a = a * (1 - .45 * np.clip(1 - yy / .30, 0, 1) ** 1.5)           # soft darker top so the title reads
a = a * (1 - .35 * np.clip((yy - .86) / .14, 0, 1))              # Shorts UI area
plate = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)); plate.save(OUT / 'layers' / '01_plate.png')
layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer); y = int(H * .075)
for text, font, px, track, alpha in [('THE POOLROOMS', '/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf', 94, .06, 255),
                                     ('a quiet place to drift', '/usr/share/fonts/opentype/inter/Inter-Light.otf', 58, .04, 235)]:
    f = ImageFont.truetype(font, px); tr = px * track
    total = sum(d.textlength(c, font=f) for c in text) + tr * (len(text) - 1); x = (W - total) / 2
    for c in text:
        d.text((x, y), c, font=f, fill=OFFWHITE + (alpha,)); x += d.textlength(c, font=f) + tr
    y += int(px * 1.35)
shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); shadow.putalpha(layer.split()[-1].filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * .6)))
txt = Image.alpha_composite(shadow, layer); txt.save(OUT / 'layers' / '02_text.png')
mark0 = mark_layer((W, H), draw_symbol(1024)); dy = int(H * .45)
mark = Image.new('RGBA', (W, H), (0, 0, 0, 0)); mark.alpha_composite(mark0.crop((0, 0, W, H - dy)), (0, dy)); mark.save(OUT / 'layers' / '03_mark.png')
cover = Image.alpha_composite(Image.alpha_composite(plate.convert('RGBA'), txt), mark).convert('RGB')
out = OUT / 'the_poolrooms_relax_cover_1080x1920.png'; cover.save(out); print(out)
