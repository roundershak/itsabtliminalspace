"""Stock footage library: search adapters + a de-duplicated local cache with licence metadata.

Sources
  commons   Wikimedia Commons (keyless; licence from structured metadata)          — working here
  pexels    Pexels API (needs a key: proxy-injected credential or PEXELS_API_KEY)    — adapter ready
  pixabay   Pixabay API (needs PIXABAY_API_KEY)                                     — adapter ready
  local     files you downloaded yourself: `python3 -m stock.library import <file> --source ... --license ... --url ...`
Not used: Mixkit (its User Terms forbid scripted downloading), Internet Archive (licences are
uploader-declared and unreliable).

Library: assets/stock/library.json  {asset_id: {source, source_id, title, page_url, file, license, license_url,
         attribution, commercial_ok, share_alike, category, tags, duration, width, height, fps, orientation, description}}
An asset is downloaded once (keyed by source:id); re-requests reuse the cached file.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'assets' / 'stock' / 'library.json'
FILES = ROOT / 'assets' / 'stock' / 'files'
UA = 'LiminalWorldsStockFetcher/0.1 (Commons API client; polite, single-threaded)'

# licence policy: what may enter a monetised edit
POLICY = {
    'CC0': (True, False), 'Public domain': (True, False), 'PD': (True, False), 'Pexels License': (True, False),
    'Pixabay Content License': (True, False), 'Coverr License': (True, False), 'Mixkit Stock Video Free License': (True, False), 'CC BY': (True, False), 'CC BY-SA': (True, True),
}


def classify(lic: str):
    lic = (lic or '').strip()
    if re.match(r'CC0', lic) or 'public domain' in lic.lower() or lic.upper().startswith('PD'):
        return True, False
    if re.match(r'CC BY-SA', lic):
        return True, True
    if re.match(r'CC BY(?!-N)', lic):
        return True, False
    if lic in POLICY:
        return POLICY[lic]
    return False, False   # NC, ND, unknown -> not allowed


def load():
    return json.loads(LIB.read_text()) if LIB.exists() else {}


def save(lib):
    LIB.parent.mkdir(parents=True, exist_ok=True)
    LIB.write_text(json.dumps(lib, indent=1))


def http_json(url, headers=None, tries=6, wait=40):
    for i in range(tries):
        req = urllib.request.Request(url, headers={'User-Agent': UA, **(headers or {})})
        try:
            return json.loads(urllib.request.urlopen(req, timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < tries - 1:
                time.sleep(wait); continue
            raise


# ------------------------------------------------------------------ search adapters -> normalised candidates
def search_commons(query, limit=20):
    q = urllib.parse.quote(f'{query} filetype:video')
    url = (f'https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch={q}&gsrnamespace=6&gsrlimit={limit}'
           '&prop=imageinfo&iiprop=url|size|mediatype|extmetadata&iiextmetadatafilter=LicenseShortName|Artist|ImageDescription|LicenseUrl&format=json')
    return parse_commons(http_json(url))


def parse_commons(d):
    out = []
    for p in d.get('query', {}).get('pages', {}).values():
        ii = p['imageinfo'][0]; em = ii.get('extmetadata', {})
        lic = em.get('LicenseShortName', {}).get('value', '')
        strip = lambda s: re.sub('<[^>]+>', '', s or '').strip()
        out.append({'source': 'commons', 'source_id': p['title'], 'title': p['title'][5:], 'page_url': ii.get('descriptionurl'),
                    'download_url': ii.get('url'), 'width': ii.get('width'), 'height': ii.get('height'), 'bytes': ii.get('size'),
                    'license': lic, 'license_url': em.get('LicenseUrl', {}).get('value', ''), 'author': strip(em.get('Artist', {}).get('value')),
                    'description': strip(em.get('ImageDescription', {}).get('value'))[:300]})
    return out


def search_pexels(query, limit=15, orientation=None):
    key = os.environ.get('PEXELS_API_KEY')   # or a proxy-injected credential for api.pexels.com
    h = {'Authorization': key} if key else {}
    url = f'https://api.pexels.com/videos/search?query={urllib.parse.quote(query)}&per_page={limit}' + (f'&orientation={orientation}' if orientation else '')
    d = http_json(url, h)
    out = []
    for v in d.get('videos', []):
        f = max((x for x in v['video_files'] if x.get('width')), key=lambda x: (x['width'] <= 3840, x['width']))
        out.append({'source': 'pexels', 'source_id': str(v['id']), 'title': v['url'].rstrip('/').split('/')[-1], 'page_url': v['url'],
                    'download_url': f['link'], 'width': f['width'], 'height': f['height'], 'duration': v.get('duration'),
                    'license': 'Pexels License', 'license_url': 'https://www.pexels.com/license/', 'author': v.get('user', {}).get('name', ''),
                    'description': query})
    return out


def search_pixabay(query, limit=15):
    key = os.environ.get('PIXABAY_API_KEY')
    if not key:
        raise RuntimeError('set PIXABAY_API_KEY (free at pixabay.com/api/docs)')
    d = http_json(f'https://pixabay.com/api/videos/?key={key}&q={urllib.parse.quote(query)}&per_page={limit}')
    out = []
    for v in d.get('hits', []):
        f = v['videos'].get('large') or v['videos']['medium']
        out.append({'source': 'pixabay', 'source_id': str(v['id']), 'title': v.get('tags', ''), 'page_url': v['pageURL'], 'download_url': f['url'],
                    'width': f['width'], 'height': f['height'], 'duration': v.get('duration'), 'license': 'Pixabay Content License',
                    'license_url': 'https://pixabay.com/service/license-summary/', 'author': v.get('user', ''), 'description': v.get('tags', '')})
    return out


SEARCH = {'commons': search_commons, 'pexels': search_pexels, 'pixabay': search_pixabay}


# ------------------------------------------------------------------ caching
def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration',
                        '-of', 'json', str(path)], capture_output=True, text=True)
    d = json.loads(r.stdout); s = d['streams'][0]; num, den = s['r_frame_rate'].split('/')
    return {'duration': round(float(d['format']['duration']), 2), 'width': s['width'], 'height': s['height'], 'fps': round(int(num) / int(den), 3)}


def add(cand, category, tags=(), note='', allow_share_alike=False, max_mb=400):
    """Download a candidate once, register it with licence metadata. Returns the asset id."""
    lib = load()
    aid = f"{cand['source']}:{cand['source_id']}"
    if aid in lib and (ROOT / lib[aid]['file']).exists():
        return aid
    ok, sa = classify(cand['license'])
    if not ok:
        raise ValueError(f"{aid}: licence {cand['license']!r} not allowed for commercial use")
    if sa and not allow_share_alike:
        raise ValueError(f"{aid}: {cand['license']} is share-alike — pass allow_share_alike=True knowingly")
    if cand.get('bytes') and cand['bytes'] > max_mb * 1e6:
        raise ValueError(f"{aid}: {cand['bytes'] / 1e6:.0f} MB exceeds max_mb")
    ext = Path(urllib.parse.urlparse(cand['download_url']).path).suffix or '.mp4'
    safe = re.sub(r'[^A-Za-z0-9._-]+', '_', f"{cand['source']}_{cand['source_id']}")[:120]
    dest = FILES / cand['source'] / (safe + ('' if safe.endswith(ext) else ext))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        subprocess.run(['curl', '-fsSL', '--retry', '8', '--retry-delay', '60', '--retry-all-errors', '-A', UA, '-o', str(dest), cand['download_url']], check=True)
    meta = probe(dest)
    lib[aid] = {**{k: cand.get(k) for k in ('source', 'source_id', 'title', 'page_url', 'download_url', 'license', 'license_url', 'author', 'description')},
                'file': str(dest.relative_to(ROOT)), 'commercial_ok': ok, 'share_alike': sa,
                'attribution': f"\"{cand['title']}\" by {cand.get('author') or 'unknown'} ({cand['license']}) {cand.get('page_url', '')}",
                'category': category, 'tags': list(tags), 'note': note, **meta,
                'orientation': 'vertical' if meta['height'] > meta['width'] else 'horizontal', 'added': time.strftime('%Y-%m-%d')}
    save(lib)
    return aid


def import_local(path, source, license, url='', author='', category='', description=''):
    cand = {'source': 'local', 'source_id': f'{source}_{Path(path).stem}', 'title': Path(path).name, 'page_url': url, 'download_url': Path(path).resolve().as_uri(),
            'license': license, 'author': author, 'description': description}
    lib = load(); aid = f"local:{cand['source_id']}"
    dest = FILES / 'local' / Path(path).name; dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        import shutil; shutil.copy(path, dest)
    ok, sa = classify(license)
    lib[aid] = {**cand, 'file': str(dest.relative_to(ROOT)), 'commercial_ok': ok, 'share_alike': sa, 'category': category,
                'attribution': f'{Path(path).name} by {author or source} ({license}) {url}', **probe(dest)}
    lib[aid]['orientation'] = 'vertical' if lib[aid]['height'] > lib[aid]['width'] else 'horizontal'
    save(lib); return aid


def credits(asset_ids):
    lib = load()
    lines = [lib[a]['attribution'] for a in asset_ids if lib[a]['license'] not in ('CC0', 'Pexels License', 'Pixabay Content License') and 'ublic domain' not in lib[a]['license']]
    return '\n'.join(lines)


if __name__ == '__main__':
    if sys.argv[1] == 'import':
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('file'); ap.add_argument('--source', required=True)
        ap.add_argument('--license', required=True); ap.add_argument('--url', default=''); ap.add_argument('--author', default='')
        ap.add_argument('--category', default=''); ap.add_argument('--description', default='')
        a = ap.parse_args(); print(import_local(a.file, a.source, a.license, a.url, a.author, a.category, a.description))
