# P07 — THE POOLROOMS HAVE NO EXIT — Blender (Cycles) version, classic daylight Poolrooms.
# Style references (user-supplied, used for visual language only, no composition copied): white tiles on
# every surface, rounded architecture, cylindrical columns, round tunnels, soft diffuse daylight, pale
# aqua water. Built cheaply: one tile material, one water material, primitive geometry reused per shot.
# Shot is chosen with the env var P07_SHOT (hook | tunnel | stairs | still | count | sign | twist).
import math
import os

import bpy

from engine.blender import kit

SHOT = os.environ.get('P07_SHOT', 'hook')
WATER = 0.0


# ------------------------------------------------------------------ materials
def tile_mat(name='tile', color=(0.86, 0.87, 0.83), scale=3.3, mortar=(0.50, 0.53, 0.51)):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new('ShaderNodeOutputMaterial'); b = n.new('ShaderNodeBsdfPrincipled')
    tc = n.new('ShaderNodeTexCoord')
    br = n.new('ShaderNodeTexBrick'); br.offset = 0.0; br.squash = 1.0
    br.inputs['Scale'].default_value = scale; br.inputs['Mortar Size'].default_value = 0.022
    br.inputs['Brick Width'].default_value = 0.5; br.inputs['Row Height'].default_value = 0.5
    br.inputs['Color1'].default_value = (*color, 1); br.inputs['Color2'].default_value = tuple(c * .97 for c in color) + (1,)
    br.inputs['Mortar'].default_value = (*mortar, 1)
    l.new(tc.outputs['Object'], br.inputs['Vector'])
    l.new(br.outputs['Color'], b.inputs['Base Color'])
    rough = n.new('ShaderNodeMapRange'); rough.inputs['To Min'].default_value = .08; rough.inputs['To Max'].default_value = .6
    l.new(br.outputs['Fac'], rough.inputs['Value']); l.new(rough.outputs['Result'], b.inputs['Roughness'])
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .25
    l.new(br.outputs['Fac'], bump.inputs['Height']); l.new(bump.outputs['Normal'], b.inputs['Normal'])
    l.new(b.outputs[0], out.inputs['Surface'])
    return m


def pool_tile_mat():
    return tile_mat('pooltile', (0.16, 0.62, 0.66), 3.3, (0.08, 0.36, 0.40))


