# Manual download list — test video "The Pool After Closing" (p04, ~35 s, vertical)

The smallest practical set is **5 clips** (plus 1 optional). The final shot, the pool that never
ends, is our own engine render (`exports/p01-summer-that-never-ended/…_vertical.mp4`), so nothing is
needed for it.

## Rules
- Download only **free Coverr clips**. **Skip anything marked Sponsored, iStock, Shutterstock or PremiumBeat** in the results.
- Choose the **largest free resolution** (1080p or 4K). Prefer **8–20 s** clips with a **static or very slow camera and no people**.
- Vertical clips are a bonus but not required: the editor reframes horizontal footage to 9:16 (keep the subject near the centre).
- Save each file **with the exact filename below** into `assets/stock/inbox/`, and paste each clip's page URL into `sources.csv`.

| # | Filename | Shot id | Narration beat | What to pick | Search (coverr.co) |
|---|---|---|---|---|---|
| 1 | `p04_01_pool_wide.mp4` | s_open | hook: *"Every pool has an hour after closing."* | Empty **indoor** pool, wide, calm water, daylight through windows | https://coverr.co/s?q=empty%20pool · https://coverr.co/s?q=indoor%20pool |
| 2 | `p04_02_water_surface.mp4` | s_water | quiet: *"The water stops moving…"* | Close-up of the water surface: ripples, reflections, light on water | https://coverr.co/s?q=pool%20water · https://coverr.co/s?q=water%20reflection |
| 3 | `p04_03_corridor.mp4` | s_corridor | memory / door: *"A corridor you never noticed."* | Empty corridor or hallway, tiled or institutional, slow push or static | https://coverr.co/s?q=empty%20hallway · https://coverr.co/s?q=corridor |
| 4 | `p04_04_window_light.mp4` | s_light | memory: *"…remember things that never happened here."* | Sunlight through windows onto an empty floor or wall, warm afternoon | https://coverr.co/s?q=sunlight%20window · https://coverr.co/s?q=empty%20room |
| 5 | `p04_05_empty_lobby.mp4` | s_lobby | door: *"A door left open."* | Empty lobby, hotel, mall or stairwell: any calm empty interior with depth | https://coverr.co/s?q=empty%20lobby · https://coverr.co/s?q=empty%20building |
| 6 *(optional)* | `p04_06_pool_detail.mp4` | s_ladder | quiet | Pool ladder, lane line, or underwater light | https://coverr.co/s?q=swimming%20pool |

If a search has nothing suitable, a calm empty interior with the same mood is better than a busy pool clip.

## sources.csv rows (fill in the page URL and author)
```
p04_01_pool_wide.mp4,<clip page URL>,Coverr License,<author>,pools,empty indoor pool wide
p04_02_water_surface.mp4,<clip page URL>,Coverr License,<author>,pools,pool water surface close-up
p04_03_corridor.mp4,<clip page URL>,Coverr License,<author>,corridors,empty corridor
p04_04_window_light.mp4,<clip page URL>,Coverr License,<author>,interiors,sunlight through window
p04_05_empty_lobby.mp4,<clip page URL>,Coverr License,<author>,interiors,empty lobby
p04_06_pool_detail.mp4,<clip page URL>,Coverr License,<author>,pools,pool detail (optional)
```
Then tell me, and I'll run `python3 -m stock.inbox` and build the video.
