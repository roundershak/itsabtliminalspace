"""Reusable scene templates. Each builds a small module set, repeats it, and returns
{'camera': obj, 'period_frames': n, 'events': {...}} — a scene file only picks a template and parameters."""
import math

import bpy

from engine.blender import kit


def stair_loop(fps=30, seconds=12.0, storeys_below=3, storeys_above=5, storey_h=3.0, inner=1.4, flight_w=1.1,
               steps_per_flight=5, palette=None, sign_text='1'):
    """Square switchback stairwell built from ONE storey module (4 flights + 4 landings + walls), repeated
    vertically as collection instances. The camera rises exactly one storey per loop -> endless ascent.
    Every landing carries the same floor number: you are always on floor 1."""
    p = {'wall': (0.78, 0.80, 0.74), 'step': (0.70, 0.69, 0.66), 'rail': (0.25, 0.22, 0.20), 'lamp': ((1.0, 0.78, 0.52), 6.0),
         'window': ((0.75, 0.85, 1.0), 9.0), **(palette or {})}
    kit.world((0.16, 0.16, 0.15), 0.8)               # dim ambient; materials fade to fog with distance
    m_wall = kit.material('wall', p['wall'], 0.85, 'noise', 3.0)
    m_step = kit.material('step', p['step'], 0.7, 'noise', 9.0, variation=0.12)
    m_rail = kit.material('rail', p['rail'], 0.4)
    m_lamp = kit.material('lamp', emission=p['lamp'])
    m_win = kit.material('window', emission=p['window'])
    half = inner / 2 + flight_w                      # outer half-size of the shaft
    rise = storey_h / 4                              # each flight climbs a quarter storey
    run = inner + flight_w                           # flight length along one side
    sh = rise / steps_per_flight; sd = run / steps_per_flight
    # ---- one flight (merged boxes) along +x, at y in [-half, -inner/2]
    boxes = [(sd, flight_w, sh * (i + 1), (-inner / 2 - flight_w / 2 + i * sd - run / 2 + flight_w / 2, -half, 0)) for i in range(steps_per_flight)]
    flight_mesh = kit.merge_boxes('flight', boxes)
    landing_mesh = kit.box_mesh('landing', flight_w, flight_w, 0.12, (-half, -half, -0.12))
    rail_mesh = kit.box_mesh('rail', run, 0.05, 0.05, (-run / 2, -inner / 2 - 0.05, 0.95))
    wall_mesh = kit.plane_mesh('wallplane', 2 * half, storey_h)
    lamp_mesh = kit.box_mesh('lampbox', 0.5, 0.12, 0.04, (-0.25, -0.06, 0))
    win_mesh = kit.plane_mesh('winplane', 0.9, 1.3)
    objs = []
    for k in range(4):                               # four sides, rotated 90° each, climbing a quarter storey
        a = k * math.pi / 2; z = k * rise
        f = kit.obj(f'flight{k}', flight_mesh, m_step, (0, 0, z), (0, 0, a)); objs.append(f)
        lnd = kit.obj(f'landing{k}', landing_mesh, m_step, (0, 0, z + rise), (0, 0, a + math.pi / 2)); objs.append(lnd)
        r = kit.obj(f'rail{k}', rail_mesh, m_rail, (0, 0, z), (0, 0, a)); objs.append(r)
        w = kit.obj(f'wall{k}', wall_mesh, m_wall, (0, 0, storey_h / 2), (math.pi / 2, 0, a))
        w.location = (math.sin(a) * half, -math.cos(a) * half, storey_h / 2); objs.append(w)
    lamp = kit.obj('lamp', lamp_mesh, m_lamp, (-half + 0.2, 0, storey_h - 0.05)); objs.append(lamp)
    win = kit.obj('window', win_mesh, m_win, (half - 0.01, 0.0, storey_h * 0.55), (math.pi / 2, 0, math.pi / 2)); objs.append(win)
    # floor sign: the same number on every storey
    tcurve = bpy.data.curves.new('sign', 'FONT'); tcurve.body = sign_text; tcurve.size = 0.45; tcurve.align_x = 'CENTER'
    sign = bpy.data.objects.new('sign', tcurve); sign.location = (0.0, half - 0.01, storey_h * 0.55); sign.rotation_euler = (math.pi / 2, 0, math.pi)
    tcurve.materials.append(kit.material('signmat', (0.08, 0.20, 0.18), 0.5)); bpy.context.scene.collection.objects.link(sign); objs.append(sign)
    # one warm lamp per storey lives INSIDE the module: every repeated floor gets its own pool of light for free
    lamp_light = kit.light('storey_lamp', 'POINT', (-half + 0.5, -half + 0.5, storey_h - 0.25), 260, (1.0, 0.80, 0.58), size=0.3)
    objs.append(lamp_light)
    storey = kit.module('storey', objs)
    for i in range(-storeys_below, storeys_above + 1):
        kit.place_module(storey, f'storey_{i}', (0, 0, i * storey_h))
    # ---- lights: one warm key per storey is too many shadows; use ONE shadowed area light high up + soft fill
    kit.light('top', 'AREA', (0, 0, storey_h * (storeys_above + 0.5)), 400, (0.85, 0.92, 1.0), size=inner, rot=(0, 0, 0))
    # ---- camera: in the central void, looking up the shaft; rises one storey per loop and turns a quarter
    cam = kit.camera(lens_mm=16)
    n = round(fps * seconds)
    # camera hugs one corner of the void and looks up the shaft (X-rot 90° = horizon, 180° = straight up)
    kit.key(cam, 1, (0.08, 0.08, 1.2), (math.radians(163), 0, math.radians(-45)))
    kit.key(cam, n + 1, (0.08, 0.08, 1.2 + storey_h), (math.radians(163), 0, math.radians(-45)))
    kit.linear_fcurves(cam)
    return {'camera': cam, 'period_frames': n, 'events': {'loop': 0.0}}


