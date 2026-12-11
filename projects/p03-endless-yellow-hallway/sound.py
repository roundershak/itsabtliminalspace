"""PROJECT 3 — THE ENDLESS YELLOW HALLWAY — sound design.

Tension through architecture and acoustics, not monsters. Every cue is placed from the scene's own
exported events (footsteps, corners, flicker, ceiling crossings, each light switching off).

  ambience   fluorescent hum (60 Hz mains + harmonics + ballast buzz), HVAC, carpeted short corridor;
             above the ceiling: the hum of thousands of identical corridors fused into one chord;
             in the straight corridor: the same hum, but with an acoustic that never ends
  effects    footsteps on damp carpet, ballast clicks during flicker, relay 'thunks' as the lights die,
             a pencil-scratch whisper at the tally marks
  music      no score — only a sub drone that rises at the door and a slow descending tone during the stretch
  silence    the hum stops dead at blackout. One soft low note under the title.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from audio.lib.dsp import *  # noqa


def flick(t, FL0, FL1):
    if t < FL0 or t > FL1:
        return 1.0
    r = math.sin(t * 91.7) * math.sin(t * 13.1 + 1)
    return .08 if r > .35 else 1.0 if r > -.2 else .55


def last_flick(t, T_OUT):
    if t < T_OUT - 1.2:
        return 1.0
    if t > T_OUT:
        return 0.0
    x = (t - (T_OUT - 1.2)) / 1.2
    return (1.0 if math.sin(x * 37) > .1 else .15) * (1 if x < .85 else 0)


def hum_source(T, f0=60.0, seed=0, detune=0.0):
    t = t_axis(T)
    drift = 1 + .0015 * np.sin(2 * np.pi * .07 * t + seed)
    y = np.zeros_like(t)
    for k, a in [(1, .35), (2, 1.0), (3, .28), (4, .22), (6, .08), (8, .05)]:
        y += a * np.sin(2 * np.pi * (f0 + detune) * k * np.cumsum(drift) / SR + seed * k)
    # ballast buzz: rectified 120 Hz rich harmonics, band-limited high
    buzz = np.abs(np.sin(2 * np.pi * (f0 + detune) * t)) ** 6
    buzz = bp(buzz - buzz.mean(), 1800, 7000) * 2.2
    return (y * .06 + buzz * .012).astype(np.float32)


def build(out_dir, ctx):
    E = json.loads(Path(ctx['events']).read_text())['events']
    T = E['duration']
    n = secs(T)
    t = t_axis(T)
    ir_corr = make_ir(rt60=.65, predelay=.006, damp_hz=4200, size=.7, seed=31)
    ir_endless = make_ir(rt60=3.8, predelay=.09, damp_hz=3800, size=3.5, seed=32)
    ir_void = make_ir(rt60=7.0, predelay=.12, damp_hz=2200, size=5.0, seed=33)

    rise, top, desc, land = E['rise'], E['top'], E['descend'], E['land']
    out_t, title_t = E['out'], E['title']
    ceil_up = rise + 1.4      # head passes the ceiling on the way up
    ceil_dn = land - .9       # and on the way down

    # ---------------------------------------------------------------- per-frame light level (for hum modulation)
    fps = 30
    fr = np.arange(int(T * fps)) / fps
    lvl = np.ones_like(fr)
    for i, x in enumerate(fr):
        lvl[i] = (.75 + .25 * flick(x, *E['flicker'])) * last_flick(x, out_t)
    # in the straight corridor the hum thins as lamps die (fraction of the 120 lamps still on, weighted to near ones)
    offs = sorted(E['lightsOff'], key=lambda d: d['t'])
    off_times = np.array([d['t'] for d in offs])
    off_w = np.array([1 / (1 + d['dist'] * .06) for d in offs])
    tot_w = off_w.sum() + 2.0
    for i, x in enumerate(fr):
        if x > land:
            gone = off_w[off_times <= x].sum()
            lvl[i] *= max(0.0, 1 - gone / tot_w) ** .6
    level = np.interp(t, fr, lvl).astype(np.float32)
    level = lp(level, 40)  # smooth the steps (avoid clicks), keep flicker snappy

    # ---------------------------------------------------------------- ambience
    hum = hum_source(T, seed=1)
    hum_st = to_stereo(hum, .15)
    hum_st[:, 1] = hum_source(T, seed=2, detune=.08) * .9 + hum * .1
    hvac = to_stereo(lp(brown(T, 3), 140) * .06 + bp(pink(T, 4), 200, 900) * .012)
    corridor = reverb(hum_st + hvac, ir_corr, wet=.25)
    # zones: loop corridor / above the ceiling / straight corridor
    g_loop = automation(T, [(0, 1), (ceil_up - .4, 1), (ceil_up + .6, 0), (T, 0)])
    g_void = automation(T, [(0, 0), (ceil_up - .2, 0), (ceil_up + 1.8, 1), (ceil_dn - 1.5, 1), (ceil_dn + .3, 0), (T, 0)])
    g_str = automation(T, [(0, 0), (ceil_dn - .2, 0), (ceil_dn + .6, 1), (T, 1)])
    muffle = automation(T, [(0, 1), (ceil_up - .6, 1), (ceil_up, .0), (ceil_up + 1.2, 1), (ceil_dn - 1.0, 1), (ceil_dn, .0), (ceil_dn + .8, 1), (T, 1)])
    amb = corridor * (g_loop * level)[:, None]
    # the plenum: muffled
    plenum = lp(hum_st + hvac, 260) * 1.4
    amb += plenum * ((1 - muffle) * (g_loop + g_str + g_void).clip(0, 1) * .8)[:, None]
    # the void: thousands of hums, slightly detuned, smeared into one enormous chord
    void = np.zeros((n, 2), np.float32)
    r = rng(7)
    for k in range(9):
        h = hum_source(T, seed=10 + k, detune=r.uniform(-.6, .6))
        void += to_stereo(lp(h, 900), r.uniform(-.8, .8)) * .45
    void += to_stereo(lp(brown(T, 8), 90) * .12)
    void = reverb(void, ir_void, wet=.9, dry=.25)
    amb += void * db(-9) * g_void[:, None]
    # straight corridor: endless acoustic
    endless = reverb(hum_st + hvac * .7, ir_endless, wet=.55, dry=.8)
    amb += endless * (g_str * level)[:, None]

    # ---------------------------------------------------------------- effects
    fx = np.zeros((n, 2), np.float32)
    for i, st in enumerate(E['steps']):
        if st > out_t:
            continue
        s = footstep('carpet', seed=100 + i) * (.55 + .1 * ((i * 7) % 3))
        pan = -.12 if i % 2 else .12
        place(fx, to_stereo(s, pan), st)
    # ballast clicks + buzz bursts on every flicker transition (east-side panel and the final lamp)
    def transitions(fn, a, b):
        prev = fn(a); out = []
        x = a
        while x < b:
            v = fn(x)
            if v != prev:
                out.append((x, v > prev)); prev = v
            x += 1 / 240
        return out
    for at, on in transitions(lambda x: flick(x, *E['flicker']), E['flicker'][0] - .05, E['flicker'][1] + .05) + \
            transitions(lambda x: last_flick(x, out_t), out_t - 1.25, out_t + .05):
        click = hp(white(.03, int(at * 1000)), 2000) * exp_decay(secs(.03), .004) * (.16 if on else .10)
        zap = bp(white(.09, int(at * 777)), 2500, 9000) * exp_decay(secs(.09), .02) * .045 * (1 if on else .4)
        place(fx, to_stereo(click + np.pad(zap, (0, 0))[:len(click)] if len(zap) < len(click) else click, .3), at)
        place(fx, to_stereo(zap, .25), at)
    # relays: each lamp dying, distance-attenuated, the far ones lost in the endless reverb
    relays = np.zeros((n, 2), np.float32)
    for d in offs:
        dist = max(d['dist'], 1.0)
        g = .5 / (1 + dist * .12)
        thunk = lp(white(.12, int(d['t'] * 1000) + d['k']), 900) * exp_decay(secs(.12), .018) + osc(70, .12) * exp_decay(secs(.12), .03) * .6
        place(relays, to_stereo(thunk * g, 0), d['t'] + dist / 343)
    fx += reverb(relays, ir_endless, wet=.7, dry=.6)
    # pencil scratch whisper at the tally marks
    scratch = np.zeros(n, np.float32)
    for k in range(5):
        sc = bp(white(.16, 300 + k), 2500, 8000) * np.sin(np.linspace(0, np.pi, secs(.16))) * .05
        place(scratch, sc, E['door2'] - 1.2 + k * .21)
    fx += reverb(to_stereo(scratch, -.1), ir_corr, wet=.4)
    fx = reverb(fx, ir_corr, wet=.18)

    # ---------------------------------------------------------------- music (drones only)
    mus = np.zeros((n, 2), np.float32)
    drone_t = t
    swell = automation(T, [(0, 0), (E['door2'] - 3.5, 0), (E['door2'] + .5, .7), (top, 1), (desc + 1, .8), (land, .3), (T, .3)])
    d1 = sum(osc(f, T) * a for f, a in [(36.71, .5), (55.0, .3), (73.4, .18), (110.0, .06)])
    d1 = lp(d1 * (1 + .2 * np.sin(2 * np.pi * .11 * drone_t)), 400)
    mus += to_stereo(d1 * swell * .25)
    # the stretch: a slow descending tone (one octave over the dolly zoom), barely there
    s0, s1 = land + .4, E['stop']
    seg = (t >= s0) & (t <= out_t)
    f = 220 * 2 ** (-np.clip((t - s0) / (s1 - s0), 0, 1.2))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) + .4 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR)
    env = automation(T, [(0, 0), (s0, 0), (s0 + 2, .7), (s1, 1), (out_t, 1), (out_t + .02, 0), (T, 0)])
    mus += reverb(to_stereo((tone * env * seg).astype(np.float32) * .05), ir_endless, wet=.6)
    # title: a single low, soft note
    note = bell(midi(38), 6.0, seed=5, bright=.2) * .2
    mus = place(mus, reverb_full(to_stereo(lp(note, 900)), ir_void, wet=.6, dry=.8)[: secs(T - title_t)], title_t + .2)

    # ---------------------------------------------------------------- silence: everything stops dead at blackout
    kill = automation(T, [(0, 1), (out_t - .01, 1), (out_t + .02, 0), (T, 0)], curve='linear')
    amb *= kill[:, None]
    fx *= kill[:, None]
    stems = {'ambience': amb * db(2), 'effects': fx * db(0), 'music': mus}
    return save_stems(out_dir, stems)


if __name__ == '__main__':
    build(sys.argv[1], {'events': sys.argv[2]})
    print('ok')
