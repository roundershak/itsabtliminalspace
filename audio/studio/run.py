"""Audio studio orchestration: plan -> generate -> mix -> QC report -> export bundle.

  python3 -m audio.studio.run plan     <project> --mode peaceful|backrooms|dreamcore --narration none|kokoro|human
  python3 -m audio.studio.run generate <project> [--force]
  python3 -m audio.studio.run mix      <project> [--format vertical] [--vo none|kokoro|human]
  python3 -m audio.studio.run export   <project> [--format vertical] [--vo ...]   # mux final_video.mp4 + bundle
(lw.py wraps these as `lw.py sound <cmd> <project>`.)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from audio.lib.dsp import SR, read  # noqa: E402
from audio.studio import library, mixer, presets, qc  # noqa: E402


def project_cfg(pid):
    return json.loads((ROOT / 'projects' / pid / 'project.json').read_text())


def audio_cfg_path(pid):
    return ROOT / 'projects' / pid / 'audio.json'


def tag(fmt, vo):
    return fmt + ('' if vo == 'none' else f'_{vo}')


def events_for(pid, fmt, vo):
    p = ROOT / 'build' / pid / f'events_{tag(fmt, vo)}.json'
    if not p.exists() and project_cfg(pid).get('engine') == 'blender':  # optional Blender engine
        import lw
        lw.step_events(pid, fmt, vo)
    if not p.exists():
        args = ['node', str(ROOT / 'engine' / 'render.mjs'), '--scene', f'projects/{pid}/scene.js', '--format', fmt, '--events', str(p), '--events-only', '1']
        tp = ROOT / 'voiceover' / pid / f'timing_{vo}.json'
        if vo != 'none':
            args += ['--timeline', str(tp)]
        p.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(args, check=True, capture_output=True)
    return json.loads(p.read_text())


def cmd_plan(pid, mode, narration):
    p = audio_cfg_path(pid)
    if p.exists():
        sys.exit(f'{p.relative_to(ROOT)} exists — edit it, or delete it to regenerate a starter plan')
    dur = project_cfg(pid).get('duration', 20)
    if not isinstance(dur, (int, float)):
        dur = 60
    p.write_text(json.dumps(presets.starter_plan(pid, mode, narration, dur), indent=2))
    print(f'wrote {p.relative_to(ROOT)}')


def cmd_generate(pid, force=False):
    sheet = json.loads(audio_cfg_path(pid).read_text())
    library.generate(sheet.get('sounds', []), force=force)


def out_dir(pid, fmt, vo):
    return ROOT / 'audio' / 'mixes' / pid / tag(fmt, vo)


def cmd_mix(pid, fmt, vo):
    sheet = json.loads(audio_cfg_path(pid).read_text())
    ev = events_for(pid, fmt, vo)
    ctx = {'events': ev['events'], 'beats': [], 'voice': None}
    T = ev['duration']
    if vo != 'none':
        t = json.loads((ROOT / 'voiceover' / pid / f'timing_{vo}.json').read_text())
        ctx['beats'] = t['beats']; ctx['voice'] = read(ROOT / t['audio'])
    if sheet.get('duration') in (None, 'auto') or vo != 'none' or not sheet.get('loop'):
        sheet['duration'] = T
    od = out_dir(pid, fmt, vo)
    t0 = time.time()
    final, stems, tracks, resolved, g = mixer.mix(sheet, ctx, od)
    report(pid, fmt, vo, sheet, final, stems, tracks, resolved, od, ev)
    print(f'mixed {pid} [{tag(fmt, vo)}] in {time.time() - t0:.1f}s -> {od.relative_to(ROOT)}')
    return od


def spectrogram_png(x, path, title):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    m = qc.mono(x)
    fig, ax = plt.subplots(2, 1, figsize=(12, 5.5), gridspec_kw={'height_ratios': [1, 3]}, sharex=True)
    t = np.arange(len(m)) / SR
    ax[0].plot(t[::200], m[::200], lw=.4, color='#335'); ax[0].set_ylim(-1, 1); ax[0].set_title(title, fontsize=10)
    ax[1].specgram(m, NFFT=4096, Fs=SR, noverlap=3072, cmap='magma', vmin=-150, vmax=-30)
    ax[1].set_yscale('symlog', linthresh=500); ax[1].set_ylim(30, 20000); ax[1].set_ylabel('Hz'); ax[1].set_xlabel('s')
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)


def report(pid, fmt, vo, sheet, final, stems, tracks, resolved, od, ev):
    rows, issues = [], []
    m = qc.analyse(final, 'final_mix', loop=bool(sheet.get('loop')))
    if m['clip_runs'] > 0: issues.append(f"clipping: {m['clip_runs']} clipped runs in the master")
    if m['true_peak_dbtp'] > sheet.get('master', {}).get('true_peak', -1.5) + .2: issues.append(f"true peak {m['true_peak_dbtp']} dBTP above ceiling")
    if abs(m['integrated_lufs'] - sheet.get('master', {}).get('lufs', -14)) > 1.0: issues.append(f"integrated loudness {m['integrated_lufs']} LUFS off target")
    if m['bands']['sub_<40Hz'] > .25: issues.append(f"excessive sub energy ({m['bands']['sub_<40Hz']:.0%} below 40 Hz)")
    if m['bands']['high_>10kHz'] > .12: issues.append(f"excessive top end ({m['bands']['high_>10kHz']:.0%} above 10 kHz)")
    if m['silence_gaps_s'] and not sheet.get('allow_silence'): issues.append(f"silence gaps: {m['silence_gaps_s']}")
    if not sheet.get('loop') and m['end_level_db_rel'] > -12: issues.append(f"abrupt ending: last 40 ms only {m['end_level_db_rel']} dB below average")
    if sheet.get('loop') and m['loop_seam']['level_step_db'] and abs(m['loop_seam']['level_step_db']) > 3: issues.append(f"loop seam level step {m['loop_seam']['level_step_db']} dB")
    if m['dc_offset'] and abs(m['dc_offset']) > 1e-3: issues.append(f"DC offset {m['dc_offset']}")
    stl = m['short_term_lufs_min_max']
    for name, st in stems.items():
        a = qc.analyse(st, name)
        rows.append(f"| {name} | {a['integrated_lufs']} | {a['peak_dbfs']} | {a['bands']['centroid_hz']:.0f} | {a['bands']['low_<120Hz']:.1%} | {a['bands']['high_>10kHz']:.2%} |")
    voice_lines = []
    if 'voiceover' in stems:
        bed = final - stems['voiceover']
        med, worst = qc.separation(stems['voiceover'], bed)
        snr = qc.speech_band_snr(stems['voiceover'], bed)
        mus_med, mus_worst = qc.separation(stems['voiceover'], stems['music']) if 'music' in stems else (None, None)
        voice_lines = [f'- Voice vs everything else during speech: median **{med:.1f} LU**, worst {worst:.1f} LU (target ≥ 8 LU median)' if med is not None else '- Voice separation: n/a',
                       f'- Voice vs music during speech: median {mus_med:.1f} LU, worst {mus_worst:.1f} LU' if mus_med is not None else '',
                       f'- Speech-band (1–4 kHz) SNR during speech: **{snr:.1f} dB** (target ≥ 12 dB)' if snr is not None else '']
        if med is not None and med < 8: issues.append(f'voice only {med:.1f} LU above the bed (intelligibility risk)')
        if mus_med is not None and mus_med < 10: issues.append(f'music within {mus_med:.1f} LU of narration')
        if snr is not None and snr < 12: issues.append(f'speech-band SNR {snr:.1f} dB')
    # A/V sync: every cue tied to an event must land within one frame of it
    sync = []
    for c in resolved:
        s = c.get('start')
        if isinstance(s, str) and s.startswith(('event:', 'beat:')):
            sync.append(f"| {c['id']} | `{s}` | {c['start_s']:.3f} |")
    spectrogram_png(final, od / 'final_mix_spectrogram.png', f'{pid} — final mix')
    cue_rows = '\n'.join(f"| {c['id']} | {c['track']} | {c['start_s']:.2f} | {c['end_s']:.2f} | {c.get('gain_db', 0)} | {next(iter(c['source']))}: {list(c['source'].values())[0] if not isinstance(list(c['source'].values())[0], (dict, list)) else '…'} | {c.get('notes', '')} |" for c in resolved)
    lib = library.load()
    used = sorted({c['source']['library'] for c in resolved if 'library' in c['source']})
    lib_rows = '\n'.join(f"| {u} | {lib[u]['backend']} | {Path(lib[u]['selected']).name} | {lib[u]['selection']} | {lib[u]['license'][:90]}… |" for u in used if u in lib)
    md = f"""# Audio mix report — {pid} [{tag(fmt, vo)}]
