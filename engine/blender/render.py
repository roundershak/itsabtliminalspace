"""Blender render driver (runs in our normal Python). Finds Blender, renders frame segments (resumable),
encodes the PNG sequence with the same x264 settings as the WebGL engine, verifies, and writes a report.

  python3 -m engine.blender.render --scene projects/<id>/scene_blender.py --out build/<id>/video_vertical.mp4
        [--format vertical] [--profile eevee|eevee_draft|cycles|cycles_cpu] [--scale 1] [--timeline t.json]
        [--segments 4] [--events out.json --events-only] [--keep-frames]

Blender lookup order: $BLENDER_PATH -> `blender` on PATH -> Windows default install ->
engine/blender/.venv-bpy (bpy 5.3.1 module; CPU-only in the cloud).
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / 'engine' / 'blender' / 'run.py'
WIN_DEFAULT = r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'


def find_blender():
    for c in (os.environ.get('BLENDER_PATH'), shutil.which('blender'), WIN_DEFAULT if os.name == 'nt' else None):
        if c and Path(c).exists():
            return [c, '-b', '--factory-startup', '-P', str(RUN), '--'], 'blender'
    py = ROOT / 'engine' / 'blender' / '.venv-bpy' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if py.exists():
        return [str(py), str(RUN)], 'bpy-module'
    sys.exit('Blender not found: set BLENDER_PATH, put blender on PATH, or install bpy==5.3.1 into engine/blender/.venv-bpy')


def gpu_snapshot():
    try:
        r = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.used,memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() or None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scene', required=True); ap.add_argument('--out'); ap.add_argument('--format', default='vertical')
    ap.add_argument('--fps', default='30'); ap.add_argument('--profile', default='eevee'); ap.add_argument('--scale', default='1.0')
    ap.add_argument('--timeline'); ap.add_argument('--segments', type=int, default=4)
    ap.add_argument('--events'); ap.add_argument('--events-only', action='store_true'); ap.add_argument('--keep-frames', action='store_true')
    ap.add_argument('--crf', default='16'); ap.add_argument('--preset', default='slow')
    a = ap.parse_args()
    cmd, kind = find_blender()
    common = ['--scene', a.scene, '--format', a.format, '--fps', a.fps]
    if a.timeline:
        common += ['--timeline', a.timeline]
    ev = a.events or str(Path(a.out).with_suffix('.events.json'))
    subprocess.run(cmd + common + ['--events', ev, '--events-only'], check=True, capture_output=True)
    if a.events_only:
        print('events ->', ev); return
    meta = json.loads(Path(ev).read_text())
    fps = int(a.fps); total = round(meta['duration'] * fps)
    out = Path(a.out); frames = out.with_suffix('') .parent / (out.stem + '_frames'); frames.mkdir(parents=True, exist_ok=True)
    edges = [1 + round(total * i / a.segments) for i in range(a.segments + 1)]
    reports, t0 = [], time.time()
    vram = [gpu_snapshot()]
    for i in range(a.segments):
        s, e = edges[i], edges[i + 1] - 1
        if all((frames / f'{k:05d}.png').exists() for k in range(s, e + 1)):
            print(f'segment {i + 1}/{a.segments}: frames {s}-{e} already rendered — skipped'); continue
        rep = frames / f'report_seg{i}.json'
        t = time.time()
        r = subprocess.run(cmd + common + ['--profile', a.profile, '--scale', a.scale, '--frames-dir', str(frames), '--start', str(s), '--end', str(e), '--report', str(rep)],
                           capture_output=True, text=True)
        if r.returncode != 0 or not rep.exists():
            (frames / f'error_seg{i}.log').write_text(r.stdout[-20000:] + '\n' + r.stderr[-20000:])
            sys.exit(f'segment {i} failed (exit {r.returncode}); see {frames}/error_seg{i}.log — rerun to resume')
        reports.append(json.loads(rep.read_text())); vram.append(gpu_snapshot())
        print(f'segment {i + 1}/{a.segments}: frames {s}-{e} in {time.time() - t:.0f}s ({reports[-1]["s_per_frame"]} s/frame)', flush=True)
    pngs = sorted(glob.glob(str(frames / '*.png')))
    if len(pngs) != total:
        sys.exit(f'expected {total} frames, found {len(pngs)}')
    W, H = (1080, 1920) if a.format == 'vertical' else (1920, 1080)
    t = time.time()
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(fps), '-start_number', '1', '-i', str(frames / '%05d.png'),
                    '-vf', f'scale={W}:{H}:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-preset', a.preset, '-crf', a.crf, '-tune', 'grain',
                    '-movflags', '+faststart', str(out)], check=True)
    enc_s = time.time() - t
    n = int(subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(out)],
                           capture_output=True, text=True).stdout.strip())
    if n != total:
        sys.exit(f'encode frame count mismatch {n} != {total}')
    report = {'runner': kind, 'scene': a.scene, 'profile': a.profile, 'scale': float(a.scale), 'frames': total, 'duration_s': meta['duration'],
              'segments_rendered_this_run': len(reports), 'render_wall_s': round(sum(r['render_s'] for r in reports), 1),
              's_per_frame': round(sum(r['render_s'] for r in reports) / max(1, sum(r['frames'][1] - r['frames'][0] + 1 for r in reports)), 2) if reports else None,
              'encode_s': round(enc_s, 1), 'total_wall_s': round(time.time() - t0, 1), 'device': reports[0].get('device') if reports else None,
              'engine': reports[0].get('engine') if reports else None, 'blender': reports[0].get('blender') if reports else None,
              'scene_stats': reports[0].get('scene_stats') if reports else None, 'nvidia_smi': [v for v in vram if v], 'output': str(out)}
    out.with_suffix('.blender_report.json').write_text(json.dumps(report, indent=1))
    if not a.keep_frames:
        for p in pngs:
            os.remove(p)
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