def water_mat():
    """Cheap, correct-looking pool water: transparent aqua body (light reaches the floor directly, no
    refractive-caustics problem) + sharp fresnel reflection + animated ripple bump + light absorption volume."""
    if 'water' in bpy.data.materials:
        return bpy.data.materials['water']
    m = bpy.data.materials.new('water'); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new('ShaderNodeOutputMaterial')
    tr = n.new('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.30, 0.86, 0.86, 1)
    gl = n.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.03
    fr = n.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.333
    tex = n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = 1.6; tex.inputs['Detail'].default_value = 3.0
    tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping')
    l.new(tc.outputs['Object'], mp.inputs['Vector']); l.new(mp.outputs['Vector'], tex.inputs['Vector'])
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .2; bump.inputs['Distance'].default_value = .02
    l.new(tex.outputs['Fac'], bump.inputs['Height']); l.new(bump.outputs['Normal'], gl.inputs['Normal']); l.new(bump.outputs['Normal'], fr.inputs['Normal'])
    mix = n.new('ShaderNodeMixShader')
    l.new(fr.outputs[0], mix.inputs['Fac']); l.new(tr.outputs[0], mix.inputs[1]); l.new(gl.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs['Surface'])
    vol = n.new('ShaderNodeVolumeAbsorption'); vol.inputs['Color'].default_value = (0.08, 0.72, 0.74, 1); vol.inputs['Density'].default_value = 0.28
    l.new(vol.outputs[0], out.inputs['Volume'])
    mp.inputs['Location'].default_value = (0, 0, 0); mp.inputs['Location'].keyframe_insert('default_value', frame=1)
    mp.inputs['Location'].default_value = (0.5, 0.35, 0.7); mp.inputs['Location'].keyframe_insert('default_value', frame=240)
    return m


def exit_mat():
    return kit.material('exitglow', emission=((0.25, 1.0, 0.45), 14.0))


# ------------------------------------------------------------------ geometry helpers
def cyl(name, r, h, loc, mat, verts=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return o


def box(name, size, loc, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = size; o.data.materials.append(mat)
    bpy.ops.object.transform_apply(scale=True)
    return o


def ring(name, r_in, r_out, depth, loc, mat, rot=(math.pi / 2, 0, 0)):
    """A round tunnel section (tube) — arches you can see through."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r_out, depth=depth, location=loc, rotation=rot)
    outer = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r_in, depth=depth * 1.2, location=loc, rotation=rot)
    inner = bpy.context.active_object
    mod = outer.modifiers.new('cut', 'BOOLEAN'); mod.object = inner; mod.operation = 'DIFFERENCE'
    bpy.context.view_layer.objects.active = outer; bpy.ops.object.modifier_apply(modifier='cut')
    bpy.data.objects.remove(inner)
    outer.name = name; outer.data.materials.append(mat); bpy.ops.object.shade_smooth()
    return outer


def water_plane(name, sx, sy, loc, depth=1.6):
    """Water as a closed box (surface + volume) so absorption tints what you see through it."""
    return box(name, (sx, sy, depth), (loc[0], loc[1], WATER - depth / 2), water_mat())


def daylight(strength=1.0):
    w = bpy.data.worlds.new('sky'); bpy.context.scene.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.92, 0.95, 1.0, 1); bg.inputs['Strength'].default_value = 0.4 * strength
    return w


def skylight(loc, size, energy):
    d = bpy.data.lights.new('sky', 'AREA'); d.size = size; d.energy = energy; d.color = (1.0, 0.97, 0.92)
    o = bpy.data.objects.new('sky', d); o.location = loc; bpy.context.scene.collection.objects.link(o)
    o.visible_glossy = False          # no mirror blobs in the water: it reflects the tiled ceiling instead
    return o


def sun(rot, strength=3.0):
    d = bpy.data.lights.new('sun', 'SUN'); d.energy = strength; d.angle = 0.03; d.color = (1.0, 0.95, 0.86)
    o = bpy.data.objects.new('sun', d); o.rotation_euler = rot; bpy.context.scene.collection.objects.link(o)
    return o


def cam_path(keys, lens=20):
    """keys: [(frame, (x,y,z), (pitch_deg, yaw_deg))]. Pitch 90 = horizon, <90 looks down; yaw 180 = looking -Y."""
    cam = kit.camera(lens_mm=lens)
    for f, loc, (p, y) in keys:
        kit.key(cam, f, loc, (math.radians(p), 0, math.radians(y)))
    return cam


def text3d(name, body, loc, size, mat, rot=(0, 0, 0), extrude=0.03):
    c = bpy.data.curves.new(name, 'FONT'); c.body = body; c.size = size; c.extrude = extrude; c.align_x = 'CENTER'; c.align_y = 'CENTER'
    o = bpy.data.objects.new(name, c); o.location = loc; o.rotation_euler = rot; c.materials.append(mat)
    bpy.context.scene.collection.objects.link(o)
    return o


# ------------------------------------------------------------------ rooms (each shot builds only what it sees)
def room_hall():
    T = tile_mat(); PT = pool_tile_mat()
    box('floor', (40, 60, 0.2), (0, -20, -1.7), PT)
    box('deck_l', (12, 60, 1.8), (-14, -20, -0.8), T); box('deck_r', (12, 60, 1.8), (14, -20, -0.8), T)
    box('ceiling', (40, 60, 0.3), (0, -20, 5.2), T)
    box('wall_back', (40, 0.4, 7.2), (0, -48, 1.8), T)
    box('wall_l', (0.4, 60, 7.2), (-19.8, -20, 1.8), T); box('wall_r', (0.4, 60, 7.2), (19.8, -20, 1.8), T)
    water_plane('water', 16, 60, (0, -20))
    for z in (-6, -16, -26, -36):
        for x in (-8.6, 8.6):
            cyl(f'col_{x}_{z}', 0.55, 6.9, (x, z, 1.75), T)
    for z in (-4, -16, -28, -40):
        skylight((0, z, 5.0), 9.0, 2600)
    return T


def room_tunnel():
    """Round tiled tunnel over water: ring after ring, light leaking through the joints."""
    T = tile_mat(); PT = pool_tile_mat()
    for i in range(12):
        y = -i * 3.2
        ring(f'ring{i}', 2.5, 3.1, 2.9, (0, y, 0.6), T)
    box('floor', (6, 50, 0.2), (0, -18, -1.2), PT)
    water_plane('water', 5.2, 50, (0, -18), depth=1.2)
    for i in range(12):
        skylight((0, -i * 3.2 - 1.6, 3.9), 1.2, 420)   # light falls in through every joint between rings
    skylight((0, -40, 0.8), 3.0, 1200)                   # brighter at the far end
    return T


def room_stair():
    """A round room where a spiral stair climbs out of the water toward a light in the ceiling."""
    T = tile_mat(); PT = pool_tile_mat()
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=7, depth=8, location=(0, -8, 2.4))
    shell = bpy.context.active_object; shell.data.materials.append(T); shell.name = 'shell'
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.flip_normals(); bpy.ops.object.mode_set(mode='OBJECT')
    box('floor', (16, 16, 0.2), (0, -8, -1.7), PT)
    water_plane('water', 14, 14, (0, -8))
    cyl('core', 0.6, 8, (0, -8, 2.4), T)
    for k in range(22):
        a = k * 0.32; z = -0.6 + k * 0.24
        box(f'step{k}', (1.6, 0.5, 0.16), (math.cos(a) * 1.4, -8 + math.sin(a) * 1.4, z), T, rot=(0, 0, a))
    skylight((0, -8, 6.2), 3.0, 1700)
    skylight((-5, -3, 4.0), 5.0, 450)
    return T


def ladder(x, y):
    m = kit.material('chrome', (0.8, 0.82, 0.84), 0.12)
    for dx in (-0.28, 0.28):
        bpy.ops.curve.primitive_bezier_curve_add(location=(0, 0, 0))
        c = bpy.context.active_object; c.data.bevel_depth = 0.025; c.data.materials.append(m)
        sp = c.data.splines[0]; p0, p1 = sp.bezier_points
        p0.co = (x + dx, y + 0.35, -1.0); p0.handle_left = p0.co; p0.handle_right = (x + dx, y + 0.35, 0.6)
        p1.co = (x + dx, y - 0.25, 0.9); p1.handle_left = (x + dx, y + 0.3, 1.2); p1.handle_right = p1.co


def build_shot(ctx):
    sc = bpy.context.scene; fps = ctx['fps']
    sc.render.use_persistent_data = True
    daylight()
    G = exit_mat()
    if SHOT == 'hook':        # water level in the hall, a round opening glowing at the far end
        room_hall(); ring('mouth', 2.2, 3.0, 2.0, (0, -47.5, 0.6), tile_mat()); skylight((0, -52, 3.0), 4.0, 2000)
        dur = 4.8; n = round(dur * fps)
        cam_path([(1, (1.2, 2.0, 0.35), (90, 180)), (n, (0.6, -6.0, 0.4), (91, 180))], 18)
    elif SHOT == 'tunnel':    # gliding through the round tunnel: another pool on the other side
        room_tunnel(); dur = 4.6; n = round(dur * fps)
        cam_path([(1, (0.0, 3.0, 0.45), (92, 180)), (n, (0.0, -8.0, 0.4), (92, 180))], 18)
    elif SHOT == 'stairs':    # a spiral stair rising out of the water
        room_stair(); dur = 3.9; n = round(dur * fps)
        cam_path([(1, (3.3, -3.4, 0.5), (100, 140)), (n, (2.8, -4.0, 0.9), (104, 130))], 20)   # inside the shell (radius ~6.8)
    elif SHOT == 'surface':   # "just the water, moving": low over the ripples, columns mirrored in it
        room_hall(); dur = 2.6; n = round(dur * fps)
        cam_path([(1, (3.0, -12.0, 0.9), (62, 205)), (n, (3.3, -12.7, 0.85), (64, 210))], 22)
    elif SHOT == 'still':     # the ladder and moving water: "like someone just got out"
        room_hall(); ladder(-8.2, -10.0); dur = 3.5; n = round(dur * fps)
        cam_path([(1, (-5.4, -6.0, 1.1), (62, 150)), (n, (-5.6, -6.4, 1.0), (60, 148))], 24)
    elif SHOT == 'count':     # high and wide: pools beyond pools
        room_hall(); dur = 3.4; n = round(dur * fps)
        for k in range(1, 4):
            box(f'next{k}', (16, 0.5, 1.0), (0, -48 - 0.1, 0.0), tile_mat())
        cam_path([(1, (0.0, 8.0, 3.2), (80, 180)), (n, (0.0, 10.0, 4.4), (76, 180))], 16)
    elif SHOT in ('sign', 'twist'):   # the deep end: a green EXIT at the bottom
        room_hall()
        text3d('exit', 'EXIT', (0, -30, -1.58), 0.9, G, rot=(0, 0, math.pi), extrude=0.02)
        text3d('arrow', '\u25bc', (-1.65, -30, -1.58), 0.8, G, rot=(0, 0, math.pi), extrude=0.02)
        glow = bpy.data.lights.new('exitlight', 'AREA'); glow.size = 2.5; glow.energy = 160; glow.color = (0.3, 1.0, 0.5)
        go = bpy.data.objects.new('exitlight', glow); go.location = (0.3, -30, -1.3); sc.collection.objects.link(go)
        if SHOT == 'sign':
            dur = 5.6; n = round(dur * fps)
            cam_path([(1, (0.0, -22.0, 1.9), (82, 180)), (n, (0.0, -23.2, 1.9), (48, 180))], 20)
        else:
            dur = 6.6; n = round(dur * fps)
            cam_path([(1, (0.0, -25.5, 1.4), (38, 180)), (n, (0.0, -28.6, -0.45), (12, 180))], 20)   # sinks below the surface
    else:
        raise SystemExit(f'unknown shot {SHOT}')
    for o in list(bpy.data.objects):
        if o.type == 'CAMERA':
            kit.linear_fcurves(o)
    return dur


def look(scene):
    # the engine's run.py sets the AgX look after build(); exposure is ours
    scene.view_settings.exposure = 0.15


def build(ctx):
    dur = build_shot(ctx)
    look(bpy.context.scene)
    return {'duration': dur, 'events': {'shot': SHOT}}
