"""Runs INSIDE Blender 5.3.x:  blender -b --factory-startup -P engine/blender/run.py -- <args>
(or with the bpy module:     engine/blender/.venv-bpy/bin/python engine/blender/run.py <args>)

  --scene projects/<id>/scene_blender.py  --format vertical|horizontal  --fps 30
  --profile eevee|eevee_draft|cycles|cycles_cpu  [--timeline timing.json]  [--scale 1.0]
  --events out.json [--events-only]  |  --frames-dir DIR --start N --end M   (1-based, inclusive)
  --report out.json   (device, engine, timings, scene stats)
Scene contract: scene_blender.py defines build(ctx) -> {'duration': s, 'events': {...}}.
"""
import importlib.util
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
import bpy  # noqa: E402

SIZES = {'vertical': (1080, 1920), 'horizontal': (1920, 1080)}


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    out = {}
    i = 0
    while i < len(a):
        k = a[i][2:]
        if i + 1 < len(a) and not a[i + 1].startswith('--'):
            out[k] = a[i + 1]; i += 2
        else:
            out[k] = True; i += 1
    return out


def enable_cycles_device(prefer=('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL')):
    import addon_utils
    addon_utils.enable('cycles', default_set=True)
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in prefer:
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == kind]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == kind
                return 'GPU', kind, [d.name for d in devs]
        except Exception:
            continue
    prefs.compute_device_type = 'NONE'
    return 'CPU', 'CPU', ['CPU']


def apply_profile(scene, profile, W, H, scale):
    r = scene.render
    r.resolution_x, r.resolution_y = W, H
    r.resolution_percentage = int(round(100 * scale))
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.film_transparent = False
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    info = {'profile': profile}
    if profile.startswith('eevee'):
        r.engine = 'BLENDER_EEVEE'
        e = scene.eevee
        e.taa_render_samples = 8 if profile == 'eevee_draft' else 32
        for attr, val in (('use_shadows', True), ('use_raytracing', profile != 'eevee_draft')):
            if hasattr(e, attr):
                setattr(e, attr, val)
        info.update(engine='BLENDER_EEVEE')
    else:
        dev, kind, names = enable_cycles_device() if profile == 'cycles' else ('CPU', 'CPU', ['CPU'])
        r.engine = 'CYCLES'
        c = scene.cycles
        c.device = dev
        c.samples = 96 if profile == 'cycles' else 24
        c.use_adaptive_sampling = True
        c.use_denoising = True
        try:
            c.denoiser = 'OPTIX' if kind == 'OPTIX' else 'OPENIMAGEDENOISE'
        except Exception:
            pass
        c.max_bounces = 6
        c.seed = 7
        c.use_animated_seed = False
        info.update(engine='CYCLES', device=dev, backend=kind, devices=names, samples=c.samples)
    return info


def main():
    a = args()
    fmt = a.get('format', 'vertical'); fps = int(a.get('fps', 30)); W, H = SIZES[fmt]
    timeline = json.load(open(a['timeline'])) if a.get('timeline') else None
    spec = importlib.util.spec_from_file_location('scene_blender', os.path.join(ROOT, a['scene']))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    t0 = time.time()
    from engine.blender import kit
    scene = kit.reset_scene()
    scene.render.fps = fps
    meta = mod.build({'format': fmt, 'fps': fps, 'width': W, 'height': H, 'timeline': timeline, 'params': {}})
    total = round(meta['duration'] * fps)
    scene.frame_start, scene.frame_end = 1, total
    build_s = time.time() - t0
    if a.get('events'):
        json.dump({'duration': meta['duration'], 'events': {**meta.get('events', {}), 'duration': meta['duration']}}, open(a['events'], 'w'), indent=1)
    if a.get('events-only'):
        return
    info = apply_profile(scene, a.get('profile', 'eevee'), W, H, float(a.get('scale', 1.0)))
    start, end = int(a.get('start', 1)), int(a.get('end', total))
    scene.frame_start, scene.frame_end = start, end
    os.makedirs(a['frames-dir'], exist_ok=True)
    scene.render.filepath = os.path.join(a['frames-dir'], '#####')
    scene.render.use_overwrite = False  # resume: existing frames are skipped
    scene.render.use_placeholder = False
    t1 = time.time()
    bpy.ops.render.render(animation=True)
    rt = time.time() - t1
    if info['engine'] == 'BLENDER_EEVEE':
        try:
            import gpu
            info['device'] = f"{gpu.platform.vendor_get()} | {gpu.platform.renderer_get()} | {gpu.platform.backend_type_get()}"
        except Exception as e:
            info['device'] = f'unknown ({e})'
    if a.get('report'):
        json.dump({**info, 'blender': bpy.app.version_string, 'frames': [start, end], 'build_s': round(build_s, 2), 'render_s': round(rt, 1),
                   's_per_frame': round(rt / max(1, end - start + 1), 2), 'scene_stats': kit.stats(), 'resolution': [scene.render.resolution_x * scene.render.resolution_percentage // 100,
                   scene.render.resolution_y * scene.render.resolution_percentage // 100]}, open(a['report'], 'w'), indent=1)


if __name__ == '__main__':
    main()
