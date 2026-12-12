#!/usr/bin/env python3
"""Liminal Worlds — production pipeline.

  python3 lw.py status
  python3 lw.py new <id> --title "..." --mode peaceful|backrooms|dreamcore [--narrated]
  python3 lw.py voiceover <id> --vo kokoro|human [--voice af_heart --speed 0.92]
  python3 lw.py stills <id> --at 0,5,10 [--format vertical] [--scale .5]
  python3 lw.py render <id> [--format vertical|horizontal] [--vo kokoro|human|none] [--preview]
  python3 lw.py audio  <id> [--format ...] [--vo ...]
  python3 lw.py mux    <id> [--format ...] [--vo ...]
  python3 lw.py build  <id> [--format ...] [--vo ...] [--preview]      # voiceover -> render -> audio -> mux
  python3 lw.py sound plan|generate|mix|export <id> [--mode peaceful|backrooms|dreamcore] [--vo ...]
       audio studio (projects with an audio.json): cue-sheet mix, QC report, deliverable bundle

Voiceover modes: 'kokoro' (local TTS), 'human' (your recording in voiceover/<id>/human/), 'none' (ambient).
The visual timeline of a narrated project is driven by the voiceover timing, so switching to your own
recording re-times the edit automatically: run `lw.py build <id> --vo human`.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
PROJ = ROOT / 'projects'
BUILD = ROOT / 'build'
EXPORTS = ROOT / 'exports'


def cfg_of(pid):
    p = PROJ / pid / 'project.json'
    if not p.exists():
        sys.exit(f'unknown project {pid}. Projects: {", ".join(sorted(x.name for x in PROJ.iterdir() if x.is_dir()))}')
    return json.loads(p.read_text())


def vo_mode(cfg, override):
    m = override or cfg.get('voiceover', {}).get('mode', 'none')
    if m != 'none' and not (PROJ / cfg['id'] / 'narration.json').exists():
        sys.exit(f"{cfg['id']} has no narration.json; use --vo none")
    return m


def timing_path(pid, mode):
    return None if mode == 'none' else ROOT / 'voiceover' / pid / f'timing_{mode}.json'


def run(cmd, **kw):
    print('$', ' '.join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def tag(fmt, mode):
    return f'{fmt}' + ('' if mode == 'none' else f'_{mode}')


# ------------------------------------------------------------------------- steps
def step_voiceover(pid, mode, voice=None, speed=None):
    if mode == 'none':
        return None
    args = [sys.executable, ROOT / 'tools' / 'voiceover.py', pid, '--mode', mode]
    if voice:
        args += ['--voice', voice]
    if speed:
        args += ['--speed', str(speed)]
    run(args)
    return timing_path(pid, mode)


def blender_cfg(pid):
    c = cfg_of(pid)
    return c.get('blender', {}) if c.get('engine') == 'blender' else None


def step_events(pid, fmt, mode):
    out = BUILD / pid / f'events_{tag(fmt, mode)}.json'
    if blender_cfg(pid) is not None:  # optional Blender engine (projects with "engine": "blender")
        out.parent.mkdir(parents=True, exist_ok=True)
        args = [sys.executable, '-m', 'engine.blender.render', '--scene', f'projects/{pid}/scene_blender.py', '--format', fmt, '--events', out, '--events-only']
        tp = timing_path(pid, mode)
        if tp:
            args += ['--timeline', tp]
        run(args, cwd=ROOT)
        rep = int(blender_cfg(pid).get('loop_repeat', 1))
        if rep > 1:
            ev = json.loads(out.read_text()); ev['duration'] *= rep; ev['events']['duration'] = ev['duration']
            ev['events'].update({f'loop{k}': round(k * ev['duration'] / rep, 3) for k in range(rep)}); out.write_text(json.dumps(ev, indent=1))
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    args = ['node', ROOT / 'engine' / 'render.mjs', '--scene', f'projects/{pid}/scene.js', '--format', fmt, '--events', out, '--events-only', '1']
    tp = timing_path(pid, mode)
    if tp:
        args += ['--timeline', tp]
    run(args)
    return out


def step_render(pid, fmt, mode, preview=False, jobs=1, parallel=None):
    """Render the picture. With jobs > 1 the frame range is split across parallel renderer processes
    (SwiftShader uses ~1.5 cores each) and the segments are concatenated losslessly."""
    out = BUILD / pid / f'video_{tag(fmt, mode)}{"_preview" if preview else ""}.mp4'
    out.parent.mkdir(parents=True, exist_ok=True)
    bc = blender_cfg(pid)
    if bc is not None:  # optional Blender engine: segmented, resumable, encoded with the same x264 settings
        once = out.with_name(out.stem + '_once.mp4') if int(bc.get('loop_repeat', 1)) > 1 else out
        args = [sys.executable, '-m', 'engine.blender.render', '--scene', f'projects/{pid}/scene_blender.py', '--format', fmt, '--out', once,
                '--profile', bc.get('profile', 'eevee'), '--scale', str(.5 if preview else bc.get('scale', 1.0)), '--segments', str(max(jobs, bc.get('segments', 4)))]
        tp = timing_path(pid, mode)
        if tp:
            args += ['--timeline', tp]
        run(args, cwd=ROOT)
        if once != out:  # seamless loop rendered once, repeated losslessly
            run(['ffmpeg', '-y', '-v', 'error', '-stream_loop', str(int(bc['loop_repeat']) - 1), '-i', once, '-c', 'copy', '-movflags', '+faststart', out])
        return out
    base = ['node', ROOT / 'engine' / 'render.mjs', '--scene', f'projects/{pid}/scene.js', '--format', fmt]
    tp = timing_path(pid, mode)
    if tp:
        if not tp.exists():
            sys.exit(f'missing {tp}; run: lw.py voiceover {pid} --vo {mode}')
        base += ['--timeline', tp]
    if preview:
        base += ['--scale', '.5', '--preset', 'veryfast', '--crf', '22']
    if jobs <= 1:
        run(base + ['--out', out])
        return out
    ev = json.loads(step_events(pid, fmt, mode).read_text())
    fps = cfg_of(pid).get('fps', 30)
    total = round(ev['duration'] * fps)
    edges = [round(total * i / jobs) for i in range(jobs + 1)]
    def frames(path):
        if not path.exists():
            return -1
        r = subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(path)],
                           capture_output=True, text=True)
        try:
            return int(r.stdout.strip())
        except ValueError:
            return -1
    segs, todo = [], []
    for i in range(jobs):
        seg = out.with_name(out.stem + f'.part{i}.mp4')
        segs.append(seg)
        if frames(seg) == edges[i + 1] - edges[i]:
            print(f'  part{i}: complete ({edges[i + 1] - edges[i]} frames) — reused')
            continue
        todo.append(i)
    running = []
    limit = parallel or jobs
    for i in todo:
        while len([p for p in running if p.poll() is None]) >= limit:
            time.sleep(5)
        log = open(out.with_name(out.stem + f'.part{i}.log'), 'w')
        cmd = [str(c) for c in base + ['--out', segs[i], '--start', edges[i], '--end', edges[i + 1]]]
        print('$', ' '.join(cmd), flush=True)
        running.append(subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT))
    codes = [p.wait() for p in running]
    bad = [i for i in range(jobs) if frames(segs[i]) != edges[i + 1] - edges[i]]
    if any(codes) or bad:
        sys.exit(f'render incomplete: parts {bad} (exit codes {codes}); rerun the same command to resume')
    lst = out.with_name(out.stem + '.concat.txt')
    lst.write_text(''.join(f"file '{s.name}'\n" for s in segs))
    run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', '-movflags', '+faststart', out])
    n = int(subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(out)], capture_output=True, text=True).stdout)
    if n != total:
        sys.exit(f'frame count mismatch: {n} != {total}')
    for s_ in segs:
        s_.unlink()
    lst.unlink()
    print(f'  {out.relative_to(ROOT)}: {n} frames from {jobs} parallel segments')
    return out


def studio_enabled(pid):
    return (PROJ / pid / 'audio.json').exists()


def step_audio(pid, fmt, mode):
    cfg = cfg_of(pid)
    if studio_enabled(pid):
        from audio.studio import run as studio
        studio.cmd_generate(pid)
        return studio.cmd_mix(pid, fmt, mode) / 'final_mix.wav'
    events = step_events(pid, fmt, mode)
    out = BUILD / pid / f'audio_{tag(fmt, mode)}'
    spec = importlib.util.spec_from_file_location(f'sound_{pid.replace("-", "_")}', PROJ / pid / 'sound.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ctx = {'events': str(events), 'timing': str(timing_path(pid, mode)) if mode != 'none' else None, 'vo': None}
    if mode != 'none':
        t = json.loads(timing_path(pid, mode).read_text())
        ctx['vo'] = str(ROOT / t['audio'])
    mod.build(out, ctx)
    return out / 'mix.wav'


def loudnorm(src, target, tp):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(src), '-af', f'loudnorm=I={target}:TP={tp}:LRA=11:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
    return (f"loudnorm=I={target}:TP={tp}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")


def step_mux(pid, fmt, mode, preview=False):
    cfg = cfg_of(pid)
    video = BUILD / pid / f'video_{tag(fmt, mode)}{"_preview" if preview else ""}.mp4'
    if not video.exists():  # renders made before a project switched voice modes
        alt = BUILD / pid / f'video_{fmt}.mp4'
        if mode == 'none' and alt.exists():
            video = alt
        else:
            sys.exit(f'missing {video}; run: lw.py render {pid} --format {fmt} --vo {mode}')
    if studio_enabled(pid):
        from audio.studio import run as studio
        bundle = studio.cmd_export(pid, fmt, mode)
        verify(bundle / 'final_video.mp4')
        return [bundle / 'final_video.mp4']
    mix = BUILD / pid / f'audio_{tag(fmt, mode)}' / 'mix.wav'
    if not mix.exists():
        mix = step_audio(pid, fmt, mode)
    a = cfg.get('audio', {})
    af = loudnorm(mix, a.get('loudness_lufs', -14), a.get('true_peak', -1.5))
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(video)], capture_output=True, text=True).stdout)
    out_dir = EXPORTS / pid
    out_dir.mkdir(parents=True, exist_ok=True)
    base = f'{pid}_{tag(fmt, mode)}{"_preview" if preview else ""}'
    out = out_dir / f'{base}.mp4'
    run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', video, '-i', mix, '-map', '0:v', '-map', '1:a',
         '-af', f'{af},aresample=48000,apad', '-t', f'{dur:.3f}', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '320k', '-ar', '48000',
         '-movflags', '+faststart', out])
    outputs = [out]
    if mode != 'none' and cfg.get('subtitles', {}).get('burn_in_variant'):
        ass = ROOT / 'subtitles' / pid / f'{pid}_{mode}_{fmt}.ass'
        cap = out_dir / f'{base}_captioned.mp4'
        run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', out, '-vf', f"ass={ass}:fontsdir=/usr/share/fonts",
             '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-tune', 'grain', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', cap])
        outputs.append(cap)
        shutil.copy(ROOT / 'subtitles' / pid / f'{pid}_{mode}.srt', out_dir / f'{base}.srt')
    meta = {'project': pid, 'title': cfg['title'], 'location': cfg.get('location'), 'format': fmt, 'voiceover': mode,
            'duration_s': round(dur, 3), 'loudness_lufs': a.get('loudness_lufs', -14), 'outputs': [o.name for o in outputs]}
    (out_dir / f'{base}.json').write_text(json.dumps(meta, indent=2))
    for o in outputs:
        verify(o)
    return outputs


def verify(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate',
                        '-show_entries', 'format=duration,size', '-of', 'json', str(path)], capture_output=True, text=True)
    info = json.loads(r.stdout)
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    a = next((s for s in info['streams'] if s['codec_type'] == 'audio'), None)
    print(f"  ✓ {path.relative_to(ROOT)}  {v['width']}x{v['height']} {v['codec_name']} {v['r_frame_rate']}fps "
          f"{float(info['format']['duration']):.2f}s  audio={a['codec_name'] + ' ' + a['sample_rate'] if a else 'NONE'}  {int(info['format']['size']) / 1e6:.1f} MB")


def cmd_stills(pid, fmt, mode, at, scale):
    out = BUILD / pid / 'stills'
    out.mkdir(parents=True, exist_ok=True)
    args = ['node', ROOT / 'engine' / 'render.mjs', '--scene', f'projects/{pid}/scene.js', '--format', fmt, '--still', at, '--png', out / f'{fmt}_%t.png', '--scale', str(scale)]
    tp = timing_path(pid, mode)
    if tp and tp.exists():
        args += ['--timeline', tp]
    run(args)


def cmd_status():
    for d in sorted(PROJ.iterdir()):
        if not (d / 'project.json').exists():
            continue
        c = json.loads((d / 'project.json').read_text())
        ex = sorted(p.name for p in (EXPORTS / d.name).glob('*.mp4')) if (EXPORTS / d.name).exists() else []
        human = list((ROOT / 'voiceover' / d.name / 'human').glob('narration.*'))
        print(f"{d.name}\n   {c['title']} — {c.get('location')} — {c.get('atmosphere')}\n   formats: {', '.join(c['formats'])}   voiceover: {c.get('voiceover', {}).get('mode')}"
              f"{'   human recording: ' + human[0].name if human else ''}\n   exports: {', '.join(ex) or '—'}")


def cmd_new(pid, title, mode, narrated):
    d = PROJ / pid
    if d.exists():
        sys.exit(f'{pid} exists')
    tpl = ROOT / 'templates'
    d.mkdir(parents=True)
    atmos = {'peaceful': 'A — Peaceful Liminal', 'backrooms': 'B — Backrooms & Mystery', 'dreamcore': 'C — Dreamcore & Surreal'}[mode]
    cfg = json.loads((tpl / 'project.json').read_text())
    cfg.update({'id': pid, 'title': title, 'atmosphere': atmos})
    cfg['voiceover']['mode'] = 'kokoro' if narrated else 'none'
    (d / 'project.json').write_text(json.dumps(cfg, indent=2))
    for f in ('scene.js', 'sound.py', 'shotlist.md'):
        shutil.copy(tpl / f, d / f)
    if narrated:
        shutil.copy(tpl / 'narration.json', d / 'narration.json')
    (ROOT / 'voiceover' / pid / 'human').mkdir(parents=True, exist_ok=True)
    print(f'created {d.relative_to(ROOT)} — edit scene.js / sound.py / shotlist.md' + (' / narration.json' if narrated else ''))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['status', 'new', 'voiceover', 'stills', 'render', 'audio', 'mux', 'build', 'sound'])
    ap.add_argument('project', nargs='?')
    ap.add_argument('project2', nargs='?')
    ap.add_argument('--format', default=None, choices=['vertical', 'horizontal'])
    ap.add_argument('--vo', default=None, choices=['kokoro', 'human', 'none'])
    ap.add_argument('--voice'); ap.add_argument('--speed', type=float)
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--jobs', type=int, default=1, help='split the render into N segments (resumable)')
    ap.add_argument('--parallel', type=int, default=None, help='max segments rendering at once (default: all)')
    ap.add_argument('--at', default='0'); ap.add_argument('--scale', type=float, default=.5)
    ap.add_argument('--title'); ap.add_argument('--mode', choices=['peaceful', 'backrooms', 'dreamcore'], default='peaceful')
    ap.add_argument('--narrated', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'status':
        return cmd_status()
    if a.cmd == 'sound':
        sub, pid = a.project, a.project2
        sys.path.insert(0, str(ROOT))
        from audio.studio import run as studio
        c = cfg_of(pid); fmt = a.format or c['formats'][0]; vo = a.vo or c.get('voiceover', {}).get('mode', 'none')
        if sub == 'plan':
            return studio.cmd_plan(pid, a.mode, vo)
        if sub == 'generate':
            return studio.cmd_generate(pid)
        if sub == 'mix':
            return studio.cmd_mix(pid, fmt, vo)
        if sub == 'export':
            return studio.cmd_export(pid, fmt, vo)
        sys.exit('sound subcommands: plan, generate, mix, export')
    if not a.project:
        sys.exit('project id required')
    if a.cmd == 'new':
        return cmd_new(a.project, a.title or a.project, a.mode, a.narrated)
    cfg = cfg_of(a.project)
    fmt = a.format or cfg['formats'][0]
    mode = vo_mode(cfg, a.vo)
    if a.cmd == 'voiceover':
        step_voiceover(a.project, mode, a.voice, a.speed)
    elif a.cmd == 'stills':
        cmd_stills(a.project, fmt, mode, a.at, a.scale)
    elif a.cmd == 'render':
        step_render(a.project, fmt, mode, a.preview, a.jobs, a.parallel)
    elif a.cmd == 'audio':
        step_audio(a.project, fmt, mode)
    elif a.cmd == 'mux':
        step_mux(a.project, fmt, mode, a.preview)
    elif a.cmd == 'build':
        if mode != 'none':
            step_voiceover(a.project, mode, a.voice, a.speed)
        step_render(a.project, fmt, mode, a.preview, a.jobs, a.parallel)
        step_audio(a.project, fmt, mode)
        step_mux(a.project, fmt, mode, a.preview)


if __name__ == '__main__':
    main()
