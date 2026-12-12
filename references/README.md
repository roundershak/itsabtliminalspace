# Liminal Worlds — Visual Reference Library

The permanent visual standard for all productions. Start with **[VISUAL_BIBLE.md](VISUAL_BIBLE.md)**.

| Document | What it covers |
|---|---|
| [VISUAL_BIBLE.md](VISUAL_BIBLE.md) | Identity, the four modes, global rules, moodboard analysis, gap analysis of our current renders |
| [COLOR_AND_LIGHTING_GUIDE.md](COLOR_AND_LIGHTING_GUIDE.md) | Measured tonal language per mode, light recipes, colour pairs, grade starting values |
| [ARCHITECTURE_GUIDE.md](ARCHITECTURE_GUIDE.md) | Building types, believability anchors, scale, rules for impossible architecture, materials |
| [CAMERA_LANGUAGE.md](CAMERA_LANGUAGE.md) | Lens/height defaults, composition and movement vocabularies, variety rules, pacing |
| [VISUAL_QUALITY_CHECKLIST.md](VISUAL_QUALITY_CHECKLIST.md) | Automated + human checks before a render is final |
| [REFERENCE_INDEX.md](REFERENCE_INDEX.md) | Every reference: file, category, source, rights, what to borrow / avoid, measurements; coverage table |

Tools: `tools/reference_tools.py` (measure · swatch · **check frames against `visual_targets.json`**) ·
`tools/reference_index.py` (regenerate the index after adding references).

## Status (Dec 2026)
**Contains:**
- 2 founding moodboards (user-supplied), whole.
- 31 annotated tiles from those boards, filed by category.
- 6 owned look-dev frames from P1–P3.
- 3 owned negative examples (rejected frames).
- 4 measured palette sheets.
- Machine-readable tonal targets.

**This is a seed, not a complete library.** Most categories hold 1–2 references (three or more is the
working minimum), and every board tile is internal-only because its origin is unknown.

### Missing — collect next (with recorded rights)
| Category | What to find |
|---|---|
| `02/impossible_staircases` | real stairwells with odd geometry (scissor stairs, stairs to nowhere, Escher-like real buildings) |
| `02/service_tunnels` | utility tunnels, hospital basements, pipe galleries |
| `05/camera_movement` | short clips or contact sheets of reference moves (slow glide, crane rise, walking POV, dolly-zoom) |
| `06/aged_wallpaper` | close-ups of real wallpaper: seams, water stains, fading, peeling |
| `06/concrete_and_stone` | wet concrete, terrazzo, travertine, aggregate close-ups |
| `06/glass_and_reflections` | glazing bars, dirty panes, reflections at grazing angles |
| `07/generic_ai_looks` | examples of the look we refuse: over-smooth surfaces, blob signage, melted geometry, plastic skin-like materials |
| **Off-axis corridor framing, foreground occlusion, overhead plan views** | not yet represented in `05/` |
| **Real photographs** | every category. Photoreal is the goal, so real photography (your own, CC0/CC-BY, or licensed) should outnumber generated images |
| **Peaceful at different times of day** | morning overcast, noon, rainy afternoon (the boards lean heavily on sunset / dusk) |

Good rights-clean sources: your own photos; Unsplash and Pexels (free licences: check each image's
terms, and record them in the index); Wikimedia Commons (CC0 or CC-BY, credit); public-domain
architecture archives (e.g. US Library of Congress HABS/HAER).
