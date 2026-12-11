"""Per-cue and per-bus processing. A processing spec is a list of steps (JSON-friendly), e.g.

  [{"hp": 80}, {"lp": 6000}, {"eq": [[3200, 2.0, 1.0]]}, {"comp": {"threshold": -20, "ratio": 3}},
   {"pitch": -2}, {"stretch": 1.25}, {"delay": {"time": .32, "feedback": .3, "mix": .2}},
   {"denoise": .8}, {"gain": -3}, {"width": .6}, {"limit": -1}]

Pedalboard (Spotify, GPL-3) does EQ/dynamics/delay/pitch/time-stretch; convolution reverb uses our
synthetic room IRs (rooms.py); noise reduction uses noisereduce (MIT).
"""
from __future__ import annotations

import numpy as np
import pedalboard as pb

from audio.lib.dsp import SR, to_stereo, reverb, fit, secs, automation, db
from audio.studio import rooms


def limiter(x, ceiling_db=-1.5, lookahead=.004, release=.12):
    """Look-ahead brickwall limiter on a 4x-oversampled peak detector (true-peak aware). No makeup gain."""
    from scipy import ndimage, signal as sg
    c = 10 ** (ceiling_db / 20)
    det = np.max(np.abs(sg.resample_poly(x, 4, 1, axis=0)), axis=1).reshape(-1, 4).max(axis=1)[:len(x)]
    det = np.pad(det, (0, len(x) - len(det)), mode='edge')
    g = np.minimum(1.0, c / np.maximum(det, 1e-9))
    L = max(1, int(lookahead * SR))
    gmin = ndimage.minimum_filter1d(g, size=2 * L + 1, mode='nearest')
    a = np.exp(-1 / (release * SR))
    smooth = sg.lfilter([1 - a], [1, -a], gmin, zi=[gmin[0] * a])[0]
    gain = np.minimum(smooth, gmin)
    return (x * gain[:, None]).astype(np.float32)


def _board(x, plugins):
    if not plugins:
        return x
    y = pb.Pedalboard(plugins)(x.T.astype(np.float32), SR)
    return y.T


def process(x: np.ndarray, steps: list | None) -> np.ndarray:
    """x: (n, 2) float32. Returns processed (n', 2)."""
    x = to_stereo(x) if x.ndim == 1 else x
    for st in steps or []:
        (k, v), = st.items()
        if k == 'hp':
            x = _board(x, [pb.HighpassFilter(cutoff_frequency_hz=float(v))])
        elif k == 'lp':
            x = _board(x, [pb.LowpassFilter(cutoff_frequency_hz=float(v))])
        elif k == 'eq':  # list of [freq, gain_db, q]
            x = _board(x, [pb.PeakFilter(cutoff_frequency_hz=f, gain_db=g, q=q) for f, g, q in v])
        elif k == 'lowshelf':
            x = _board(x, [pb.LowShelfFilter(cutoff_frequency_hz=v[0], gain_db=v[1])])
        elif k == 'highshelf':
            x = _board(x, [pb.HighShelfFilter(cutoff_frequency_hz=v[0], gain_db=v[1])])
        elif k == 'comp':
            x = _board(x, [pb.Compressor(threshold_db=v.get('threshold', -18), ratio=v.get('ratio', 3),
                                         attack_ms=v.get('attack', 10), release_ms=v.get('release', 120))])
            x = x * db(v.get('makeup', 0))
        elif k == 'limit':  # ceiling dBTP (own limiter: pedalboard's JUCE Limiter adds makeup gain)
            x = limiter(x, float(v))
        elif k == 'pitch':
            x = _board(x, [pb.PitchShift(semitones=float(v))])
        elif k == 'stretch':  # >1 = longer
            y = pb.time_stretch(x.T.astype(np.float32), SR, stretch_factor=1 / float(v))
            x = y.T
        elif k == 'delay':
            x = _board(x, [pb.Delay(delay_seconds=v.get('time', .3), feedback=v.get('feedback', .3), mix=v.get('mix', .2))])
        elif k == 'chorus':
            x = _board(x, [pb.Chorus(rate_hz=v.get('rate', .3), depth=v.get('depth', .25), mix=v.get('mix', .3))])
        elif k == 'distortion':
            x = _board(x, [pb.Distortion(drive_db=float(v))])
        elif k == 'denoise':
            import noisereduce as nr
            x = np.stack([nr.reduce_noise(y=x[:, c], sr=SR, prop_decrease=float(v), stationary=True) for c in range(2)], 1)
        elif k == 'gain':
            x = x * db(float(v))
        elif k == 'width':
            mid = x.mean(1, keepdims=True); x = mid + (x - mid) * float(v)
        elif k == 'reverse':
            x = x[::-1].copy()
        elif k == 'room':  # {"room": "pool_hall"} or {"room": {"name":..., "wet":..}}
            spec = v if isinstance(v, dict) else {'name': v}
            r = rooms.ROOMS[spec['name']]
            wet = spec.get('wet', r.wet)
            tail = reverb(x, rooms.ir(r.name, spec.get('seed', 1)), wet=1.0, dry=0.0)
            tail = _board(tail, [pb.HighpassFilter(cutoff_frequency_hz=r.hp_hz)])
            x = x * spec.get('dry', 1.0) + tail * wet
        else:
            raise ValueError(f'unknown fx step {k}')
    return x.astype(np.float32)


def pan(x: np.ndarray, p: float) -> np.ndarray:
    """Equal-power balance on a stereo signal (p -1..1)."""
    x = to_stereo(x) if x.ndim == 1 else x
    l = np.cos((p + 1) * np.pi / 4) * np.sqrt(2); r = np.sin((p + 1) * np.pi / 4) * np.sqrt(2)
    return np.stack([x[:, 0] * l, x[:, 1] * r], 1).astype(np.float32)


def fades(x, fin=0.0, fout=0.0, shape='equal_power'):
    x = x.copy(); n = len(x)
    for length, sl, up in ((fin, slice(0, None), True), (fout, slice(None), False)):
        k = min(secs(length), n)
        if k <= 0:
            continue
        r = np.linspace(0, 1, k)
        g = np.sin(r * np.pi / 2) if shape == 'equal_power' else r
        if up:
            x[:k] *= g[:, None]
        else:
            x[-k:] *= g[::-1][:, None]
    return x


def loop_to(x, n, xfade=1.0):
    """Extend a clip to n samples by looping with equal-power crossfades (seamless beds)."""
    x = to_stereo(x) if x.ndim == 1 else x
    if len(x) >= n:
        return x[:n]
    xf = min(secs(xfade), len(x) // 3)
    out = x.copy()
    while len(out) < n:
        a = out[-xf:]; b = x[:xf]
        r = np.linspace(0, 1, xf)[:, None]
        mixed = a * np.cos(r * np.pi / 2) + b * np.sin(r * np.pi / 2)
        out = np.concatenate([out[:-xf], mixed, x[xf:]])
    return out[:n]


def apply_automation(x, dur, points):
    """points: [[t, gain_db], ...] relative to the clip start."""
    if not points:
        return x
    g = automation(len(x) / SR, [(t, db(v)) for t, v in points])
    return x * fit(g, len(x))[:, None]
