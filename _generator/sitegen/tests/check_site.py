#!/usr/bin/env python3
"""Static checks on a built site folder (no network):
internal links/assets resolve, sitemap URLs exist, manifest + icons + favicons exist, robots.txt, canonical/OG/JSON-LD
on every page, data/status.json passes validation, every page has the freshness bar + cache-busted assets.
Usage: python3 check_site.py SITE_DIR [--data FT_DATA]"""
import json, os, re, sys, urllib.parse
from html.parser import HTMLParser
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ftdata as F

OUT = sys.argv[1]
DATA = sys.argv[sys.argv.index('--data') + 1] if '--data' in sys.argv else (os.environ.get('FT_DATA') or '')
errs = []


class P(HTMLParser):
    def __init__(self):
        super().__init__(); self.refs = []; self.canon = None; self.og = {}; self.ld = []; self._ld = False; self.ids = set(); self.title = ''; self._t = False
    def handle_starttag(self, tag, a):
        a = dict(a)
        if 'id' in a: self.ids.add(a['id'])
        for k in ('href', 'src'):
            if a.get(k): self.refs.append((tag, a[k]))
        if tag == 'link' and a.get('rel') == 'canonical': self.canon = a.get('href')
        if tag == 'meta' and a.get('property', '').startswith('og:'): self.og[a['property']] = a.get('content')
        if tag == 'script' and a.get('type') == 'application/ld+json': self._ld = True; self.ld.append('')
        if tag == 'title': self._t = True
    def handle_endtag(self, tag):
        if tag == 'script': self._ld = False
        if tag == 'title': self._t = False
    def handle_data(self, d):
        if self._ld: self.ld[-1] += d
        if self._t: self.title += d


def local(path):
    path = urllib.parse.unquote(path.split('#')[0].split('?')[0])
    fp = os.path.join(OUT, path.lstrip('/'))
    return fp if os.path.isfile(fp) else (os.path.join(fp, 'index.html') if os.path.isfile(os.path.join(fp, 'index.html')) else None)


conf_site = None
QUOTED = []
try: SITE_ORIGIN = json.load(open(os.path.join(os.path.dirname(HERE), 'config.json')))['site'].rstrip('/')
except (OSError, ValueError, KeyError): SITE_ORIGIN = 'https://fardatatile.ir'
pages = 0
ids_by_page = {}
anchors = []
for dp, dn, fn in os.walk(OUT):
    dn[:] = [d for d in dn if not d.startswith('.') and d != '_generator']
    for f in fn:
        if not f.endswith('.html'): continue
        fp = os.path.join(dp, f); rel = '/' + os.path.relpath(fp, OUT).replace(os.sep, '/')
        p = P(); p.feed(open(fp, encoding='utf-8').read()); pages += 1
        ids_by_page[rel] = p.ids
        if not p.title.strip(): errs.append(f'{rel}: empty <title>')
        if not p.canon: errs.append(f'{rel}: no canonical')
        for k in ('og:title', 'og:description', 'og:url', 'og:image'):
            if not p.og.get(k): errs.append(f'{rel}: missing {k}')
        for j in p.ld:
            try: json.loads(j)
            except ValueError: errs.append(f'{rel}: JSON-LD does not parse')
        if f != '404.html' and not p.ld: errs.append(f'{rel}: no JSON-LD')
        for tag, u in p.refs:
            if u.startswith('javascript:'): errs.append(f'{rel}: javascript: link')
            if u.startswith('/') and not u.startswith('//'):
                if u.startswith('/#') or u == '/': u2 = '/'
                else: u2 = u
                if not local(u2): errs.append(f'{rel}: broken internal link {u}')
                if '#' in u: anchors.append((rel, u))
            if ('/assets/style.css' in u or '/assets/app.js' in u) and '?v=' not in u: errs.append(f'{rel}: {u} has no cache-busting version')
        html_txt = open(fp, encoding='utf-8').read()
        if 'void 0' in html_txt: errs.append(f'{rel}: contains void 0')
        # regression 2026-12-20: a space before «،» in headings/titles (h1 was «شیراز ، دوشنبه» when the day word was empty)
        for m in re.finditer(r'<(h1|h2|title)[^>]*>(.*?)</\1>', html_txt, re.S):
            vis = re.sub(r'<[^>]+>', '', m.group(2))
            bare = re.sub(r'<span class="rel"[^>]*>.*?</span>', '', m.group(2)); bare = re.sub(r'<[^>]+>', '', bare)
            if re.search(r'\s،', vis) or re.search(r'\s،', bare): errs.append(f'{rel}: space before «،» in <{m.group(1)}>: {vis.strip()[:60]}')
        if '<q>«' in html_txt: QUOTED.append(rel)
        og = p.og.get('og:image') or ''
        if og.startswith(SITE_ORIGIN) and not local(urllib.parse.urlparse(og).path): errs.append(f'{rel}: og:image {og} does not exist in the build')
for rel, u in anchors:
    path, frag = u.split('#', 1)
    target = '/' + os.path.relpath(local(path or rel), OUT).replace(os.sep, '/')
    if frag and frag not in ids_by_page.get(target, set()): errs.append(f'{rel}: anchor #{frag} not found on {path}')

