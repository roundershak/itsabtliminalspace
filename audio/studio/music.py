"""Optional music module. Music is opt-in per project (audio.json → "music": true/false) and never
added automatically.

Generators (procedural, original, owned):
  pad_progression  chords (MIDI lists) over equal bars; warm detuned pads; optional celesta motif
  drone            sustained low partials with slow movement (dark atmospheric beds)
  tape_keys        sparse soft electric-piano notes with wow & flutter (nostalgic)
Model backend (optional, not installed here — see AUDIO_MODELS_AND_LICENSES.md):
  acestep          ACE-Step 1.5 (MIT; trained on licensed data) — needs a GPU in practice.
"""
from __future__ import annotations

import numpy as np

from audio.lib.dsp import SR, secs, midi, pad_voice, bell, osc, lp, to_stereo, place, rng


def pad_progression(seconds, chords, bar=None, level=.09, brightness=900, attack=1.8, release=2.6, motif=None, motif_level=.11,
                    seed=0, loop=False):
    """If loop=True the progression is rendered three times and the middle copy returned, so tails wrap."""
    reps = 3 if loop else 1
    total = seconds * reps
    bar = bar or seconds / len(chords)
    bus = np.zeros((secs(total + 6), 2), np.float32)
    for L in range(reps):
        for i, ch in enumerate(chords):
            at = L * seconds + i * bar
            if at >= total:
                break
            for j, m in enumerate(ch):
                v = pad_voice(midi(m), bar + 3.0, seed=seed + i * 10 + j, detune=.07, bright=brightness + 120 * j,
                              attack=attack, release=release, kind='saw' if j < 2 else 'tri')
                place(bus, v * (level if j < 2 else level * .75), at - .6)
        for k, (t, m) in enumerate(motif or []):
            place(bus, to_stereo(bell(midi(m), 4.5, seed=k, bright=.7) * motif_level, .15), t + L * seconds)
    if loop:
        return bus[secs(seconds): secs(2 * seconds)]
    return bus[: secs(seconds)]


def drone(seconds, freqs=(36.71, 55.0, 73.4), level=.12, movement=.11, seed=0):
    t = np.arange(secs(seconds)) / SR
    y = sum(osc(f, seconds) * (1 / (i + 1)) for i, f in enumerate(freqs))
    y = lp(y * (1 + .2 * np.sin(2 * np.pi * movement * t)), 400)
    return to_stereo(y * level)


def tape_keys(seconds, notes, level=.09, seed=0):
    out = np.zeros((secs(seconds + 4), 2), np.float32); r = rng(seed)
    for k, (t, m) in enumerate(notes):
        n = secs(3.0); tt = np.arange(n) / SR; f = midi(m)
        mod = np.sin(2 * np.pi * f * tt) * 1.2 * np.exp(-tt / .35)
        y = (np.sin(2 * np.pi * f * tt + mod) * np.exp(-tt / 1.6) + .25 * np.sin(2 * np.pi * f * 2.001 * tt) * np.exp(-tt / .5)) * .4
        place(out, to_stereo(y.astype(np.float32) * level, r.uniform(-.4, .4)), t)
    out = out[: secs(seconds)]
    # wow & flutter
    n = len(out); tt = np.arange(n) / SR
    d = .0028 * (1 + np.sin(2 * np.pi * .42 * tt)) / 2
    idx = np.arange(n) - d * SR
    return np.stack([np.interp(idx, np.arange(n), out[:, c]) for c in range(2)], 1).astype(np.float32)


def acestep(seconds, **kw):
    raise RuntimeError('ACE-Step is not installed in this environment (GPU-oriented, ~10 GB). '
                       'See AUDIO_MODELS_AND_LICENSES.md for the installation path on a CUDA machine.')


GENERATORS = {'pad_progression': pad_progression, 'drone': drone, 'tape_keys': tape_keys, 'acestep': acestep}


def generate(name, seconds, **kw):
    return GENERATORS[name](seconds, **kw)
