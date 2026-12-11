# External footage prompts

The three first videos are fully rendered in-house (Three.js/WebGL, procedural audio). These prompts
are for when you want **photoreal plates** from a text/image-to-video model to intercut with or
replace the procedural shots. Each prompt matches a shot in the corresponding shot list, keeps the
location's established identity, and specifies camera, lens, light and motion explicitly.

General rules for every prompt:
* empty spaces — no people, no animals, no text unless specified
* specify the camera move in metres and seconds; specify the lens; specify the time of day
* ask for "no camera shake" (A/C) or "subtle handheld walking motion" (B)
* generate 9:16 natively for Shorts; generate 16:9 separately for long-form (do not crop)
* negative prompt: people, crowds, monsters, creatures, gore, glitch effects, lens flares, text overlays, watermark, fisheye
