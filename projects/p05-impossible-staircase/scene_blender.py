# P05 — THE IMPOSSIBLE STAIRCASE (Blender test scene)
# A square stairwell built from ONE storey module repeated vertically; the camera rises exactly one storey
# per 4 s loop, so the ascent never ends. Every landing shows the same floor number: 1.
# Cheap by design: 8 meshes, 6 materials, 2 lights, depth fog in the shaders, no volumetrics.
LOOP_S = 4.0


def build(ctx):
    from engine.blender import templates
    t = templates.stair_loop(fps=ctx['fps'], seconds=LOOP_S, sign_text='1')
    return {'duration': LOOP_S, 'events': {**t['events'], 'loop_period': LOOP_S}}
