"""Liminal Worlds — cheap modular Blender kit (Blender / bpy 5.3.x).

Principle: build a module once, repeat it as linked duplicates (shared mesh data = no extra VRAM),
use few procedural materials, and fake depth with distance fog baked into the shaders (no volumetrics,
no compositor). Everything here works in Eevee (default) and Cycles.
"""
import math

import bpy

FOG = {'color': (0.42, 0.40, 0.36), 'start': 5.0, 'density': 0.11}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


# ------------------------------------------------------------------ geometry (from_pydata: fast, no ops)
def box_mesh(name, sx, sy, sz, origin=(0, 0, 0)):
    """Axis-aligned box mesh with its min corner at origin (+ size). UVs not needed (procedural, object coords)."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    ox, oy, oz = origin
    v = [(ox + x * sx, oy + y * sy, oz + z * sz) for z in (0, 1) for y in (0, 1) for x in (0, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    m = bpy.data.meshes.new(name)
    m.from_pydata(v, [], f)
    m.update()
    return m


def plane_mesh(name, sx, sy):
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    m = bpy.data.meshes.new(name)
    m.from_pydata([(-sx / 2, -sy / 2, 0), (sx / 2, -sy / 2, 0), (sx / 2, sy / 2, 0), (-sx / 2, sy / 2, 0)], [], [(0, 1, 2, 3)])
    m.update()
    return m


def merge_boxes(name, boxes):
    """One mesh from many boxes [(sx,sy,sz,(ox,oy,oz)), ...] — a module is a single object."""
    verts, faces = [], []
    for sx, sy, sz, (ox, oy, oz) in boxes:
        b = len(verts)
        verts += [(ox + x * sx, oy + y * sy, oz + z * sz) for z in (0, 1) for y in (0, 1) for x in (0, 1)]
        faces += [tuple(b + i for i in f) for f in [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]]
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, [], faces)
    m.update()
    return m


def obj(name, mesh, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), coll=None):
    o = bpy.data.objects.new(name, mesh)
    o.location = loc
    o.rotation_euler = rot
    if mat is not None and not mesh.materials:
        mesh.materials.append(mat)
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def instance(src, name, loc, rot=(0, 0, 0), scale=(1, 1, 1)):
    """Linked duplicate: shares mesh + materials with src (costs a transform, not memory)."""
    o = src.copy()
    o.name = name
    o.location = loc
    o.rotation_euler = rot
    o.scale = scale
    for c in src.users_collection:
        c.objects.link(o)
    return o


def module(name, objects):
    """Group objects into a collection so a whole module can be instanced as one."""
    c = bpy.data.collections.new(name)
    for o in objects:
        for uc in list(o.users_collection):
            uc.objects.unlink(o)
        c.objects.link(o)
    return c


def place_module(coll, name, loc, rot=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.instance_type = 'COLLECTION'
    e.instance_collection = coll
    e.location = loc
    e.rotation_euler = rot
    bpy.context.scene.collection.objects.link(e)
    return e


# ------------------------------------------------------------------ materials (procedural + distance fog)
def _fog_mix(nt, color_socket, emission_strength=0.0):
    """Blend a BSDF toward the fog colour by camera distance — fake atmosphere, zero render cost."""
    n, l = nt.nodes, nt.links
    cam = n.new('ShaderNodeCameraData')
    sub = n.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = FOG['start']
    l.new(cam.outputs['View Distance'], sub.inputs[0])
    mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = -FOG['density']
    l.new(sub.outputs[0], mul.inputs[0])
    ex = n.new('ShaderNodeMath'); ex.operation = 'EXPONENT'
    l.new(mul.outputs[0], ex.inputs[0])
    clamp = n.new('ShaderNodeClamp')
    l.new(ex.outputs[0], clamp.inputs['Value'])
    fog = n.new('ShaderNodeEmission'); fog.inputs['Color'].default_value = (*FOG['color'], 1); fog.inputs['Strength'].default_value = 1.0
    mix = n.new('ShaderNodeMixShader')
    l.new(clamp.outputs[0], mix.inputs['Fac'])          # fac 1 = surface, 0 = fog
    l.new(fog.outputs[0], mix.inputs[1])
    l.new(color_socket, mix.inputs[2])
    return mix.outputs[0]


def material(name, color=(0.8, 0.8, 0.8), rough=0.6, pattern=None, scale=4.0, variation=0.06, emission=None, fog=True):
    """pattern: None | 'tiles' | 'noise' | 'steps'. Per-object Random breaks up repetition cheaply."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; n, l = nt.nodes, nt.links
    n.clear()
    out = n.new('ShaderNodeOutputMaterial')
    if emission:
        em = n.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*emission[0], 1); em.inputs['Strength'].default_value = emission[1]
        l.new(em.outputs[0], out.inputs['Surface'])
        return m
    bsdf = n.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = rough
    base = n.new('ShaderNodeRGB'); base.outputs[0].default_value = (*color, 1)
    col = base.outputs[0]
    info = n.new('ShaderNodeObjectInfo')
    vary = n.new('ShaderNodeMix'); vary.data_type = 'RGBA'; vary.blend_type = 'MULTIPLY'
    vary.inputs['Factor'].default_value = variation
    l.new(col, vary.inputs['A']); l.new(info.outputs['Random'], vary.inputs['B'])
    col = vary.outputs['Result']
    if pattern:
        tc = n.new('ShaderNodeTexCoord')
        if pattern == 'tiles':
            tex = n.new('ShaderNodeTexBrick'); tex.inputs['Scale'].default_value = scale
            tex.inputs['Mortar Size'].default_value = 0.01; tex.offset = 0.0
            tex.inputs['Color1'].default_value = (1, 1, 1, 1); tex.inputs['Color2'].default_value = (0.93, 0.93, 0.93, 1)
            tex.inputs['Mortar'].default_value = (0.55, 0.55, 0.55, 1)
        else:
            tex = n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = scale
        l.new(tc.outputs['Object'], tex.inputs['Vector'])
        mul = n.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = 0.35 if pattern == 'noise' else 1.0
        l.new(col, mul.inputs['A']); l.new(tex.outputs['Color'], mul.inputs['B'])
        col = mul.outputs['Result']
    l.new(col, bsdf.inputs['Base Color'])
    surf = _fog_mix(nt, bsdf.outputs[0]) if fog else bsdf.outputs[0]
    l.new(surf, out.inputs['Surface'])
    return m


