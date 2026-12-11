"""Procedural sound recipes — original synthesis, fully owned, no model required.

Every recipe: f(seconds, seed, intensity=1.0, pitch=1.0, **texture) -> mono float32 at 48 kHz.
They are the commercial-safe fallback for every sound class and the precise tool for sounds
that must be tightly synchronised (footsteps, flicker clicks, relays).
"""
from __future__ import annotations

import numpy as np

from audio.lib import dsp
from audio.lib.dsp import SR, secs, white, pink, brown, lp, hp, bp, osc, exp_decay, rng, tv_lowpass, place


def _n(seconds):
    return secs(seconds)


def footsteps(seconds, seed=0, intensity=1.0, pitch=1.0, surface='carpet', rate=1.8, jitter=.04):
    out = np.zeros(_n(seconds), np.float32); r = rng(seed)
    t = .1
    i = 0
    while t < seconds - .3:
        s = dsp.footstep(surface, seed=seed * 100 + i) * r.uniform(.75, 1.0)
        place(out, s, t)
        t += 1 / rate + r.uniform(-jitter, jitter); i += 1
    return out * intensity


def door(seconds=2.5, seed=0, intensity=1.0, pitch=1.0, action='close', material='wood'):
    r = rng(seed); n = _n(seconds); out = np.zeros(n, np.float32)
    # handle / latch click
    latch = hp(white(.05, seed), 1500) * exp_decay(secs(.05), .006) * .5
    place(out, latch, .05)
    if action in ('open', 'open_close'):
        creak_t = np.arange(secs(1.1)) / SR
        f = (240 + 120 * np.sin(2 * np.pi * .9 * creak_t)) * pitch
        creak = bp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * (.5 + .5 * np.sin(2 * np.pi * 7 * creak_t)), 300, 2600) * .08 * np.hanning(len(creak_t))
        place(out, creak.astype(np.float32), .12)
    if action in ('close', 'open_close'):
        at = .2 if action == 'close' else 1.4
        body_f = (95 if material == 'wood' else 160) * pitch
        thud = lp(white(.6, seed + 1), 700) * exp_decay(secs(.6), .05) + osc(body_f, .6) * exp_decay(secs(.6), .09) * .7
        place(out, (thud * .9).astype(np.float32), at)
        place(out, hp(white(.04, seed + 2), 2500) * exp_decay(secs(.04), .004) * .4, at + .01)
    return out * intensity


def fluorescent(seconds, seed=0, intensity=1.0, pitch=1.0, mains=60.0, buzz=.012, instability=0.0):
    t = dsp.t_axis(seconds); r = rng(seed)
    f0 = mains * pitch
    drift = 1 + .0015 * np.sin(2 * np.pi * .07 * t + seed)
    y = np.zeros_like(t)
    for k, a in [(1, .35), (2, 1.0), (3, .28), (4, .22), (6, .08), (8, .05)]:
        y += a * np.sin(2 * np.pi * f0 * k * np.cumsum(drift) / SR + seed * k)
    b = np.abs(np.sin(2 * np.pi * f0 * t)) ** 6
    y = y * .06 + bp(b - b.mean(), 1800, 7000) * buzz * 2.2
    if instability > 0:  # unstable ballast: random dropouts & crackle
        g = np.ones_like(t)
        for _ in range(int(seconds * instability * 3)):
            c = r.uniform(0, seconds); w = r.uniform(.02, .25)
            g[(t > c) & (t < c + w)] *= r.uniform(.05, .6)
        g = lp(g.astype(np.float32), 60)
        y = y * g + hp(white(seconds, seed + 9), 3000) * (r.random(len(t)) > .9996) * .3
    return (y * intensity).astype(np.float32)


def interference(seconds, seed=0, intensity=1.0, pitch=1.0):
    """Electrical interference: buzzing bursts, mains-modulated static."""
    t = dsp.t_axis(seconds); r = rng(seed)
    static = bp(white(seconds, seed), 800, 9000)
    am = (np.abs(np.sin(2 * np.pi * 60 * pitch * t)) ** 4) * (lp((r.random(len(t)) > .5).astype(np.float32), 8) > .5)
    return (static * am * .25 * intensity).astype(np.float32)


def ventilation(seconds, seed=0, intensity=1.0, pitch=1.0, size=1.0):
    t = dsp.t_axis(seconds)
    air = bp(pink(seconds, seed), 90 * pitch, 900 * pitch) * .25
    rumble = lp(brown(seconds, seed + 1), 120 * pitch) * .4
    fan = osc(29 * pitch, seconds) * .03 * (1 + .2 * np.sin(2 * np.pi * .13 * t))
    return ((air + rumble * size + fan) * .25 * intensity).astype(np.float32)


def water_lapping(seconds, seed=0, intensity=1.0, pitch=1.0, density=1.0):
    out = np.zeros(_n(seconds), np.float32); r = rng(seed); t = .2
    while t < seconds:
        d = r.uniform(.5, 1.3); n = secs(d)
        g = bp(white(d, int(t * 100) + seed), 250 * pitch, 1600 * pitch) * np.sin(np.linspace(0, np.pi, n)) ** 3
        g *= 1 + .7 * np.sin(np.linspace(0, r.uniform(6, 14) * np.pi, n))
        place(out, g * r.uniform(.3, .7), t)
        t += r.uniform(.4, 1.1) / density
    return out * intensity * .2


