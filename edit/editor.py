"""Hybrid editor: assemble stock + rendered/AI clips into a finished picture from an edit decision list.

EDL (projects/<id>/edit.json):
{ "format": "vertical", "fps": 30, "mode": "peaceful",
  "shots": [ { "asset": "commons:File:...webm" | "file:build/x.mp4", "in": 3.0, "dur": 4.5,
               "move": {"type": "push|pull|drift|rise|static", "amount": 0.06, "dir": [1, 0]},
               "frame_x": 0.5, "speed": 1.0, "grade": {...overrides}, "beat": "hook" } ],
  "transition": {"type": "dissolve", "dur": 0.6},  (per-shot "transition" overrides)
  "finish": {"grain": .035, "vignette": .22, "halation": .15, "letterbox": 0} }

Per shot: decode only the needed range (ffmpeg, scaled to cover the frame with headroom) →
sub-pixel camera move (cv2.warpAffine, smooth-eased — no stepping, no generic Ken Burns zoom on every
shot) → grade-match toward the mode's measured targets (black point / luma / saturation / warmth)
+ per-shot overrides → transitions (dissolve, dip, cut) → film finish (halation, vignette, grain) → x264.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stock.library import load as load_stock  # noqa: E402

SIZES = {'vertical': (1080, 1920), 'horizontal': (1920, 1080)}
TARGETS = json.loads((ROOT / 'references/00_MASTER_VISUAL_IDENTITY/visual_rules/visual_targets.json').read_text())


def asset_path(a):
    if a.startswith('file:'):
        return ROOT / a[5:]
    return ROOT / load_stock()[a]['file']


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def decode(path, t_in, dur, W, H, fps, headroom, speed=1.0):
    """Frames covering (W,H)*headroom, centre-cropped later by the move. Returns uint8 array generator size."""
    src_dur = dur * speed
    cw, ch = int(W * headroom) // 2 * 2, int(H * headroom) // 2 * 2
    probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', str(path)],
                           capture_output=True, text=True).stdout.strip().split(',')
    sw, sh = int(probe[0]), int(probe[1])
    s = max(cw / sw, ch / sh)
    fw, fh = max(cw, int(round(sw * s)) // 2 * 2), max(ch, int(round(sh * s)) // 2 * 2)
    # scale to the exact size we compute (never let ffmpeg pick its own rounding: a 1 px width mismatch shears the image)
    vf = f"setpts=PTS/{speed},fps={fps},scale={fw}:{fh}:flags=lanczos,format=rgb24"
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{t_in:.3f}', '-t', f'{src_dur:.3f}', '-i', str(path), '-an', '-vf', vf, '-f', 'rawvideo', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (fw * fh * 3)
    frames = np.frombuffer(raw, np.uint8)[: n * fw * fh * 3].reshape(n, fh, fw, 3)
    need = round(dur * fps)
    if n < need:  # pad by holding the last frame (rare: clip shorter than asked)
        frames = np.concatenate([frames, np.repeat(frames[-1:], need - n, 0)])
    return frames[:need]


def move_frame(img, u, W, H, move, frame_x):
    """Sub-pixel virtual camera inside the oversized source frame."""
    fh, fw = img.shape[:2]
    t = move.get('type', 'drift'); a = move.get('amount', .05); dx, dy = move.get('dir', [1, 0])
    e = ease(u) if move.get('ease', True) else u
    base = max(W / fw, H / fh)                    # scale that exactly covers the output
    zoom = 1.0
    if t == 'push':
        zoom = 1 + a * e
    elif t == 'pull':
        zoom = 1 + a * (1 - e)
    sc = base * zoom * 1.0
    # available slack (in source px) for lateral movement / framing
    slack_x = (fw * sc - W) / 2 / sc; slack_y = (fh * sc - H) / 2 / sc
    cx = fw / 2 + (frame_x - .5) * 2 * slack_x * .9
    cy = fh / 2
    if t in ('drift', 'rise'):
        off = (e - .5) * 2
        if t == 'rise':
            dx, dy = 0, -1
        cx += dx * off * slack_x * min(1.0, a * 10)
        cy += dy * off * slack_y * min(1.0, a * 10)
    M = np.array([[sc, 0, W / 2 - sc * cx], [0, sc, H / 2 - sc * cy]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


def measure(frames):
    s = frames[:: max(1, len(frames) // 6)].astype(np.float32) / 255
    l = (.2126 * s[..., 0] + .7152 * s[..., 1] + .0722 * s[..., 2])
    mx, mn = s.max(-1), s.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    return {'p5': float(np.percentile(l, 5)), 'p95': float(np.percentile(l, 95)), 'luma': float(l.mean()), 'sat': float(sat.mean()),
            'warm': float((s[..., 0] - s[..., 2]).mean())}


def grade_params(stats, mode, over):
    """Match a clip toward the mode's targets (centre of each range), clamped so footage isn't mangled."""
    tg = {**TARGETS['global'], **TARGETS[mode]}
    mid = lambda k: sum(tg[k]) / 2
    t_p5 = over.get('black', min(max(stats['p5'], tg['black_point_p5'][0]), mid('black_point_p5')))
    if 'black' in over:  # a look asks for real blacks: allow a stronger levels move
        lo, hi = stats['p5'], max(stats['p95'], stats['p5'] + .05)
        t_p95 = over.get('white', .8)
        gain = float(np.clip((t_p95 - t_p5) / (hi - lo), .7, 3.2)); offset = t_p5 - lo * gain
        luma_after = stats['luma'] * gain + offset
        return {'gain': gain, 'offset': float(offset), 'gamma': float(over.get('gamma', 1.0)), 'sat': float(over.get('saturation', 1.0)),
                'warm': float(over.get('warm', 0.0)), 'tint_shadows': over.get('tint_shadows', [0, 0, 0]),
                'tint_highlights': over.get('tint_highlights', [0, 0, 0]), 'contrast': float(over.get('contrast', 0.0)),
                'clarity': float(over.get('clarity', 0.0)), 'luma_after_levels': float(luma_after)}
    t_p95 = over.get('white', min(max(stats['p95'], .55), tg['white_point_p95'][1] - .08))
    lo, hi = stats['p5'], max(stats['p95'], stats['p5'] + .05)
    gain = np.clip((t_p95 - t_p5) / (hi - lo), .7, 1.6); offset = t_p5 - lo * gain
    luma_after = stats['luma'] * gain + offset
    gamma = float(np.clip(np.log(max(mid('luma_mean'), .05)) / np.log(max(min(luma_after, .95), .05)), .75, 1.35))
    gamma = over.get('gamma', 1 + (gamma - 1) * .6)
    sat = over.get('saturation', float(np.clip(mid('saturation_mean') / max(stats['sat'], .05), .6, 1.25)))
    warm = over.get('warm', float(np.clip((mid('warm_minus_cool') - stats['warm']) * .5, -.06, .06)))
    return {'gain': float(gain), 'offset': float(offset), 'gamma': float(gamma), 'sat': sat, 'warm': warm,
            'tint_shadows': over.get('tint_shadows', [0, 0, 0]), 'tint_highlights': over.get('tint_highlights', [0, 0, 0]),
            'contrast': float(over.get('contrast', 0.0)), 'clarity': float(over.get('clarity', 0.0))}


def apply_grade(img, g):
    x = img.astype(np.float32) / 255
    x = np.clip(x * g['gain'] + g['offset'], 0, 1) ** (1 / g['gamma'])
    l = (.2126 * x[..., 0] + .7152 * x[..., 1] + .0722 * x[..., 2])[..., None]
    x = l + (x - l) * g['sat']
    x[..., 0] += g['warm'] * .5; x[..., 2] -= g['warm'] * .5
    sh = (1 - l) ** 2; hl = l ** 2
    x += sh * np.array(g['tint_shadows'], np.float32) + hl * np.array(g['tint_highlights'], np.float32)
    if g.get('clarity', 0) > 0:  # local contrast: boost luma detail against a large-radius blur
        lum = (.2126 * x[..., 0] + .7152 * x[..., 1] + .0722 * x[..., 2]).astype(np.float32)
        small = cv2.resize(lum, (lum.shape[1] // 4, lum.shape[0] // 4), interpolation=cv2.INTER_AREA)
        blur = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (lum.shape[1], lum.shape[0]), interpolation=cv2.INTER_LINEAR)
        x = x + ((lum - blur) * g['clarity'])[..., None]
    if g.get('contrast', 0) > 0:  # gentle S-curve around mid-grey
        c = g['contrast']; x = np.clip(x, 0, 1); x = x + c * (x - .5) * (1 - np.abs(2 * x - 1))
    return np.clip(x, 0, 1)


def finish(x, f, frame_idx, vign_mask):
    """Film finish on float RGB: halation (red-weighted highlight bloom), vignette, luma-aware grain."""
    if f.get('halation', 0) > 0:
        hi = np.clip(x - .72, 0, 1)
        small = cv2.resize(hi, (x.shape[1] // 8, x.shape[0] // 8), interpolation=cv2.INTER_AREA)
        blur = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (x.shape[1], x.shape[0]), interpolation=cv2.INTER_LINEAR)
        x = x + blur * np.array([1.0, .55, .35], np.float32) * f['halation']
    x = x * vign_mask[..., None]
    if f.get('grain', 0) > 0:
        rng = np.random.default_rng(frame_idx)
        n = rng.standard_normal((x.shape[0] // 2, x.shape[1] // 2), np.float32)
        n = cv2.resize(n, (x.shape[1], x.shape[0]), interpolation=cv2.INTER_LINEAR)
        l = x.mean(-1, keepdims=True)
        x = x + n[..., None] * f['grain'] * (1.2 - l)
    if f.get('letterbox', 0) > 0:
        b = int(x.shape[0] * f['letterbox']); x[:b] = 0; x[-b:] = 0
    return np.clip(x * 255 + .5, 0, 255).astype(np.uint8)


def render(edl_path, out, preview=False):
    edl = json.loads(Path(edl_path).read_text())
    W, H = SIZES[edl.get('format', 'vertical')]
    if preview:
        W, H = W // 2, H // 2
    fps = edl.get('fps', 30); mode = edl.get('mode', 'peaceful'); fin = edl.get('finish', {})
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx / W - .5) * (W / max(W, H))) ** 2 + ((yy / H - .5) * (H / max(W, H))) ** 2) * 2
    vign = (1 - fin.get('vignette', .2) * np.clip((r - .35) / .9, 0, 1) ** 1.6).astype(np.float32)
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'veryfast' if preview else 'slow', '-crf', '23' if preview else '17', '-tune', 'grain',
                            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    deftr = edl.get('transition', {'type': 'dissolve', 'dur': .6})
    log, fidx, tail = [], 0, None   # tail: frames of the previous shot that overlap the next (for dissolves)
    shots = edl['shots']
    for si, sh in enumerate(shots):
        tr = sh.get('transition', deftr) if si > 0 else {'type': 'cut', 'dur': 0}
        ov = round(tr.get('dur', 0) * fps) if tr['type'] in ('dissolve', 'dip') else 0
        nxt = shots[si + 1].get('transition', deftr) if si + 1 < len(shots) else {'type': 'cut'}
        ov_next = round(nxt.get('dur', 0) * fps) if nxt['type'] in ('dissolve', 'dip') else 0
        n_total = round(sh['dur'] * fps) + ov_next   # this shot also feeds the next transition
        mv = sh.get('move', {'type': 'drift', 'amount': .04})
        headroom = 1.0 + max(mv.get('amount', .04), .03) * 1.6 + (.0 if mv.get('type') == 'static' else .04)
        frames = decode(asset_path(sh['asset']), sh.get('in', 0), n_total / fps, W, H, fps, headroom, sh.get('speed', 1.0))
        from edit.looks import resolve as resolve_look
        g = grade_params(measure(frames), mode, resolve_look(sh))
        log.append({'shot': si, 'look': sh.get('look'), 'asset': sh['asset'], 'in': sh.get('in', 0), 'dur': sh['dur'], 'move': mv, 'grade': {k: (round(v, 3) if isinstance(v, float) else v) for k, v in g.items()}})
        out_frames = []
        for k in range(n_total):
            img = move_frame(frames[k], k / max(n_total - 1, 1), W, H, mv, sh.get('frame_x', .5))
            out_frames.append(apply_grade(img, g))
        # transition in
        for k in range(len(out_frames) - ov_next):
            x = out_frames[k]
            if tail is not None and k < len(tail):
                a = (k + 1) / (len(tail) + 1)
                if tr['type'] == 'dissolve':
                    x = tail[k] * (1 - a) + x * a
                elif tr['type'] == 'dip':
                    col = np.array(tr.get('color', [0, 0, 0]), np.float32)
                    x = (tail[k] * (1 - 2 * a) + col * 2 * a) if a < .5 else (col * (2 - 2 * a) + x * (2 * a - 1))
            enc.stdin.write(finish(x, fin, fidx, vign).tobytes()); fidx += 1
        tail = out_frames[len(out_frames) - ov_next:] if ov_next else None
    enc.stdin.close(); enc.wait()
    Path(out).with_suffix('.edit_log.json').write_text(json.dumps(log, indent=1))
    return fidx / fps


if __name__ == '__main__':
    import time
    t = time.time()
    d = render(sys.argv[1], sys.argv[2], preview='--preview' in sys.argv)
    print(f'rendered {d:.2f}s of picture in {time.time() - t:.0f}s -> {sys.argv[2]}')
