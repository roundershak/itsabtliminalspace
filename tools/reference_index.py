"""Regenerate references/REFERENCE_INDEX.md from references/reference_index.json and the folder tree.
Add a reference: copy the image into its category folder, append an entry to reference_index.json
(file, category, source, rights, description, borrow, avoid) and run this script — it measures new files."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from reference_tools import measure

R = Path(__file__).resolve().parents[1] / 'references'
idx = json.loads((R / 'reference_index.json').read_text())
for e in idx:
    if 'measure' not in e:
        e['measure'] = measure(R.parent / e['file'])
(R / 'reference_index.json').write_text(json.dumps(idx, indent=1))
leaves = sorted(p.relative_to(R).as_posix() for p in R.glob('*/*') if p.is_dir())
count = {l: sum(1 for e in idx if e['category'] == l) for l in leaves}
counted_other = {'00_MASTER_VISUAL_IDENTITY/master_moodboard': 2, '00_MASTER_VISUAL_IDENTITY/color_palette': len(list((R / '00_MASTER_VISUAL_IDENTITY/color_palette').glob('*.png'))),
                 '00_MASTER_VISUAL_IDENTITY/visual_rules': len(list((R / '00_MASTER_VISUAL_IDENTITY/visual_rules').glob('*.json')))}
cov = []
for l in leaves:
    n = count[l] + counted_other.get(l, 0)
    status = '✅' if n >= 3 else ('🟡 thin' if n else '❌ empty — needs references')
    cov.append(f'| `{l}` | {n} | {status} |')
rows = []
for e in idx:
    m = e['measure']; f = e['file'].replace('references/', '')
    pal = ' '.join(f"`{p['hex']}`" for p in m['palette'][:4])
    owner = 'own' if 'Owned' in e['rights'] else 'user-supplied (internal only)'
    rows.append(f"| [{Path(f).name}]({f}) | {e['category']} | {e['source']} | {owner} | {e['description']} | **Borrow:** {e['borrow']} **Avoid:** {e['avoid']} | L {m['luma_mean']:.2f} · p5 {m['black_point_p5']:.2f} · S {m['saturation_mean']:.2f} · {pal} |")
md = f"""# Reference Index

{len(idx)} annotated references · regenerate with `python3 tools/reference_index.py` · source of truth: `reference_index.json`

## Usage rights
- **user-supplied (internal only):** tiles cropped from the two founding moodboards (kept whole in
  `00_MASTER_VISUAL_IDENTITY/master_moodboard/`). The original creator or generator is unknown and the
  tiles are likely AI-generated, so **no commercial rights are assumed**. Use them only to study light,
  colour and architecture: never publish, trace, use in thumbnails, or feed to an image model as an
  init or style image for published work.
- **own:** Liminal Worlds look-dev renders. Owned, free to use.
- **Adding web images:** record the URL, author and licence. Assume *all rights reserved* unless the
  licence says otherwise (CC0, CC-BY with credit, or your own photo). Reference-only use is still
  recorded.

## Workflow for every new reference
1. Pick the single best category (cross-reference others in the description).
2. Save as `<source>_<what-it-is>.png` in that folder.
3. Add an entry to `reference_index.json` with source, rights, description, **borrow**, **avoid**.
4. Run `python3 tools/reference_index.py` (it measures palette and tone automatically).

## Coverage
| Category | Items | Status |
|---|---|---|
{chr(10).join(cov)}

## References
| File | Category | Source | Rights | Description | Borrow / avoid | Measured |
|---|---|---|---|---|---|---|
{chr(10).join(rows)}
"""
(R / 'REFERENCE_INDEX.md').write_text(md)
print('\n'.join(cov))