# sitemap
sm = open(os.path.join(OUT, 'sitemap.xml'), encoding='utf-8').read()
locs = re.findall(r'<loc>([^<]+)</loc>', sm)
if not locs: errs.append('sitemap.xml: no <loc>')
for l in locs:
    path = urllib.parse.urlparse(l.replace('&amp;', '&')).path
    if not local(path): errs.append(f'sitemap: {l} has no page')
rb = open(os.path.join(OUT, 'robots.txt')).read()
if 'Sitemap:' not in rb: errs.append('robots.txt: no Sitemap line')
# manifest + icons
man = json.load(open(os.path.join(OUT, 'manifest.webmanifest'), encoding='utf-8'))
sizes = {i.get('sizes'): i for i in man.get('icons', [])}
for need in ('192x192', '512x512'):
    if need not in sizes: errs.append(f'manifest: no {need} icon')
if not any('maskable' in (i.get('purpose') or '') for i in man['icons']): errs.append('manifest: no maskable icon')
for i in man['icons']:
    if not local(i['src']): errs.append(f'manifest icon missing: {i["src"]}')
for k in ('name', 'short_name', 'start_url', 'display', 'background_color', 'theme_color'):
    if not man.get(k): errs.append(f'manifest: missing {k}')
for f in ('favicon.ico', 'favicon.svg', 'apple-touch-icon.png', 'CNAME', '.nojekyll', 'data/geo.json', 'data/st.json', 'data/status.json'):
    if not os.path.exists(os.path.join(OUT, f)): errs.append(f'missing /{f}')
try:
    from PIL import Image
    for f, s in (('assets/icon-192.png', (192, 192)), ('assets/icon-512.png', (512, 512)), ('assets/icon-maskable-512.png', (512, 512)), ('apple-touch-icon.png', (180, 180))):
        fp = os.path.join(OUT, f)
        if not os.path.exists(fp): errs.append(f'missing /{f}')
        elif Image.open(fp).size != s: errs.append(f'{f}: wrong size')
except ImportError:
    pass
# data
if DATA and os.path.exists(os.path.join(DATA, 'ft-index.js')):
    idx = F.nodeload(os.path.join(DATA, 'ft-index.js'), 'FT_INDEX')
else:   # rebuild the index shape from geo.json
    g = json.load(open(os.path.join(OUT, 'data', 'geo.json'), encoding='utf-8'))
    idx = {'p': [p[0] for p in g['p']], 'c': [[c[0], c[1]] for c in g['c']], 'b': g['b'], 't': g['t']}
try:
    F.validate_emitted(json.load(open(os.path.join(OUT, 'data', 'status.json'), encoding='utf-8')), idx)
except F.DataError as e:
    errs += ['status.json: ' + x for x in e.errors]
st = json.load(open(os.path.join(OUT, 'data', 'st.json'), encoding='utf-8'))
def st_nx_ok():
    nx = st.get('nx')
    return bool(nx) and len(nx.get('p', [])) == len(st['p']) and len(nx.get('c', [])) == len(st['c'])
if len(st['p']) != len(idx['p']) or len(st['c']) != len(idx['c']): errs.append('st.json: wrong number of provinces/counties')
for row in st['p'] + st['c']:
    if len(row) != 3: errs.append('st.json: each place needs 3 categories'); break
# regression 2026-12-20: pages write «» around quotes themselves, so <q> must not add browser quotes too («««…»»»)
css = open(os.path.join(OUT, 'assets', 'style.css'), encoding='utf-8').read()
if QUOTED and not re.search(r'(^|[}\s,])q\s*\{[^}]*quotes\s*:\s*none', css): errs.append(f'style.css: <q> has no "quotes:none" but {len(QUOTED)} pages write «» inside <q> (double quotes)')
# regression 2026-12-20: announcements that start the day after forDate (e.g. a national holiday) were dropped from the site
sj = json.load(open(os.path.join(OUT, 'data', 'status.json'), encoding='utf-8'))
up = sj.get('upcoming', [])
if any(e.get('validFrom', '') > sj['forDate'] for e in sj['entries']): errs.append('status.json: an entry that starts after forDate is applied to forDate')
nxt = F.jstr(F.jdate(sj['forDate']) + __import__('datetime').timedelta(days=1))
home = open(os.path.join(OUT, 'index.html'), encoding='utf-8').read()
for e in up:
    if e['url'] not in home: errs.append(f'home: upcoming announcement {e["url"]} ({e["category"]}, from {e["validFrom"]}) is not listed')
if any(e['validFrom'] == nxt and e.get('scope') != 'university' for e in up):
    if 'id="pasfarda"' not in home: errs.append(f'home: announcements start on {nxt} but there is no «پس‌فردا» note')
    if not st_nx_ok(): errs.append('st.json: no "nx" (next-day states) although announcements start the day after forDate')
    for pp in ('ostan',):
        any_p = next((os.path.join(dp, 'index.html') for dp, dn, fn in os.walk(os.path.join(OUT, pp)) if 'index.html' in fn), None)
        if any_p and 'id="pasfarda"' not in open(any_p, encoding='utf-8').read(): errs.append(f'{any_p}: no «پس‌فردا» block')