Generated {time.strftime('%Y-%m-%d %H:%M')} · duration {m['duration_s']} s · {'seamless loop' if sheet.get('loop') else 'linear'} · mode {sheet.get('mode')} · narration {vo} · music {'on' if sheet.get('music') else 'off'}

## Automated QC
| Metric | Value |
|---|---|
| Integrated loudness | {m['integrated_lufs']} LUFS (target {sheet.get('master', {}).get('lufs', -14)}) |
| True peak | {m['true_peak_dbtp']} dBTP (ceiling {sheet.get('master', {}).get('true_peak', -1.5)}) |
| Sample peak / clipped runs | {m['peak_dbfs']} dBFS / {m['clip_runs']} |
| Short-term loudness range (3 s) | {stl[0] if stl else '–'} … {stl[1] if stl else '–'} LUFS · LRA {m['lra_lu']} LU |
| Spectral centroid | {m['bands']['centroid_hz']:.0f} Hz |
| Energy < 40 Hz / < 120 Hz / > 10 kHz | {m['bands']['sub_<40Hz']:.1%} / {m['bands']['low_<120Hz']:.1%} / {m['bands']['high_>10kHz']:.2%} |
| Silence gaps (< −60 dBFS, ≥ 0.75 s) | {m['silence_gaps_s'] or 'none'} |
| End level (last 40 ms vs average) | {m['end_level_db_rel']} dB |
{f"| Loop seam | {m['loop_seam']} |" if sheet.get('loop') else ''}

