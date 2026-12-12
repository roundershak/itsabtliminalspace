"""Per-location looks for the hybrid editor (see docs/visual-production-plan.md).

A look supplies defaults for a shot's `grade` (the shot can still override any key):
  black / white  target p5 / p95 luma after levels (real blacks, held highlights)
  gamma          < 1 darkens the midtones
  saturation, warm, tint_shadows / tint_highlights (split toning, RGB offsets)
  contrast       S-curve strength around mid-grey (0 = none)
  clarity        local-contrast amount (large-radius unsharp on luma)
"""

LOOKS = {
    # classic yellow office corridor: sickly fluorescent green in the mids, amber highlights, olive shadows
    'yellow_office': {'black': .05, 'white': .74, 'gamma': .86, 'saturation': .72, 'warm': -.02,
                      'tint_shadows': [-.015, .03, -.03], 'tint_highlights': [.03, .03, -.04], 'contrast': .12, 'clarity': .25},
    # poolrooms: deep cyan / teal water, cool tile, dark blue shadows
    'poolrooms': {'black': .05, 'white': .78, 'gamma': .9, 'saturation': 1.1, 'warm': -.03,
                  'tint_shadows': [-.03, .005, .035], 'tint_highlights': [-.01, .02, .025], 'contrast': .1, 'clarity': .25},
    # empty hotel: cold slate-blue base, warm practicals kept warm
    'hotel': {'black': .045, 'white': .74, 'gamma': .84, 'saturation': .45, 'warm': -.15,
              'tint_shadows': [-.05, -.01, .07], 'tint_highlights': [.05, .02, -.03], 'contrast': .14, 'clarity': .22},
    # empty mall / waiting area: muted green-gray, amber light
    'mall': {'black': .05, 'white': .76, 'gamma': .86, 'saturation': .35, 'warm': -.08,
             'tint_shadows': [-.035, .035, -.01], 'tint_highlights': [.04, .03, -.04], 'contrast': .12, 'clarity': .22},
    # impossible staircase: neutral concrete, one warm lamp per floor, fog to black
    'stairwell': {'black': .04, 'white': .78, 'gamma': .86, 'saturation': .85, 'warm': .01,
                  'tint_shadows': [-.01, -.005, .015], 'tint_highlights': [.04, .02, -.03], 'contrast': .15, 'clarity': .3},
}


def resolve(shot):
    """Return the shot's grade overrides with the look's defaults underneath."""
    base = dict(LOOKS.get(shot.get('look'), {}))
    base.update(shot.get('grade', {}))
    return base
