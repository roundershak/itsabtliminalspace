"""P07 cover ("The Poolrooms Have No Exit") — Shorts cover from the underwater EXIT frame of the final video.

  python3 branding/make_cover_p07.py [frame_index]

Source plate: a frame of exports/p07-the-poolrooms-have-no-exit/vertical_kokoro/final_video.mp4 (our own render).
Outputs (new files only): branding/thumbnail/p07/the_poolrooms_have_no_exit_cover_1080x1920.png + layers/.
Reuses the channel mark from make_branding.py so both covers share one identity.
"""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from make_branding import FONT, AMBER, OFFWHITE, draw_symbol, mark_layer  # noqa: E402

VIDEO = ROOT.parent / os.environ.get('P07_COVER_VIDEO', 'exports/p07-the-poolrooms-have-no-exit/vertical_kokoro/final_video.mp4')
OUT = ROOT / 'thumbnail' / os.environ.get('P07_COVER_DIR', 'p07')   # a variant writes into its own folder


def extract(frame):
    src = OUT / 'layers' / f'00_source_frame_{frame}.png'
    src.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(VIDEO), '-vf', f'select=eq(n\\,{frame})', '-vsync', '0', '-frames:v', '1', str(src)], check=True)
    return src


def grade(src):
    a = np.asarray(Image.open(src).convert('RGB')).astype(np.float32) / 255
    H, W = a.shape[:2]
    a = np.clip((a - .03) / .92, 0, 1) ** 1.15
    yy = np.linspace(0, 1, H)[:, None, None]; xx = np.linspace(-1, 1, W)[None, :, None]
    a = a * (1 - .75 * np.clip(1 - yy / .42, 0, 1) ** 1.3)              # dark top for the text
    a = a * (1 - .5 * np.clip(np.sqrt(xx ** 2 * .9 + (yy * 2 - 1) ** 2 * .5) - .35, 0, 1) ** 1.3)
    a = a * (1 - .5 * np.clip((yy - .84) / .16, 0, 1))                  # Shorts UI area
    a = np.clip(a + np.random.default_rng(3).standard_normal((H, W, 1)).astype(np.float32) * .015, 0, 1)
    return Image.fromarray((a * 255 + .5).astype(np.uint8))


def text_layer(size):
    W, H = size
    layer = Image.new('RGBA', size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    y = int(H * 0.09)
    for text, weight, px, col in [('THERE IS', 'ExtraBold', 104, OFFWHITE), ('AN EXIT.', 'Black', 150, AMBER)]:
        f = ImageFont.truetype(FONT.format(weight), px); track = px * 0.06
        total = sum(d.textlength(c, font=f) for c in text) + track * (len(text) - 1); x = (W - total) / 2
        for c in text:
            d.text((x, y), c, font=f, fill=col + (255,)); x += d.textlength(c, font=f) + track
        y += int(px * 1.1)
    shadow = Image.new('RGBA', size, (0, 0, 0, 0)); shadow.putalpha(layer.split()[-1].filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * .85)))
    return Image.alpha_composite(shadow, layer)


def main(frame):
    plate = grade(extract(frame)); plate.save(OUT / 'layers' / '01_graded_plate.png')
    txt = text_layer(plate.size); txt.save(OUT / 'layers' / '02_text.png')
    mark0 = mark_layer(plate.size, draw_symbol(1024))
    dy = int(plate.size[1] * 0.36)  # move the channel mark below the sign (shared layer sits at 30% height)
    mark = Image.new('RGBA', plate.size, (0, 0, 0, 0)); mark.alpha_composite(mark0.crop((0, 0, plate.size[0], plate.size[1] - dy)), (0, dy))
    mark.save(OUT / 'layers' / '03_brand_mark.png')
    cover = Image.alpha_composite(Image.alpha_composite(plate.convert('RGBA'), txt), mark).convert('RGB')
    out = OUT / 'the_poolrooms_have_no_exit_cover_1080x1920.png'; cover.save(out); print(out)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 760)
