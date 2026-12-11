"""Objective audio quality control. These checks catch technical faults; they do not replace a human
listen (the report says so explicitly).

Measures: sample + true peak (4x oversampled), clipping runs, DC, integrated / short-term loudness
(ITU-R BS.1770 via pyloudnorm), loudness range, spectral balance (sub <40 Hz, low <120 Hz, high
>10 kHz energy shares), unwanted silence gaps, abrupt endings, loop seams, voice-vs-bed separation.
"""
from __future__ import annotations

import numpy as np
import pyloudnorm as pyln
from scipy import signal

from audio.lib.dsp import SR, secs


def mono(x):
    return x if x.ndim == 1 else x.mean(axis=1)


def peak_db(x):
    return float(20 * np.log10(np.max(np.abs(x)) + 1e-12))


def true_peak_db(x):
    y = signal.resample_poly(x, 4, 1, axis=0)
    return float(20 * np.log10(np.max(np.abs(y)) + 1e-12))


def clip_runs(x, thresh=.999, min_run=3):
    m = (np.abs(mono(x) if x.ndim == 1 else np.max(np.abs(x), axis=1)) >= thresh).astype(np.int8)
    d = np.diff(np.concatenate([[0], m, [0]]))
    starts, ends = np.where(d == 1)[0], np.where(d == -1)[0]
    return int(np.sum((ends - starts) >= min_run))


def loudness(x):
    meter = pyln.Meter(SR)
    xs = x if x.ndim == 2 else x[:, None]
    try:
        integ = float(meter.integrated_loudness(xs))
    except Exception:
        integ = float('-inf')
    # short-term (3 s window, 1 s hop)
    st = []
    for i in range(0, max(1, len(xs) - secs(3)), secs(1)):
        try:
            st.append(float(meter.integrated_loudness(xs[i:i + secs(3)])))
        except Exception:
            pass
    st = [v for v in st if np.isfinite(v)]
    lra = float(np.percentile(st, 95) - np.percentile(st, 10)) if len(st) > 3 else 0.0
    return integ, st, lra


def band_shares(x):
    m = mono(x)
    f, p = signal.welch(m, SR, nperseg=8192)
    tot = p.sum() + 1e-20
    return {'sub_<40Hz': float(p[f < 40].sum() / tot), 'low_<120Hz': float(p[f < 120].sum() / tot),
            'high_>10kHz': float(p[f > 10000].sum() / tot), 'centroid_hz': float((f * p).sum() / tot)}


def silence_gaps(x, thresh_db=-60, min_len=.75):
    m = np.abs(mono(x))
    win = secs(.05)
    env = np.sqrt(np.convolve(m ** 2, np.ones(win) / win, mode='same'))
    quiet = env < 10 ** (thresh_db / 20)
    d = np.diff(np.concatenate([[0], quiet.astype(np.int8), [0]]))
    s, e = np.where(d == 1)[0], np.where(d == -1)[0]
    return [(round(a / SR, 2), round(b / SR, 2)) for a, b in zip(s, e) if (b - a) / SR >= min_len]


def abrupt_end(x, ms=40):
    """Ratio of the final 40 ms RMS to the overall RMS: high means the audio is cut, not faded."""
    m = mono(x)
    tail = np.sqrt(np.mean(m[-secs(ms / 1000):] ** 2)) + 1e-12
    body = np.sqrt(np.mean(m ** 2)) + 1e-12
    return float(20 * np.log10(tail / body))


def loop_seam(x, ms=250):
    """Level/spectral discontinuity when the end wraps to the start (for loops)."""
    m = mono(x); k = secs(ms / 1000)
    a, b = m[-k:], m[:k]
    jump = abs(float(m[-1] - m[0])) / (np.std(m) + 1e-9)
    lv = 20 * np.log10((np.sqrt(np.mean(a ** 2)) + 1e-9) / (np.sqrt(np.mean(b ** 2)) + 1e-9))
    return {'sample_jump_sigma': round(jump, 2), 'level_step_db': round(float(lv), 2)}


def separation(voice, bed, voice_thresh=-45):
    """Loudness of voice vs everything else, measured only where the voice is speaking (LU)."""
    meter = pyln.Meter(SR)
    v, b = (voice if voice.ndim == 2 else voice[:, None]), (bed if bed.ndim == 2 else bed[:, None])
    diffs = []
    for i in range(0, len(v) - secs(1), secs(.5)):
        seg_v, seg_b = v[i:i + secs(1)], b[i:i + secs(1)]
        if 20 * np.log10(np.sqrt(np.mean(seg_v ** 2)) + 1e-12) < voice_thresh:
            continue
        try:
            lv = meter.integrated_loudness(seg_v); lb = meter.integrated_loudness(seg_b)
            if np.isfinite(lv) and np.isfinite(lb):
                diffs.append(lv - lb)
        except Exception:
            pass
    return (float(np.median(diffs)), float(np.min(diffs))) if diffs else (None, None)


def speech_band_snr(voice, bed):
    """Voice vs bed energy in the 1–4 kHz intelligibility band, during speech."""
    def band(x):
        return signal.sosfilt(signal.butter(4, [1000, 4000], 'bp', fs=SR, output='sos'), mono(x))
    vb, bb = band(voice), band(bed)
    act = np.abs(mono(voice)) > 10 ** (-40 / 20)
    if act.sum() < SR * .5:
        return None
    return float(10 * np.log10((np.mean(vb[act] ** 2) + 1e-20) / (np.mean(bb[act] ** 2) + 1e-20)))


def analyse(x, name='mix', loop=False):
    integ, st, lra = loudness(x)
    r = {'name': name, 'duration_s': round(len(x) / SR, 3), 'peak_dbfs': round(peak_db(x), 2), 'true_peak_dbtp': round(true_peak_db(x), 2),
         'clip_runs': clip_runs(x), 'dc_offset': round(float(np.mean(mono(x))), 5), 'integrated_lufs': round(integ, 2),
         'short_term_lufs_min_max': [round(min(st), 1), round(max(st), 1)] if st else None, 'lra_lu': round(lra, 1),
         'bands': {k: round(v, 4) for k, v in band_shares(x).items()}, 'silence_gaps_s': silence_gaps(x), 'end_level_db_rel': round(abrupt_end(x), 1)}
    if loop:
        r['loop_seam'] = loop_seam(x)
    return r


def score_variation(x, target_centroid=None, expect_silence=False, loop=False):
    """Heuristic ranking of generated variations (higher is better). Used to choose between takes;
    a human can always override the choice in the library."""
    a = analyse(x, loop=loop)
    s = 0.0
    s -= 10 * a['clip_runs']
    s -= max(0, a['peak_dbfs'] + .3) * 5
    s -= abs(a['dc_offset']) * 200
    gaps = sum(b - c for c, b in a['silence_gaps_s'])
    if not expect_silence:
        s -= gaps / max(a['duration_s'], 1) * 20
    if target_centroid:
        s -= abs(np.log2(max(a['bands']['centroid_hz'], 20) / target_centroid)) * 4
    if loop:
        s -= a['loop_seam']['level_step_db'] ** 2 * .5
    if a['bands']['sub_<40Hz'] > .35:
        s -= 3
    return round(s, 3), a