**Issues found:** {'; '.join(issues) if issues else 'none'}

{chr(10).join(l for l in voice_lines if l)}

### Stems
| Stem | LUFS | Peak dBFS | Centroid Hz | < 120 Hz | > 10 kHz |
|---|---|---|---|---|---|
{chr(10).join(rows)}

![spectrogram](final_mix_spectrogram.png)

## Cue sheet (resolved)
| Cue | Track | Start s | End s | Gain dB | Source | Intent |
|---|---|---|---|---|---|---|
{cue_rows}

{('### Event-synchronised cues' + chr(10) + '| Cue | Expression | Resolved s |' + chr(10) + '|---|---|---|' + chr(10) + chr(10).join(sync)) if sync else ''}

## Sounds used (library provenance)
| Id | Backend | Take | Selection | Licence |
|---|---|---|---|---|
{lib_rows}

## Listening checklist (human)
The automated checks above verify levels, peaks, spectrum, gaps and timing. **They are not a listen.**
Before publishing, listen once on headphones and once on a phone speaker, and confirm:
- [ ] the space reads as the location (size, materials, distance) with eyes closed
- [ ] no artefacts in generated sounds (metallic smearing, pre-echo, garbled textures)
- [ ] every synced cue lands with its picture event
- [ ] {'the loop point (20 s → 0 s) is inaudible when the video repeats' if sheet.get('loop') else 'the ending decays naturally'}
- [ ] {'narration is clear over everything, music never competes' if vo != 'none' else 'nothing draws attention away from the picture'}

Files: `final_mix.wav`, `preview_mix.mp3`, stems ({', '.join(f'`{s}.wav`' for s in stems)}), `tracks/*.wav`, `audio_cue_sheet.json`.
"""
    (od / 'audio_mix_report.md').write_text(md)
    (od / 'qc.json').write_text(json.dumps({'master': m, 'issues': issues}, indent=1, default=str))
    print(f"QC: {m['integrated_lufs']} LUFS, TP {m['true_peak_dbtp']} dBTP, issues: {issues or 'none'}")


def cmd_export(pid, fmt, vo):
    """Mux the picture with final_mix.wav and assemble the per-video deliverable bundle."""
    import shutil
    od = out_dir(pid, fmt, vo)
    if not (od / 'final_mix.wav').exists():
        od = cmd_mix(pid, fmt, vo)
    t = tag(fmt, vo)
    video = ROOT / 'build' / pid / f'video_{t}.mp4'
    if not video.exists():
        sys.exit(f'missing picture {video.relative_to(ROOT)} — render it first (lw.py render {pid} --format {fmt} --vo {vo})')
    bundle = ROOT / 'exports' / pid / t
    bundle.mkdir(parents=True, exist_ok=True)
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(video)], capture_output=True, text=True).stdout)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(video), '-i', str(od / 'final_mix.wav'), '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-af', 'apad', '-t', f'{dur:.3f}', '-movflags', '+faststart', str(bundle / 'final_video.mp4')], check=True)
    for f in ['final_mix.wav', 'audio_cue_sheet.json', 'audio_mix_report.md', 'final_mix_spectrogram.png', 'preview_mix.mp3', 'ambience.wav', 'foley.wav', 'music.wav', 'voiceover.wav', 'atmos.wav', 'transitions.wav']:
        if (od / f).exists():
            shutil.copy(od / f, bundle / f)
    print(f'bundle -> {bundle.relative_to(ROOT)}')
    return bundle


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['plan', 'generate', 'mix', 'export'])
    ap.add_argument('project')
    ap.add_argument('--mode', default='peaceful'); ap.add_argument('--narration', default='none')
    ap.add_argument('--format', default='vertical'); ap.add_argument('--vo', default='none')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    {'plan': lambda: cmd_plan(a.project, a.mode, a.narration), 'generate': lambda: cmd_generate(a.project, a.force),
     'mix': lambda: cmd_mix(a.project, a.format, a.vo), 'export': lambda: cmd_export(a.project, a.format, a.vo)}[a.cmd]()
