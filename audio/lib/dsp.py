"""Liminal Worlds — procedural audio toolkit.

Everything is synthesised from first principles (noise, oscillators, filters, convolution
reverb) so every sound in the channel is original and legally ours. All randomness is seeded.
Signals are float32 numpy arrays; stereo is shape (n, 2). Sample rate is 48 kHz throughout.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000


# ----------------------------------------------------------------------------- basics
def secs(n: float) -> int:
    return int(round(n * SR))


def t_axis(dur: float) -> np.ndarray:
    return np.arange(secs(dur)) / SR


def silence(dur: float, ch: int = 2) -> np.ndarray:
    return np.zeros((secs(dur), ch), np.float32) if ch > 1 else np.zeros(secs(dur), np.float32)


def rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def white(dur: float, seed: int = 0) -> np.ndarray:
    return rng(seed).standard_normal(secs(dur)).astype(np.float32)


def pink(dur: float, seed: int = 0) -> np.ndarray:
    n = secs(dur)
    x = rng(seed).standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1]
    X /= np.sqrt(f)
    y = np.fft.irfft(X, n)
    return (y / (np.std(y) + 1e-9)).astype(np.float32)


def brown(dur: float, seed: int = 0) -> np.ndarray:
    y = np.cumsum(rng(seed).standard_normal(secs(dur)))
    y = signal.sosfilt(signal.butter(1, 8, 'hp', fs=SR, output='sos'), y)
    return (y / (np.std(y) + 1e-9)).astype(np.float32)


# ---------------------------------------------------------------------------- filters
def _sos(kind, f, order=2):
    return signal.butter(order, f, kind, fs=SR, output='sos')


def lp(x, f, order=2):
    return signal.sosfilt(_sos('lowpass', f, order), x, axis=0).astype(np.float32)


def hp(x, f, order=2):
    return signal.sosfilt(_sos('highpass', f, order), x, axis=0).astype(np.float32)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(_sos('bandpass', [lo, hi], order), x, axis=0).astype(np.float32)


def peak(x, f, q=4.0, gain_db=6.0):
    b, a = signal.iirpeak(f, q, fs=SR)
    y = signal.lfilter(b, a, x, axis=0)
    g = 10 ** (gain_db / 20) - 1
    return (x + g * y).astype(np.float32)


def tv_lowpass(x, cutoff, block=256):
    """Time-varying one-pole lowpass; cutoff is an array (Hz) per sample (mono x)."""
    y = np.empty_like(x)
    z = 0.0
    a_all = np.exp(-2 * np.pi * np.asarray(cutoff) / SR)
    for i in range(0, len(x), block):
        a = float(np.mean(a_all[i:i + block]))
        seg = x[i:i + block]
        out, zf = signal.lfilter([1 - a], [1, -a], seg, zi=[z * a])
        y[i:i + block] = out
        z = out[-1] if len(out) else z
    return y


# ---------------------------------------------------------------------- envelopes etc
def env_ar(n, attack, release, curve=3.0):
    a = secs(attack)
    e = np.ones(n, np.float32)
    if a > 0:
        e[:a] = np.linspace(0, 1, a) ** 2
    r = min(secs(release), n)
    if r > 0:
        e[-r:] *= np.linspace(1, 0, r) ** curve
    return e


def exp_decay(n, tau):
    return np.exp(-np.arange(n) / (tau * SR)).astype(np.float32)


def fade(x, fin=0.0, fout=0.0):
    x = x.copy()
    n = len(x)
    if fin > 0:
        k = min(secs(fin), n)
        ramp = np.sin(np.linspace(0, np.pi / 2, k)) ** 2
        x[:k] = (x[:k].T * ramp).T
    if fout > 0:
        k = min(secs(fout), n)
        ramp = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
        x[-k:] = (x[-k:].T * ramp).T
    return x


def automation(dur, points, curve='smooth'):
    """points: [(time, value), ...] -> per-sample gain curve."""
    t = t_axis(dur)
    ts, vs = zip(*points)
    if curve == 'linear':
        return np.interp(t, ts, vs).astype(np.float32)
    # smoothstep between keyframes (vectorised)
    idx = np.clip(np.searchsorted(ts, t) - 1, 0, len(ts) - 2)
    t0 = np.array(ts)[idx]; t1 = np.array(ts)[idx + 1]
    v0 = np.array(vs)[idx]; v1 = np.array(vs)[idx + 1]
    u = np.clip((t - t0) / np.maximum(t1 - t0, 1e-9), 0, 1)
    u = u * u * (3 - 2 * u)
    out = v0 + (v1 - v0) * u
    out[t < ts[0]] = vs[0]
    out[t > ts[-1]] = vs[-1]
    return out.astype(np.float32)


def db(x):
    return 10 ** (x / 20)


# ------------------------------------------------------------------------- stereo/mix
def to_stereo(x, pan=0.0, width=0.0):
    """Equal-power pan for mono; optional Haas-style width via tiny decorrelated delay."""
    if x.ndim == 2:
        return x
    l = math.cos((pan + 1) * math.pi / 4)
    r = math.sin((pan + 1) * math.pi / 4)
    st = np.stack([x * l, x * r], axis=1)
    if width > 0:
        d = int(width * 0.012 * SR)
        st[d:, 1] = st[d:, 1] * 0.7 + st[:-d, 1] * 0.3 if d > 0 else st[:, 1]
    return st.astype(np.float32)


def place(bus, clip, at, gain=1.0):
    """Mix clip into bus at time `at` (seconds); handles bounds."""
    i = secs(at)
    if i >= len(bus):
        return bus
    if clip.ndim == 1 and bus.ndim == 2:
        clip = to_stereo(clip)
    j = min(len(bus), i + len(clip))
    if i < 0:
        clip = clip[-i:]
        i = 0
        j = min(len(bus), len(clip))
    bus[i:j] += clip[: j - i] * gain
    return bus


def fit(x, n):
    if len(x) >= n:
        return x[:n]
    pad = np.zeros((n - len(x),) + x.shape[1:], x.dtype)
    return np.concatenate([x, pad])


def normalize_peak(x, peak_db=-1.0):
    p = np.max(np.abs(x)) + 1e-9
    return (x * (db(peak_db) / p)).astype(np.float32)


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-12)


def gain_to_rms(x, target_db):
    return (x * db(target_db - rms_db(x))).astype(np.float32)


# --------------------------------------------------------------------------- reverb
def make_ir(rt60=2.5, predelay=0.02, damp_hz=6000, early=8, size=1.0, seed=1, brightness_decay=True):
    """Synthetic stereo impulse response: early reflections + decorrelated exponential tail
    whose high frequencies decay faster (air/material absorption)."""
    n = secs(rt60 * 1.3 + predelay)
    r = rng(seed)
    ir = np.zeros((n, 2), np.float32)
    pd = secs(predelay)
    # early reflections
    for k in range(early):
        t = pd + secs(r.uniform(0.003, 0.06) * size)
        if t < n:
            ir[t, 0] += r.uniform(.2, .6) * (1 if r.random() > .5 else -1)
            ir[min(n - 1, t + secs(r.uniform(0, .004))), 1] += r.uniform(.2, .6) * (1 if r.random() > .5 else -1)
    tail_n = n - pd
    tail = r.standard_normal((tail_n, 2)).astype(np.float32)
    decay = np.exp(-6.9078 * np.arange(tail_n) / (rt60 * SR)).astype(np.float32)
    tail *= decay[:, None]
    if brightness_decay:
        # split into bands with different decay: high band decays ~2.2x faster
        hi = hp(tail, damp_hz * .5)
        lo = tail - hi
        hi *= np.exp(-6.9078 * np.arange(tail_n) / (rt60 * .45 * SR))[:, None]
        tail = lo + hi
    tail = lp(tail, damp_hz)
    # soft onset
    on = min(secs(.012 * size), tail_n)
    tail[:on] *= np.linspace(0, 1, on)[:, None]
    ir[pd:] += tail * .5
    ir /= np.sqrt(np.sum(ir ** 2) / 2) + 1e-9
    return ir


def reverb(x, ir, wet=0.3, dry=1.0):
    st = to_stereo(x) if x.ndim == 1 else x
    out = np.zeros((len(st) + len(ir) - 1, 2), np.float32)
    for c in range(2):
        out[:, c] = signal.fftconvolve(st[:, c] if st.shape[1] > 1 else st[:, 0], ir[:, c])
    out = out[: len(st)]
    return (st * dry + out * wet).astype(np.float32)


def reverb_full(x, ir, wet=0.3, dry=1.0):
    """Like reverb() but keeps the full tail (len(x) + len(ir))."""
    st = to_stereo(x) if x.ndim == 1 else x
    n = len(st) + len(ir) - 1
    out = np.zeros((n, 2), np.float32)
    for c in range(2):
        out[:, c] = signal.fftconvolve(st[:, c], ir[:, c])
    res = out * wet
    res[: len(st)] += st * dry
    return res.astype(np.float32)


# ------------------------------------------------------------------------- synthesis
def osc(freq, dur, kind='sine', phase=0.0, seed=0):
    """freq can be scalar or per-sample array (for glides/vibrato)."""
    n = secs(dur)
    f = np.broadcast_to(np.asarray(freq, np.float64), (n,))
    ph = 2 * np.pi * np.cumsum(f) / SR + phase
    if kind == 'sine':
        y = np.sin(ph)
    elif kind == 'tri':
        y = 2 / np.pi * np.arcsin(np.sin(ph))
    elif kind == 'saw':  # band-limited-ish additive saw
        y = np.zeros(n)
        fmax = float(np.max(f))
        for k in range(1, max(2, int(16000 / max(fmax, 1)))):
            y += np.sin(k * ph) / k
            if k > 24:
                break
        y *= 2 / np.pi
    elif kind == 'square':
        y = np.zeros(n)
        fmax = float(np.max(f))
        for k in range(1, max(2, int(16000 / max(fmax, 1))), 2):
            y += np.sin(k * ph) / k
            if k > 31:
                break
        y *= 4 / np.pi
    else:
        raise ValueError(kind)
    return y.astype(np.float32)


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def pad_voice(freq, dur, seed=0, detune=0.08, bright=1400, attack=1.5, release=2.0, kind='saw'):
    """Warm, slowly moving analogue-style pad note (stereo)."""
    r = rng(seed)
    n = secs(dur)
    t = np.arange(n) / SR
    out = np.zeros((n, 2), np.float32)
    for v in range(4):
        cents = (v - 1.5) * detune * 10 + r.uniform(-2, 2)
        drift = 1 + 0.0015 * np.sin(2 * np.pi * r.uniform(.05, .2) * t + r.uniform(0, 6))
        f = freq * 2 ** (cents / 1200) * drift
        y = osc(f, dur, kind, phase=r.uniform(0, 6.28))
        pan = (v / 3 - .5) * 1.4
        out += to_stereo(y, pan) * .25
    cut = bright * (1 + .35 * np.sin(2 * np.pi * .07 * t + r.uniform(0, 6)))
    out[:, 0] = tv_lowpass(out[:, 0], cut)
    out[:, 1] = tv_lowpass(out[:, 1], cut * 1.03)
    out = lp(out, bright * 1.6)
    e = env_ar(n, attack, release, curve=2)
    return (out * e[:, None]).astype(np.float32)


def bell(freq, dur=4.0, seed=0, bright=1.0):
    """Soft glassy bell / celesta-like tone (inharmonic partials, exponential decays)."""
    n = secs(dur)
    t = np.arange(n) / SR
    partials = [(1, 1.0, 1.0), (2.01, .45, .6), (3.0, .2, .45), (4.17, .12 * bright, .3), (5.43, .06 * bright, .2), (0.5, .15, 1.2)]
    y = np.zeros(n)
    for ratio, amp, tau in partials:
        y += amp * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t / (tau * dur * .35))
    a = min(secs(.004), n)
    y[:a] *= np.linspace(0, 1, a)
    return (y * .5).astype(np.float32)


def chirp(f0, f1, dur, seed=0):
    n = secs(dur)
    f = np.geomspace(f0, f1, n)
    y = osc(f, dur, 'sine')
    return (y * env_ar(n, dur * .15, dur * .6)).astype(np.float32)


def bird_call(seed=0):
    """A short original songbird phrase from FM-modulated chirps."""
    r = rng(seed)
    parts = []
    for i in range(r.integers(2, 6)):
        f0 = r.uniform(2600, 4800)
        f1 = f0 * r.uniform(.7, 1.4)
        d = r.uniform(.05, .16)
        c = chirp(f0, f1, d)
        t = np.arange(len(c)) / SR
        c *= (1 + .5 * np.sin(2 * np.pi * r.uniform(30, 80) * t))
        parts.append(c)
        parts.append(np.zeros(secs(r.uniform(.03, .12)), np.float32))
    return np.concatenate(parts) * .35


def droplet(seed=0, f=None):
    """Water drip 'plink': resonant pitch-rising bubble."""
    r = rng(seed)
    f0 = f or r.uniform(900, 1800)
    dur = .12
    n = secs(dur)
    t = np.arange(n) / SR
    freq = f0 * (1 + 2.2 * t / dur)
    y = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / .022)
    return (y * .6).astype(np.float32)


def footstep(surface='carpet', seed=0):
    r = rng(seed)
    if surface == 'carpet':
        n = white(.18, seed)
        y = lp(n, r.uniform(500, 800), 2) * exp_decay(len(n), .03)
        thump = osc(r.uniform(70, 95), .18) * exp_decay(secs(.18), .025)
        return (y * .8 + thump * .6).astype(np.float32)
    if surface == 'tile':
        n = white(.25, seed)
        y = bp(n, 1500, 7000) * exp_decay(len(n), .012) * 1.2
        y += lp(white(.25, seed + 1), 900) * exp_decay(len(n), .03) * .5
        return y.astype(np.float32)
    if surface == 'wet':
        n = white(.3, seed)
        y = bp(n, 800, 5000) * exp_decay(len(n), .05) * (1 + .6 * np.sin(np.arange(len(n)) / SR * 2 * np.pi * 40))
        return y.astype(np.float32)
    raise ValueError(surface)


def whoosh(dur=1.6, seed=0, lo=300, hi=3500, rise=0.6):
    """Air movement: band-limited noise with a swelling filter (transition element)."""
    n = secs(dur)
    x = pink(dur, seed)
    t = np.arange(n) / n
    peak_at = rise
    shape = np.where(t < peak_at, (t / peak_at) ** 2, ((1 - t) / (1 - peak_at)) ** 1.5)
    cut = lo + (hi - lo) * shape
    y = tv_lowpass(x, cut)
    y = hp(y, lo * .5)
    return (y * shape).astype(np.float32)


def write(path, x, sr=SR):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.clip(x, -1, 1), sr, subtype='PCM_24')


def read(path):
    x, sr = sf.read(str(path), always_2d=True, dtype='float32')
    if sr != SR:
        g = math.gcd(sr, SR)
        x = signal.resample_poly(x, SR // g, sr // g, axis=0).astype(np.float32)
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return x


def load_json(p):
    return json.loads(Path(p).read_text())


def sidechain_duck(music, key, depth_db=-9.0, attack=.08, release=.6, thresh=0.01):
    """Duck `music` while `key` (voice) is present. Envelope follower on key."""
    k = np.abs(key if key.ndim == 1 else key.mean(axis=1))
    win = secs(.02)
    k = np.convolve(k, np.ones(win) / win, mode='same')
    on = (k > thresh).astype(np.float32)
    # smooth gate with attack/release one-pole
    g = np.empty_like(on)
    z = 0.0
    a_att = math.exp(-1 / (attack * SR))
    a_rel = math.exp(-1 / (release * SR))
    # vectorised approximation: process in blocks
    blk = 128
    for i in range(0, len(on), blk):
        target = on[i:i + blk].max()
        a = a_att if target > z else a_rel
        a_b = a ** blk
        z = target + (z - target) * a_b
        g[i:i + blk] = z
    gain = 1 + (db(depth_db) - 1) * g
    return (music * gain[:, None]).astype(np.float32), gain


def save_stems(out_dir, stems: dict, master_gain_db=0.0):
    """Write each stem and a summed mix (peak-safe). Returns mix."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n = max(len(s) for s in stems.values())
    mix = np.zeros((n, 2), np.float32)
    for name, s in stems.items():
        s = fit(to_stereo(s) if s.ndim == 1 else s, n)
        write(out_dir / f'stem_{name}.wav', s)
        mix += s
    mix *= db(master_gain_db)
    # gentle safety limiter (soft clip above -1 dBFS)
    lim = db(-1.0)
    over = np.abs(mix) > lim
    mix[over] = np.sign(mix[over]) * (lim + (1 - lim) * np.tanh((np.abs(mix[over]) - lim) / (1 - lim)))
    write(out_dir / 'mix.wav', mix)
    return mix