# 2026-12-20: offices closed for forDate or the day after → red «خبر فوری» box on home + the province pages it covers
def _covers(e, d): return e.get('validFrom', '') <= d <= e.get('validTo', '')
offc = [e for e in sj['entries'] + up if e.get('scope') != 'university' and e.get('category') == 'offices' and e.get('state') == 'closed' and (_covers(e, sj['forDate']) or _covers(e, nxt))]
if offc:
    if 'class="breaking"' not in home: errs.append('home: offices closed (forDate/next day) but no «خبر فوری» box')
    elif home.index('class="breaking"') > home.index('<h1'): errs.append('home: «خبر فوری» box is not above the h1')
    for e in offc:
        for pn in F.provinces_of(e, idx['p'])[:3]:
            fp = os.path.join(OUT, 'ostan', re.sub(r'\s+', '-', pn.strip()).replace('\u200c', '-'), 'index.html')
            if os.path.exists(fp) and 'class="breaking"' not in open(fp, encoding='utf-8').read(): errs.append(f'{fp}: offices closed but no «خبر فوری» box')
    if not st.get('bk'): errs.append('st.json: no "bk" (breaking boxes for the finder card)')
elif 'class="breaking"' in home: errs.append('home: «خبر فوری» box without an offices closure')
# 2026-12-20: «غیرحضوری» must be red like «تعطیل» (was amber)
rm = re.search(r':root\{[^}]*--remote:(#[0-9a-fA-F]{6})', css)
if not rm or rm.group(1).lower() != '#c62828': errs.append(f'style.css: --remote is {rm and rm.group(1)}, expected red #c62828')
# 2026-12-21: universities (scope "university"), /daneshgah/, finder data, live-feed signature, 3-day strip, hero search
geo = json.load(open(os.path.join(OUT, 'data', 'geo.json'), encoding='utf-8'))
up_ = os.path.join(OUT, 'daneshgah', 'index.html')
if not os.path.exists(up_): errs.append('missing /daneshgah/ page')
else:
    uh = open(up_, encoding='utf-8').read()
    if 'id="uq"' not in uh: errs.append('/daneshgah/: no university filter input #uq')
    for e in sj['entries']:
        if e.get('scope') == 'university':
            uslug = re.sub(r'\s+', '-', e['university'].strip()).replace('\u200c', '-')
            if 'id="u-' + uslug + '"' not in uh: errs.append(f'/daneshgah/: no card for {e["university"]}')
            if e['url'] not in uh: errs.append(f'/daneshgah/: source {e["url"]} of {e["university"]} not linked')
if not geo.get('u') or len(geo['u']) != len(st.get('u', [])): errs.append('geo.json "u" / st.json "u" missing or different lengths')
for row in st.get('u', []):
    if len(row) != 2 or any(len(c) != 4 for c in row): errs.append('st.json "u": each university needs [classes, administration] cells of 4'); break
dy = st.get('dy') or {}
if len(dy.get('g', [])) != 3 or len(dy.get('p', [])) != len(st['p']) or len(dy.get('c', [])) != len(st['c']) or any(len(x) != 9 for x in dy.get('p', []) + dy.get('c', [])):
    errs.append('st.json "dy" (3-day strip) malformed')
if not sj.get('sig') or f'data-sig="{sj["sig"]}"' not in home: errs.append('status.json "sig" missing or not equal to the home page data-sig (auto-refresh would misfire)')
if 'class="finder hero"' not in home or home.index('class="finder hero"') > home.index('id="kholase"'): errs.append('home: hero search is missing or not above the summary')
if 'id="taze"' not in home: errs.append('home: no «تازه‌ترین اطلاعیه‌ها» live feed')
if 'id="qchips"' not in home: errs.append('home: no quick chips')
tp = os.path.join(OUT, 'ostan', 'تهران', 'index.html')
if os.path.exists(tp):
    th = open(tp, encoding='utf-8').read()
    if 'id="daneshgah-ha"' not in th: errs.append('Tehran province page: no universities box')
    if 'id="q"' not in th: errs.append('Tehran province page: no compact search')
# university entries must never change a province/county status
for e in sj['entries']:
    if e.get('scope') == 'university' and (e.get('provinces') or e.get('county')): errs.append(f'university entry {e["university"]} has provinces/county fields')
# village chunks: no exact duplicates
for f in sorted(os.listdir(os.path.join(OUT, 'data', 'v'))):
    s = open(os.path.join(OUT, 'data', 'v', f), encoding='utf-8').read()
    arr = json.loads(s[s.index(',[') + 1:s.rindex(')')])
    keys = [(re.sub(r'\s+', ' ', v[0].replace('آ', 'ا')).strip(), v[1]) for v in arr]
    if len(keys) != len(set(keys)): errs.append(f'data/v/{f}: duplicate villages')

print(f'checked {pages} pages, {len(locs)} sitemap urls')
if errs:
    print('\n'.join('FAIL ' + e for e in errs[:200])); print(f'{len(errs)} problems'); sys.exit(1)
print('OK')