def world(color=FOG['color'], strength=1.0):
    w = bpy.data.worlds.new('World') if not bpy.context.scene.world else bpy.context.scene.world
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (*color, 1)
    bg.inputs['Strength'].default_value = strength
    out = w.node_tree.nodes.get('World Output') or w.node_tree.nodes.new('ShaderNodeOutputWorld')
    w.node_tree.links.new(bg.outputs[0], out.inputs['Surface'])
    return w


def light(name, kind, loc, energy, color=(1, 0.9, 0.75), size=0.5, rot=(0, 0, 0), shadow=True):
    d = bpy.data.lights.new(name, kind)
    d.energy = energy; d.color = color
    if hasattr(d, 'shadow_soft_size'):
        d.shadow_soft_size = size
    if kind == 'AREA':
        d.size = size
    d.use_shadow = shadow
    o = bpy.data.objects.new(name, d); o.location = loc; o.rotation_euler = rot
    bpy.context.scene.collection.objects.link(o)
    return o


def camera(name='Camera', lens_mm=18.0, sensor=36.0):
    d = bpy.data.cameras.new(name); d.lens = lens_mm; d.sensor_width = sensor; d.clip_start = 0.05; d.clip_end = 200
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def key(o, frame, loc=None, rot=None):
    if loc is not None:
        o.location = loc; o.keyframe_insert('location', frame=frame)
    if rot is not None:
        o.rotation_euler = rot; o.keyframe_insert('rotation_euler', frame=frame)


def linear_fcurves(o):
    """Constant-speed motion (needed for seamless loops)."""
    ad = o.animation_data
    if not ad or not ad.action:
        return
    curves = []
    if hasattr(ad.action, 'fcurves'):
        curves = ad.action.fcurves
    else:  # Blender 5.x layered actions
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves += list(bag.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def stats():
    tris = 0
    seen = set()
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
            seen.add(o.data.name)
        elif o.instance_type == 'COLLECTION' and o.instance_collection:
            for co in o.instance_collection.objects:
                if co.type == 'MESH':
                    tris += sum(len(p.vertices) - 2 for p in co.data.polygons)
                    seen.add(co.data.name)
    return {'triangles': tris, 'unique_meshes': len(seen), 'materials': len(bpy.data.materials),
            'lights': sum(1 for o in bpy.context.scene.objects if o.type == 'LIGHT'), 'images': len(bpy.data.images)}
