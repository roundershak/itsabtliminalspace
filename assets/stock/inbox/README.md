# Drop stock clips here

1. Download clips (Pexels / Pixabay / your own footage). Prefer **1080p or 4K, 10–30 s, slow or static camera, no people**.
2. Put the files in this folder and add one row per file to `sources.csv` (source URL + licence).
3. Run `python3 -m stock.inbox` — each clip is probed (duration, resolution, fps, orientation), copied into
   `assets/stock/files/local/`, and registered in `assets/stock/library.json` with its licence. Already-imported files are skipped.

## Wishlist for the test video "The Pool After Closing" (peaceful, ~35 s)
Search terms in quotes. 6–10 clips total is plenty.
| # | Shot | Search for | Ideal |
|---|---|---|---|
| 1 | Opening wide: an empty indoor pool, calm water | "empty indoor swimming pool", "indoor pool no people" | static or very slow dolly, daylight through windows |
| 2 | Water surface detail / light on water | "pool water reflection", "caustics pool" | close, slow |
| 3 | Underwater or pool edge, ladder | "pool ladder", "underwater pool light" | calm |
| 4 | Empty corridor / changing room / tiled hallway | "empty hallway", "tiled corridor", "locker room empty" | symmetrical or off-axis, slow push |
| 5 | Sunlight through windows on an empty floor | "sunlight window empty room", "light rays window" | warm afternoon |
| 6 | Empty lobby / mall / hotel (transition beat) | "empty hotel lobby", "empty mall" | slow move |
| 7 | Exterior: fog or dusk over a building (optional) | "foggy morning building", "dusk empty parking lot" | static |
The ending (the pool that never ends) comes from our own engine render of the Halcyon Baths — the "generated" layer.