def corridor_treadmill(fps=30, seconds=12.0, segment=2.4, count=10, width=2.2, height=2.6, palette=None):
    """Corridor built from ONE segment module repeated `count` times; camera moves exactly one segment per loop."""
    p = {'wall': (0.80, 0.70, 0.36), 'floor': (0.40, 0.36, 0.20), 'ceil': (0.82, 0.80, 0.70), 'panel': ((1.0, 0.95, 0.75), 8.0), **(palette or {})}
    kit.world(kit.FOG['color'], 0.6)
    mw = kit.material('cwall', p['wall'], 0.85, 'noise', 6.0); mf = kit.material('cfloor', p['floor'], 0.95, 'noise', 14.0)
    mc = kit.material('cceil', p['ceil'], 0.9, 'tiles', 4.0); mp = kit.material('cpanel', emission=p['panel'])
    objs = [kit.obj('floor', kit.box_mesh('seg_floor', width, segment, 0.05, (-width / 2, 0, -0.05)), mf),
            kit.obj('ceil', kit.box_mesh('seg_ceil', width, segment, 0.05, (-width / 2, 0, height)), mc),
            kit.obj('wl', kit.box_mesh('seg_wl', 0.05, segment, height, (-width / 2 - 0.05, 0, 0)), mw),
            kit.obj('wr', kit.box_mesh('seg_wr', 0.05, segment, height, (width / 2, 0, 0)), mw),
            kit.obj('panel', kit.box_mesh('seg_panel', 0.6, 1.2, 0.02, (-0.3, segment / 2 - 0.6, height - 0.02)), mp)]
    seg = kit.module('segment', objs)
    for i in range(-1, count):
        kit.place_module(seg, f'seg_{i}', (0, i * segment, 0))
    cam = kit.camera(lens_mm=20)
    n = round(fps * seconds)
    kit.key(cam, 1, (0.0, 0.0, 1.6), (math.radians(90), 0, 0))
    kit.key(cam, n + 1, (0.0, segment, 1.6), (math.radians(90), 0, 0))
    kit.linear_fcurves(cam)
    kit.light('key', 'AREA', (0, segment * count / 3, height - 0.1), 300, (1.0, 0.95, 0.8), size=1.5)
    return {'camera': cam, 'period_frames': n, 'events': {'loop': 0.0}}


TEMPLATES = {'stair_loop': stair_loop, 'corridor_treadmill': corridor_treadmill}
