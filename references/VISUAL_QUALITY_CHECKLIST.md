# Visual Quality Checklist

Run this before rendering a final and again on the final frames. Automated checks come first, and
the human review is still required.

## A. Automated (run it)
```bash
python3 lw.py stills <project> --at 0,5,10,15,19.9 --scale .5      # pick key moments of the shot list
python3 tools/reference_tools.py check <peaceful|backrooms|dreamcore|night_fog> build/<project>/stills/*.png
```
- [ ] black point p5, white point p95, mean luma, contrast, saturation and warm/cool balance are inside the mode's targets (`visual_targets.json`), or the exception is written into the shot list
- [ ] clipped highlights < 2 % of the frame · crushed shadows < 4 %
- [ ] first and last frame are identical, or exactly one frame apart, if the video loops

## B. Concept
- [ ] The location has a **name, an era, a function** and **one discovery**
- [ ] The atmospheric mode is single and committed (no random mixing of peaceful and horror)
- [ ] It is not a copy of any reference or of a known film, game or internet location
- [ ] The first 1–2 s already show the place's question or wonder

## C. Light & colour
- [ ] Every light has a visible or obvious source
- [ ] One warm and one cool family (or a deliberate monochrome with one accent)
- [ ] The palette is specific to this location, not the default yellow, blue or purple
- [ ] No excessive bloom, lens flare, faux-HDR halos, random particles, or full-frame colour wash
- [ ] Haze or fog adds depth planes and never erases the architecture

## D. Architecture & materials
- [ ] Scale is believable (doors, ceilings, stairs), or the break is intentional
- [ ] At least three believability anchors (fixtures, hardware, signage, wear)
- [ ] Materials vary: tile colour variation, wallpaper seams and stains, carpet wear, roughness changes
- [ ] Impossible elements have contact shadows, weathering and atmospheric perspective
- [ ] No mirror-perfect floors, blob signage, melted geometry or impossible text (AI and CG tells)

## E. Camera
- [ ] Vertical and horizontal are composed separately, with no crops
- [ ] Verticals are straight and there is no fisheye
- [ ] The opening device differs from the previous video's (see CAMERA_LANGUAGE §2)
- [ ] The camera move has a reason (reveal, rhythm, story) and does not repeat the last video's main move
- [ ] A centred one-point corridor is used only if the story demands it

## F. Technical
- [ ] No shimmering or aliasing on fine lines (grout, mullions, ceiling grids) in motion
- [ ] No z-fighting or shading artefacts (see the negative reference `LW_NEG_shading_zfight_pattern`)
- [ ] No banding in skies or fog (grain present)
- [ ] Correct output: 1080×1920 / 1920×1080, 30 fps, H.264, playable MP4 verified with ffprobe

## G. Human review (cannot be automated)
- [ ] Watched full-screen on a phone at normal brightness
- [ ] Watched once without sound: does the place still feel like a real place?
- [ ] Would you believe this location exists?