def water_flow(seconds, seed=0, intensity=1.0, pitch=1.0):
    t = dsp.t_axis(seconds)
    x = bp(white(seconds, seed), 400 * pitch, 6000 * pitch)
    x = x * (1 + .5 * lp(white(seconds, seed + 1), 6) * 8)
    return (x * .08 * intensity).astype(np.float32)


def drips(seconds, seed=0, intensity=1.0, pitch=1.0, rate=.4):
    out = np.zeros(_n(seconds), np.float32); r = rng(seed); t = r.uniform(.2, 1.0)
    while t < seconds - .2:
        place(out, dsp.droplet(int(t * 1000) + seed, r.uniform(900, 1800) * pitch) * r.uniform(.4, 1), t)
        t += r.exponential(1 / rate)
    return out * intensity * .4


def birds_distant(seconds, seed=0, intensity=1.0, pitch=1.0, density=.25):
    out = np.zeros(_n(seconds), np.float32); r = rng(seed); t = r.uniform(.2, 2)
    while t < seconds - 1:
        place(out, dsp.bird_call(int(t * 10) + seed) * r.uniform(.4, 1), t)
        t += r.exponential(1 / density)
    return lp(out, 2600 * pitch) * intensity


def wind(seconds, seed=0, intensity=1.0, pitch=1.0, gust=.13):
    t = dsp.t_axis(seconds)
    x = pink(seconds, seed)
    cut = (500 + 400 * (1 + np.sin(2 * np.pi * gust * t)) + 300 * np.sin(2 * np.pi * .041 * t + 1)) * pitch
    return (hp(tv_lowpass(x, cut), 60) * .09 * intensity).astype(np.float32)


def rumble(seconds, seed=0, intensity=1.0, pitch=1.0):
    t = dsp.t_axis(seconds)
    x = lp(brown(seconds, seed), 70 * pitch) + osc(36.7 * pitch, seconds) * .3 * (1 + .3 * np.sin(2 * np.pi * .05 * t))
    return (x * .2 * intensity).astype(np.float32)


def distant_impact(seconds=4.0, seed=0, intensity=1.0, pitch=1.0):
    n = _n(seconds)
    hit = lp(white(seconds, seed), 350 * pitch) * exp_decay(n, .18) + osc(48 * pitch, seconds) * exp_decay(n, .35) * .6
    return (lp(hit, 500) * .5 * intensity).astype(np.float32)


def pipe_knock(seconds=3.0, seed=0, intensity=1.0, pitch=1.0, knocks=3):
    out = np.zeros(_n(seconds), np.float32); r = rng(seed); t = .1
    for k in range(knocks):
        f = r.uniform(180, 420) * pitch
        ring = osc(f, .6) * exp_decay(secs(.6), .08) + osc(f * 2.7, .6) * exp_decay(secs(.6), .03) * .4
        place(out, ring * .4, t); t += r.uniform(.12, .5)
    return out * intensity


def elevator_machinery(seconds, seed=0, intensity=1.0, pitch=1.0):
    t = dsp.t_axis(seconds)
    motor = osc(48 * pitch, seconds, 'saw') * .05 + osc(96 * pitch, seconds) * .03
    whine = osc(820 * pitch * (1 + .01 * np.sin(2 * np.pi * .3 * t)), seconds) * .006
    cable = bp(pink(seconds, seed), 200, 1500) * .05 * (1 + .5 * np.sin(2 * np.pi * 1.1 * t))
    clunks = pipe_knock(seconds, seed, .6, .5, knocks=max(1, int(seconds / 3)))
    return ((motor + whine + cable) * intensity + clunks * .5 * intensity).astype(np.float32)


def murmur(seconds, seed=0, intensity=1.0, pitch=1.0, voices=6):
    """Distant, indistinct human presence: formant-shaped noise 'walla' — unintelligible by design."""
    out = np.zeros(_n(seconds), np.float32); r = rng(seed)
    formants = [(520, 1190), (730, 1090), (300, 870), (570, 840), (440, 1020), (270, 2290)]
    for v in range(voices):
        t = r.uniform(0, 1)
        f0 = r.uniform(95, 210) * pitch
        while t < seconds - .3:
            d = r.uniform(.12, .35); n = secs(d)
            f1, f2 = formants[r.integers(len(formants))]
            src = np.sign(np.sin(2 * np.pi * f0 * (1 + .04 * r.standard_normal()) * np.arange(n) / SR)) * .3 + white(d, int(t * 1000) + v) * .3
            syl = (bp(src, f1 * .8, f1 * 1.2) + bp(src, f2 * .85, f2 * 1.15) * .6) * np.hanning(n)
            place(out, syl.astype(np.float32) * r.uniform(.3, 1), t)
            t += d + r.uniform(.02, .2) + (r.uniform(.4, 1.5) if r.random() < .15 else 0)
    return lp(out, 1800) * intensity * .5


def room_tone(seconds, seed=0, intensity=1.0, pitch=1.0, lo=60, hi=700):
    return (bp(pink(seconds, seed), lo * pitch, hi * pitch) * .05 * intensity).astype(np.float32)


RECIPES = {f.__name__: f for f in [footsteps, door, fluorescent, interference, ventilation, water_lapping, water_flow, drips,
                                   birds_distant, wind, rumble, distant_impact, pipe_knock, elevator_machinery, murmur, room_tone]}


def make(recipe: str, seconds: float, seed: int = 0, **params) -> np.ndarray:
    return RECIPES[recipe](seconds, seed=seed, **params).astype(np.float32)
