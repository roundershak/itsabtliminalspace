"""Cue-sheet driven multitrack mixer.

Tracks (fixed order): dialogue, amb_main, amb_secondary, foley, atmos, music, transitions.

A cue: {id, track, source, start, duration, gain_db, pan, fade_in, fade_out, loop, offset, fx, room,
        automation, notes}
  source: {"library": id} | {"recipe": name, "params": {...}, "seed": n} | {"music": generator, ...}
          | {"voice": true}
  start / duration may be numbers or expressions resolved against the scene's events and the
  voiceover beats: "event:door2+0.5", "beat:hook.start", "beat:return.end-1".
Track defaults: room, fx chain, gain. Ducking: dialogue (or any key track) ducks listed tracks.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pyloudnorm as pyln

from audio.lib.dsp import SR, secs, fit, write, read, db, sidechain_duck, to_stereo
from audio.studio import fx, library, procedural, qc
from audio.studio import music as music_mod

TRACKS = ['dialogue', 'amb_main', 'amb_secondary', 'foley', 'atmos', 'music', 'transitions']
STEM_GROUPS = {'voiceover': ['dialogue'], 'ambience': ['amb_main', 'amb_secondary'], 'foley': ['foley'],
               'atmos': ['atmos'], 'music': ['music'], 'transitions': ['transitions']}


def resolve_time(v, ctx):
    if isinstance(v, (int, float)):
        return float(v)
    m = re.fullmatch(r'\s*(event|beat):([\w.]+)\s*([+-]\s*[\d.]+)?\s*', str(v))
    if not m:
        raise ValueError(f'bad time expression {v!r}')
    kind, name, off = m.groups()
    off = float(off.replace(' ', '')) if off else 0.0
    if kind == 'event':
        base = ctx['events'][name]
        if isinstance(base, list):
            base = base[0]
    else:
        bid, field = (name.split('.') + ['start'])[:2]
        base = next(b for b in ctx['beats'] if b['id'] == bid)[field]
    return float(base) + off


def source_audio(cue, ctx, n):
    s = cue['source']
    if 'library' in s:
        x, _ = library.get(s['library'])
    elif 'recipe' in s:
        x = procedural.make(s['recipe'], n / SR + .01, seed=s.get('seed', 0), **s.get('params', {}))
    elif 'music' in s:
        x = music_mod.generate(s['music'], n / SR, **{k: v for k, v in s.items() if k != 'music'})
    elif 'voice' in s:
        x = ctx['voice']
    else:
        raise ValueError(f'cue {cue["id"]}: unknown source {s}')
    x = to_stereo(x) if x.ndim == 1 else x
    off = secs(cue.get('offset', 0))
    x = x[off:]
    if cue.get('loop'):
        x = fx.loop_to(x, n, cue.get('loop_xfade', 1.5))
    return fit(x, n) if cue.get('fit', True) else x


def render_cue(cue, ctx, T, track_room):
    start = resolve_time(cue.get('start', 0), ctx)
    dur = resolve_time(cue['duration'], ctx) if 'duration' in cue and not isinstance(cue['duration'], (int, float)) else cue.get('duration')
    if isinstance(cue.get('end'), (str, int, float)) and cue.get('end') is not None:
        dur = resolve_time(cue['end'], ctx) - start
    if dur is None:
        dur = T - start
    n = secs(max(dur, .01))
    x = source_audio(cue, ctx, n)
    x = fx.process(x, cue.get('fx'))
    room = cue.get('room', track_room)
    if room:
        x = fx.process(x, [{'room': room}])
    x = fx.pan(x, cue.get('pan', 0.0))
    x = fx.fades(x, cue.get('fade_in', 0), cue.get('fade_out', 0))
    x = fx.apply_automation(x, dur, cue.get('automation'))
    x = x * db(cue.get('gain_db', 0))
    return start, x, dur


def mix(sheet: dict, ctx: dict, out_dir: Path, preview=True):
    if sheet.get('loop'):
        return _mix_loop(sheet, ctx, out_dir, preview)
    return _mix(sheet, ctx, out_dir, preview)


def _mix_loop(sheet, ctx, out_dir, preview):
    """Seamless loops: render three periods with every cue repeated at -T, 0, +T and keep the middle,
    so reverb tails and long sounds wrap across the loop point."""
    T = float(sheet['duration'])
    wide = dict(sheet); wide['duration'] = 3 * T; wide['loop'] = False; wide['_slice'] = (T, 2 * T)
    cues = []
    for c in sheet['cues']:
        for k in (-1, 0, 1):
            cc = dict(c); cc['start'] = resolve_time(c.get('start', 0), ctx) + T + k * T
            if 'end' in c:
                cc['end'] = resolve_time(c['end'], ctx) + T + k * T
            cc['_copy'] = k
            cues.append(cc)
    wide['cues'] = cues
    return _mix(wide, ctx, out_dir, preview, report_cues=sheet['cues'], period=T)


def _mix(sheet: dict, ctx: dict, out_dir: Path, preview=True, report_cues=None, period=None):
    T = float(sheet['duration'])
    n = secs(T)
    tracks = {t: np.zeros((n, 2), np.float32) for t in TRACKS}
    tcfg = sheet.get('tracks', {})
    resolved = []
    for cue in sheet['cues']:
        if cue.get('mute'):
            continue
        tr = cue['track']
        start, x, dur = render_cue(cue, ctx, T, tcfg.get(tr, {}).get('room'))
        i = secs(start)
        if i >= n:
            continue
        if i < 0:
            x = x[-i:]; i = 0
        j = min(n, i + len(x))
        tracks[tr][i:j] += x[: j - i]
        resolved.append({**cue, 'start_s': round(start, 3), 'end_s': round(start + dur, 3), 'duration_s': round(dur, 3)})
    for tr in TRACKS:
        c = tcfg.get(tr, {})
        tracks[tr] = fx.process(tracks[tr], c.get('fx')) * db(c.get('gain_db', 0))
        tracks[tr] = fit(tracks[tr], n)
    for d in sheet.get('ducking', []):
        key = sum(tracks[k] for k in d['key'])
        if np.max(np.abs(key)) < 1e-6:
            continue
        for tgt in d['targets']:
            tracks[tgt], _ = sidechain_duck(tracks[tgt], key, depth_db=d.get('depth_db', -8), attack=d.get('attack', .12),
                                            release=d.get('release', .8), thresh=d.get('thresh', .01))
    if sheet.get('_slice'):
        a, b = sheet['_slice']
        tracks = {t: v[secs(a): secs(a) + secs(b - a)] for t, v in tracks.items()}
        n = secs(b - a)
        resolved = [r for r in resolved if r.get('_copy') == 0]
        for r in resolved:
            r['start_s'] = round(r['start_s'] - a, 3); r['end_s'] = round(r['end_s'] - a, 3)
            r.pop('_copy', None); r['start'] = r['start_s']
    pre = sum(tracks.values())
    master = sheet.get('master', {})
    pre = fx.process(pre, master.get('fx', [{'hp': 25}, {'comp': {'threshold': -16, 'ratio': 1.8, 'attack': 25, 'release': 250}}]))
    # loudness normalisation to target, then true-peak-safe limiting
    target = master.get('lufs', -14.0); tp = master.get('true_peak', -1.5)
    meter = pyln.Meter(SR)
    lufs = meter.integrated_loudness(pre)
    g = target - lufs if np.isfinite(lufs) else 0.0
    final = fx.limiter(pre * db(g), tp - .2)
    # the limiter only lowers level: re-measure and make up the (small) loss, then limit again
    for _ in range(2):
        l2 = meter.integrated_loudness(final)
        if np.isfinite(l2) and l2 < target - .2:
            g += target - l2
            final = fx.limiter(pre * db(g), tp - .2)
    # second pass: the limiter can lower loudness slightly; trim toward target without exceeding the ceiling
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    stems = {}
    for name, members in STEM_GROUPS.items():
        st = sum(tracks[m] for m in members) * db(g)
        if np.max(np.abs(st)) > 0:
            stems[name] = st
            write(out_dir / f'{name}.wav', st)
    write(out_dir / 'final_mix.wav', final)
    for t in TRACKS:
        if np.max(np.abs(tracks[t])) > 0:
            write(out_dir / 'tracks' / f'{t}.wav', tracks[t] * db(g))
    if preview:
        import subprocess
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out_dir / 'final_mix.wav'), '-b:a', '192k', str(out_dir / 'preview_mix.mp3')], check=True)
    meta = {k: v for k, v in sheet.items() if k not in ('cues', '_slice')}
    if period:
        meta['duration'] = period; meta['loop'] = True
    (out_dir / 'audio_cue_sheet.json').write_text(json.dumps({**meta, 'cues': resolved}, indent=1))
    return final, stems, tracks, resolved, g
