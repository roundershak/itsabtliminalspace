"""Import user-downloaded clips from assets/stock/inbox/ using sources.csv (skips already-imported files)."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stock.library import import_local, load  # noqa: E402

INBOX = Path(__file__).resolve().parents[1] / 'assets' / 'stock' / 'inbox'
rows = {r['filename']: r for r in csv.DictReader(l for l in open(INBOX / 'sources.csv') if not l.startswith('#'))}
lib = load()
done = {Path(v['file']).name for v in lib.values()}
for f in sorted(INBOX.iterdir()):
    if f.suffix.lower() not in ('.mp4', '.mov', '.webm', '.mkv', '.m4v'):
        continue
    if f.name in done:
        print(f'skip (already imported): {f.name}'); continue
    r = rows.get(f.name)
    if not r:
        print(f'!! {f.name}: no row in sources.csv — add source_url and license first'); continue
    aid = import_local(f, r['source_url'].split('/')[2] if '//' in r['source_url'] else 'local', r['license'], r['source_url'], r.get('author', ''),
                       r.get('category', ''), r.get('description', ''))
    e = load()[aid]
    print(f"imported {aid}: {e['width']}x{e['height']} {e['duration']}s {e['orientation']} — {e['license']} (commercial_ok={e['commercial_ok']})")
