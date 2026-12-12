# Architecture Guide

The architecture *is* the character. Liminal Worlds buildings are believable late-20th-century public
and commercial interiors, observed precisely. Surrealism enters through **one** deliberate break in
logic, scale or connection.

## 1. Building types and their believability anchors
| Type | Anchors (things that make it real) | Library |
|---|---|---|
| Indoor pools | pool ladders, lane edges, overflow gutters, drain grates, depth markings, tiled dado, lifeguard chair, glazed roof structure, loungers | `01/abandoned_pools`, `06/tiles_and_water`, LW Halcyon Baths |
| Hotels / motels | patterned carpet, wainscot, sconces, brass room numbers, fire doors, ice machine alcove, CRT TV, bedside lamp, heavy curtains | `01/empty_hotels`, `04/dark_hotels`, LW Threshold House floor 4 |
| Malls / atria | balconies with glass balustrades, escalators, planters with a single tree, glazed vaults, polished stone, closed shopfronts with *readable* (fictional) signage | `01/empty_malls`, `03/surreal_gardens` |
| Schools | lockers, glossy terrazzo or lino, drop ceilings, notice boards, double doors with small windows, classroom desk rows | `01/sunlit_corridors`, `01/nostalgic_interiors`, `02/empty_schools` |
| Offices / backrooms | 0.6 m ceiling tiles, 1.2 m fluorescent panels, carpet, pinstripe or damask wallpaper with water stains, numbered doors, EXIT signs, evacuation plans | `02/yellow_corridors`, `02/endless_offices`, LW Meridian Annex |
| Underground / service | low ceilings, columns, wet concrete, sparse fixtures, pipe runs, painted bay numbers | `02/underground_spaces`, `02/service_tunnels` (needs refs) |
| Glasshouses / gardens | iron glazing bars, humidity haze, paths, bridges, dense layered planting | `01/indoor_gardens` |

**Scale truths.** Door 2.1 m · ceiling 2.6–3.2 m (offices, hotels), 10–18 m (pools, atria) · corridor 1.8–3.2 m wide · stair rise 0.17 m, tread 0.30–0.35 m. Breaking these is a choice, never an accident.

## 2. The language of liminality
1. **Transitional function.** Corridors, stairs, waiting rooms, lobbies, car parks: places built to pass through.
2. **Repetition.** Bays, columns, doors and panels at a fixed rhythm. Repetition makes a space feel infinite and makes a single error visible.
3. **Absence of use.** No people and no clutter, but *traces*: a towel, an open door, a stopped clock, a chair facing a wall.
4. **Period specificity.** Fixtures date the memory (1970s–2000s): CRTs, drop ceilings, terrazzo, brass, ribbed glass.
5. **Missing context.** No windows to the street, or windows onto the wrong outside (sky, another corridor).

## 3. Impossible architecture: rules for breaking reality
- **One break per space**, and design it like an architect would: a stair that leads into a cloud, a pool that continues through the wall, a corridor that loops, a door in a field.
- The break must be **readable in one look**. If a viewer needs narration to notice it, it is too subtle; if it is cartoonish, it is too loud.
- Impossible objects still obey physics locally: contact shadows, weathering, correct reflections, atmospheric perspective at distance.
- Prefer **connections** (this door opens onto that place) over floating objects. Connections feel like memory. Floating feels like fantasy.

## 4. Materials (see `06_MATERIALS_AND_DETAILS`)
| Material | Realistic behaviour to reproduce |
|---|---|
| Tiles + water | grout lines, slight colour variation per tile, caustics only under direct sun, absorption deepening teal with depth, fresnel reflections |
| Aged wallpaper | pattern at real scale (≈ 10–60 cm repeat), seams, water stains descending from the ceiling, sun-fading near windows |
| Concrete / stone | aggregate texture, damp patches, darker wet edges, roughness variation |
| Glass | mullions / glazing bars always visible; reflections stronger at grazing angles; dirt variation between panes |
| Fluorescent fixtures | diffuser grid, slightly different colour per tube, warm-up flicker, dead tubes |
| Carpet | pattern perspective, wear paths, flattened pile near doors |

## 5. What to avoid
- Architecture that only exists as a texture (flat walls, no skirting, sockets, vents or seams).
- Floors that are pure mirrors (an AI and CG tell).
- Copied famous interiors or recognisable film sets: no "Overlook hotel" carpets, and no unaltered internet-famous Backrooms level geometry.
