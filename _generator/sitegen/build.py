#!/usr/bin/env python3
"""Static site generator for «فردا تعطیله؟» (GitHub Pages, https://fardatatile.ir/).

Usage:  python3 build.py OUT_DIR
Inputs (paths can be overridden with environment variables, used by CI and tests):
  FT_SRC   folder with status.js + exams.js            (default: the parent of this folder)
  FT_DATA  folder with ft-index.js + ft-pNN.js villages (default: /workspace/work/ft_data)
  FT_SKIP_SHARE=1  skip drawing the share PNGs (CI runners without libraqm); links still point at /share/*.png
Config: config.json (site, root, cname).
Data is validated first (ftdata.py); any error stops the build with a clear message and exit code 2.
"""
import json, os, re, shutil, subprocess, sys, datetime, html, hashlib, urllib.parse
from xml.sax.saxutils import escape as xesc

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ftdata as F
from ftdata import j2g, g2j, jstr, jparse, parse_ts, TEH, CATS
from ftdata import jvalid as jvalid_, jdate as jdate_

FT = os.environ.get('FT_SRC') or os.path.dirname(HERE)
DATA = os.environ.get('FT_DATA') or '/workspace/work/ft_data'
CONF = json.load(open(os.path.join(HERE, 'config.json')))
SITE = CONF['site'].rstrip('/')
ROOT = CONF['root']
if len(sys.argv) < 2:
    sys.exit('usage: build.py OUT_DIR')
OUT = sys.argv[1]

nodeload = F.nodeload
IDX = nodeload(os.path.join(DATA, 'ft-index.js'), 'FT_INDEX')
ST = nodeload(os.path.join(FT, 'status.js'), 'FT_STATUS')
EX = nodeload(os.path.join(FT, 'exams.js'), 'FT_EXAMS')
P, C, B, T = IDX['p'], IDX['c'], IDX['b'], IDX['t']

# ---------- validate data (fails the build) ----------
def die(title, errors):
    sys.stderr.write(f'\n*** {title} — build stopped, nothing was written ***\n' + '\n'.join('  - ' + e for e in errors) + '\n'
                     'Fix the data file (schema: header of status.js / exams.js and ft/UPDATE.md) and run again.\n')
    sys.exit(2)
ST['entries'], _warns = F.normalize(ST['entries'], P)
try:
    _warns += F.validate_status(ST, IDX)
    F.validate_exams(EX, P)
except F.DataError as ex:
    die('DATA VALIDATION FAILED (status.js / exams.js)', ex.errors)
for w in _warns: sys.stderr.write('warning: ' + w + '\n')

# ---------- dates ----------
FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
def fa(x): return str(x).translate(FA)
MONTHS = ['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند']
WD = ['دوشنبه','سه‌شنبه','چهارشنبه','پنج‌شنبه','جمعه','شنبه','یکشنبه']  # python weekday()
def jlabel(s, weekday=True):
    y, m, d = jparse(s); g = j2g(y, m, d)
    t = f"{fa(d)} {MONTHS[m-1]} {fa(y)}"
    return (WD[g.weekday()] + ' ' + t) if weekday else t
def jshort(s):
    y, m, d = jparse(s); return f"{fa(d)} {MONTHS[m-1]}"

FOR = ST['forDate']
FOR_G = j2g(*jparse(FOR))
FOR_LABEL = jlabel(FOR)
FOR_SHORT = jshort(FOR)
FOR_NOYEAR = FOR_LABEL.rsplit(' ', 1)[0]   # «یکشنبه ۲۹ آذر»
NOW = datetime.datetime.now(TEH)
def ts_label(d, weekday=False):
    if not d: return ''
    return f"{jlabel(jstr(d), weekday)}، ساعت {fa(d.strftime('%H:%M'))}"
CHECKED = parse_ts(ST.get('checkedAt') or ST.get('updated', ''))
CHECKED_LABEL = ts_label(CHECKED) or 'نامشخص'
UPDATED_ISO = (CHECKED or NOW).isoformat(timespec='seconds')
TODAY_J = jstr(NOW.date())
def rel_day(j):
    if j == TODAY_J: return 'امروز'
    if j == jstr(NOW.date() + datetime.timedelta(days=1)): return 'فردا'
    return ''
FOR_REL = rel_day(FOR)
# relative word in visible text is wrapped so app.js can correct it when the page is opened on another day
def rel_span(trailing=' ', lead='', rel=None, g=None):
    """«فردا»/«امروز» word that app.js re-computes for the day the page is read.
    lead/trailing are kept in data-pre/data-suf so the spacing stays right when the word disappears (no «شیراز ،»)."""
    rel = FOR_REL if rel is None else rel
    return (f'<span class="rel" data-rel="{rel}" data-pre="{lead}" data-suf="{trailing}"' + (f' data-g="{g}"' if g else '')
            + f'>{lead + rel + trailing if rel else ""}</span>')
DAYW = (FOR_REL + ' ') if FOR_REL else ''   # plain text (titles, descriptions, JSON-LD)

# ---------- the day after forDate: announcements that START after forDate (e.g. a holiday on the next day) ----------
# Shown as a separate «پس‌فردا» block so they are neither hidden nor mislabelled as forDate's status.
NEXT_G = FOR_G + datetime.timedelta(days=1)
NEXT = jstr(NEXT_G)
NEXT_LABEL = jlabel(NEXT)
NEXT_NOYEAR = NEXT_LABEL.rsplit(' ', 1)[0]
NEXT_REL = {'فردا': 'پس‌فردا', 'امروز': 'فردا'}.get(FOR_REL, '')

# ---------- freshness (computed again in the browser by app.js; same thresholds) ----------
AGING_H, STALE_H = 14, 30
def freshness(now):
    if now.date() > FOR_G: return 'stale', 'past'
    if not CHECKED: return 'stale', 'old'
    h = (now - CHECKED).total_seconds() / 3600
    if h > STALE_H: return 'stale', 'old'
    if h > AGING_H: return 'aging', 'old'
    return 'fresh', ''
FRESH_MSG = {
    ('aging', 'old'): 'آخرین بررسی اخبار بیش از ۱۴ ساعت پیش بوده است؛ ممکن است اطلاعیه‌ی تازه‌ای منتشر شده باشد که هنوز اینجا ثبت نشده. پیش از تصمیم، اطلاعیه‌ی رسمی استانت را هم ببین.',
    ('stale', 'old'): 'هشدار: آخرین بررسی اخبار بیش از یک روز پیش بوده و این وضعیت‌ها ممکن است کهنه باشند. به آن‌ها تکیه نکن و اطلاعیه‌ی رسمی استانت را ببین.',
    ('stale', 'past'): f'هشدار: این وضعیت‌ها برای {FOR_LABEL} بود که گذشته است و برای امروز و فردا هنوز به‌روز نشده‌اند. اطلاعیه‌ی رسمی استانت را ببین.',
}
def fresh_bar():
    lvl, why = freshness(NOW)
    msg = FRESH_MSG.get((lvl, why), '')
    return (f'<div id="fresh" class="fresh fresh-{lvl}" role="status" data-checked="{(CHECKED.isoformat(timespec="minutes") if CHECKED else "")}" '
            f'data-forg="{FOR_G.isoformat()}" data-for="{E(FOR_LABEL)}" data-rel="{FOR_REL}" data-aging="{AGING_H}" data-stale="{STALE_H}"{"" if msg else " hidden"}>{E(msg)}</div>')

# ---------- status resolution (precedence rule: see ftdata.py / README) ----------
R = F.Resolver(ST['entries'], FOR, P)
STATE_FA = {'closed': 'تعطیل', 'remote': 'غیرحضوری', 'open': 'حضوری/باز', 'none': 'اطلاعیه‌ای ثبت نشده', 'unknown': 'اطلاعیه‌ی تازه‌ای ثبت نشده'}
CHIP_FA = STATE_FA
STATE_LONG = {
    'schools': {'closed': 'مدارس تعطیل است', 'remote': 'مدارس غیرحضوری است (آموزش در شاد)', 'open': 'مدارس حضوری است', 'none': 'برای مدارس اطلاعیه‌ای ثبت نشده', 'unknown': 'برای مدارس اطلاعیه‌ی تازه‌ای ثبت نشده (اطلاعیه‌ی قبلی تمام شده)'},
    'universities': {'closed': 'دانشگاه‌ها تعطیل است', 'remote': 'کلاس‌های دانشگاه غیرحضوری است', 'open': 'دانشگاه‌ها حضوری است', 'none': 'برای دانشگاه‌ها اطلاعیه‌ای ثبت نشده', 'unknown': 'برای دانشگاه‌ها اطلاعیه‌ی تازه‌ای ثبت نشده (اطلاعیه‌ی قبلی تمام شده)'},
    'offices': {'closed': 'ادارات تعطیل است', 'remote': 'ادارات غیرحضوری (دورکار) است', 'open': 'ادارات باز است', 'none': 'برای ادارات اطلاعیه‌ای ثبت نشده', 'unknown': 'برای ادارات اطلاعیه‌ی تازه‌ای ثبت نشده (اطلاعیه‌ی قبلی تمام شده)'},
}
ENTRIES = R.valid
# announcements that start after forDate (validFrom > forDate, within a week) — listed, never applied to forDate
UPCOMING = [e for e in ST['entries'] if F.url_ok(e.get('url')) and jvalid_(e.get('validFrom')) and FOR < e['validFrom'] and (jdate_(e['validFrom']) - FOR_G).days <= 7]
NEXT_ON = any(e['validFrom'] == NEXT and e.get('scope') != 'university' for e in UPCOMING)
R2 = F.Resolver(ST['entries'], NEXT, P)
if NEXT_ON:
    try:   # same conflict rule as forDate, for the day after
        F.validate_status(dict(ST, forDate=NEXT), IDX, strict_window=False)
    except F.DataError as ex:
        die(f'DATA VALIDATION FAILED for the day after forDate ({NEXT})', ex.errors)
EXPIRED = R.expired
state_of = R.state_of
eff = R.eff
bakhsh_notes = R.bakhsh_notes
def scope_note(e):
    """Short Persian note on where an announcement applies (shown under the source)."""
    s = e.get('scope')
    if s == 'national': return 'اطلاعیه‌ی کشوری (همه‌ی استان‌ها)'
    if s == 'provinces': return f'اطلاعیه‌ی مشترک {fa(len(e["provinces"]))} استان'
    if s == 'county': return f'اطلاعیه‌ی شهرستان {e.get("county", "")}'
    if s == 'university': return e.get('university', '')
    return ''

# ---------- universities (scope "university", 2026-12-21) ----------
UNIS = F.uni_names(ST['entries'])
UNI_P = {n: F.uni_province(n, ST['entries']) for n in UNIS}
UCAT = {'universities': 'کلاس‌ها', 'offices': 'امور اداری'}
def uni_state(n, cat, res=None): return (res or R).uni_state(n, cat, UNI_P[n])
UNI_OWN = [n for n in UNIS if any(uni_state(n, c)[2] in ('own', 'expired') for c in UCAT)]
def cat_label(e):
    return UCAT.get(e['category'], '') if e.get('scope') == 'university' else dict(CATS).get(e['category'], '')
# a short signature of the announcements on the page; app.js compares it with data/status.json to detect new ones
def djb2(t):
    h = 5381
    for ch in t.encode('utf-8'): h = ((h * 33) ^ ch) & 0xFFFFFFFF
    return format(h, '08x')
def data_sig(entries):
    return djb2('\n'.join(sorted(f"{e.get('url')}|{e.get('category')}|{e.get('state')}|{e.get('scope')}|{e.get('university', '')}|{e.get('validFrom')}|{e.get('validTo')}" for e in entries)))

# ---------- urls ----------
def slug(n): return re.sub(r'\s+', '-', n.strip()).replace('\u200c', '-')
def purl(pi): return f"{ROOT}ostan/{slug(P[pi])}/"
def curl(ci):
    n, pi = C[ci]; return f"{ROOT}ostan/{slug(P[pi])}/{slug(n)}/"
UNI_URL = ROOT + 'daneshgah/'
ABOUT_URL = ROOT + 'darbare-ma/'
REPORT_URL = ROOT + 'gozaresh/'
def report_link(frm='', ctx=''):
    """Link to the report page; az = the page the reader came from, n = the place/university it is about (prefilled in the form)."""
    q = []
    if frm and frm not in (REPORT_URL,) and not frm.endswith('404.html'): q.append('az=' + urllib.parse.quote(frm, safe='/'))
    if ctx: q.append('n=' + urllib.parse.quote(ctx))
    return REPORT_URL + ('?' + '&amp;'.join(q) if q else '')
def report_line(frm, ctx):
    return (f'<p class="rline"><span>اطلاعیه‌ای جا افتاده یا اشتباه است؟</span> '
            f'<a class="rlink" href="{report_link(frm, ctx)}">گزارش مشکل</a></p>')
def uurl(n): return f"{UNI_URL}#u-{slug(n)}"
def absu(u): return SITE + u[len(ROOT)-1:] if u.startswith(ROOT) else u

E = html.escape
def fa_text(t): return fa(t)
def clipped(t): return ('...' in t) or ('…' in t)
def quote_html(e):
    t = (e.get('text') or '').strip()
    if not t or clipped(t): return ''
    return f'<q>«{E(fa_text(t))}»</q>'
def pub_label(e): return ts_label(parse_ts(e.get('publishedAt', '')))
LOGO = '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="3" y="6" width="26" height="23" rx="5" fill="#1f4fd6"/><rect x="3" y="6" width="26" height="7" rx="3" fill="#163ba6"/><rect x="9" y="2" width="3" height="7" rx="1.5" fill="#163ba6"/><rect x="20" y="2" width="3" height="7" rx="1.5" fill="#163ba6"/><path d="M11 20.5l3.5 3.5L22 16.5" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'

def month_len(y, m):
    if m <= 6: return 31
    if m <= 11: return 30
    return 30 if F.jvalid(f'{y:04d}-12-30') else 29
def until_label(e):
    vt = (e or {}).get('validTo')
    if not vt: return ''
    y, m, d = jparse(vt)
    return f'تا پایان {MONTHS[m-1]}' if d == month_len(y, m) else f'تا {jshort(vt)}'
ICON_SRC = '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M6.5 9.5l3-3M7 4.5l1-1a2.5 2.5 0 013.5 3.5l-1 1M9 11.5l-1 1A2.5 2.5 0 014.5 9l1-1" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round"/></svg>'
def src_icon(e, old=False):
    if not e: return ''
    lab = ('اطلاعیه‌ی قبلی: ' if old else 'منبع: ') + e.get('outlet', '')
    return f'<a class="srci" href="{E(e["url"])}" rel="nofollow noopener" target="_blank" title="{E(lab)}" aria-label="{E(lab)}">{ICON_SRC}<span class="srct">{"قبلی" if old else "منبع"}</span></a>'
def ago_html(d):
    return f'<time class="ago" datetime="{d.isoformat(timespec="minutes")}"></time>' if d else ''
def datebar(label, d):
    return f'<p class="datebar"><span class="dl">آخرین بررسی اخبار:</span> <b class="nw">{E(label)}</b> {ago_html(d)}</p>'

# ---------- static files (content-hashed for cache busting) ----------
def h8(b): return hashlib.sha1(b).hexdigest()[:10]
VER = {}

def page(path, title, desc, body, crumbs=None, jsonld=None, extra_head='', og=None, fresh=True, top='', report_ctx=''):
    url = absu(path)
    ld = ''.join('<script type="application/ld+json">' + json.dumps(j, ensure_ascii=False) + '</script>' for j in (jsonld or []))
    cr = ''
    if crumbs:
        cr = '<nav class="crumbs" aria-label="مسیر">' + ' › '.join(f'<a href="{u}">{E(n)}</a>' if u else E(n) for n, u in crumbs) + '</nav>'
    dv = E(json.dumps({'geo': VER['geo'], 'st': VER['st'], 'vv': VER['vv']}, separators=(',', ':')))
    doc = f'''<!doctype html>
<html lang="fa" dir="rtl" data-root="{ROOT}" data-v="{dv}" data-sig="{DATA_SIG}" data-checked="{UPDATED_ISO}">
<head>
<meta charset="utf-8">
<script>document.documentElement.className+=" js"+(/FardaTatileApp/.test(navigator.userAgent)?" app":"")</script>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#f6f7f9" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#0e1116" media="(prefers-color-scheme: dark)">
<meta name="color-scheme" content="light dark">
<meta property="og:type" content="website"><meta property="og:locale" content="fa_IR"><meta property="og:site_name" content="فردا تعطیله؟">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{og or (SITE + "/assets/og.png")}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{ROOT}favicon.ico" sizes="48x48">
<link rel="icon" href="{ROOT}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{ROOT}apple-touch-icon.png">
<meta name="apple-mobile-web-app-title" content="فردا تعطیله">
<link rel="manifest" href="{ROOT}manifest.webmanifest">
<link rel="preload" href="{ROOT}assets/Vazirmatn.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{ROOT}assets/style.css?v={VER['style.css']}">
{CONF.get('gsc_meta','')}{extra_head}{ld}
</head>
<body>
<a class="skip" href="#main">رفتن به محتوای اصلی</a>
<header class="top"><div class="wrap"><a class="logo" href="{ROOT}">{LOGO}<span>فردا تعطیله؟</span></a>
<nav aria-label="منوی سایت"><a class="nv-p" href="{ROOT}#ostan-ha">استان‌ها</a><a href="{UNI_URL}">دانشگاه‌ها</a><a href="{ROOT}emtehanat/">امتحانات</a><a href="{ROOT}ravesh/"><span class="lg">منابع و </span>روش کار</a><a class="nv-w" href="{ABOUT_URL}">درباره‌ی ما</a></nav></div></header>
<main class="wrap" id="main" tabindex="-1">{top}{cr}{fresh_bar() if fresh else ""}{body}</main>
<footer><div class="wrap">
<p>«فردا تعطیله؟» اطلاعیه‌های صریح نهادهای رسمی و خبرگزاری‌های معتبر را ثبت می‌کند. زیر هر وضعیت، منبع و متن اطلاعیه آمده است. «احتمال تعطیلی» ثبت نمی‌شود. تصمیم نهایی با اطلاعیه‌ی رسمی استان است.</p>
<p>آخرین بررسی اخبار: {E(CHECKED_LABEL)} به وقت تهران.</p>
<p>وضعیت‌ها برای {E(FOR_LABEL)} است. داده‌ی تقسیمات کشوری از مرکز آمار ایران است.</p>
<nav class="fnav" aria-label="پیوندهای پایین صفحه"><a href="{ABOUT_URL}">درباره‌ی ما</a><a href="{report_link(path, report_ctx)}">گزارش مشکل</a><a href="{ROOT}ravesh/">منابع و روش کار</a><a href="{UNI_URL}">دانشگاه‌ها</a><a href="{ROOT}emtehanat/">امتحانات</a></nav>
</div></footer>
<script src="{ROOT}assets/app.js?v={VER['app.js']}" defer></script>
<!-- Cloudflare Web Analytics --><script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token": "3252ec9bb436408c944045039c5b5006"}}'></script><!-- End Cloudflare Web Analytics -->
</body></html>'''
    fp = os.path.join(OUT, path[len(ROOT):], 'index.html') if path.endswith('/') else os.path.join(OUT, path[len(ROOT):])
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, 'w', encoding='utf-8').write(doc)
    SITEMAP.append(url)

SITEMAP = []

def badge(e):
    return '<span class="badge official">اعلام رسمی</span>' if e.get('sourceType') == 'official' else '<span class="badge news">گزارش خبرگزاری</span>'

def stat_card(cat, catfa, se):
    st, e = se
    h = f'<div class="card stat {st}"><div class="cat">{catfa}</div><div class="val">{STATE_FA[st]}</div>'
    if st == 'unknown':
        h += f'<p class="det">اطلاعیه‌ی قبلی ({E(STATE_FA[e["state"]])}) فقط تا {jshort(e["validTo"])} معتبر بود و برای {E(FOR_LABEL)} اطلاعیه‌ی تازه‌ای ثبت نشده است. این به معنای باز بودن قطعی نیست.</p>'
        h += f'<div class="src"><a class="srcbig" href="{E(e["url"])}" rel="nofollow noopener" target="_blank">اطلاعیه‌ی قبلی: {E(e.get("outlet",""))}</a></div>'
    elif e:
        if e.get('detail'): h += f'<p class="det">{E(fa_text(e["detail"]))}</p>'
        rng = f' · {until_label(e)}' if e.get('validTo') and e['validTo'] != FOR else ''
        pl = pub_label(e)
        sn = scope_note(e)
        h += (f'<div class="src">{badge(e)}{E(e.get("announcer",""))}{rng}' + (f'<small class="pub">{E(sn)}</small>' if sn else '')
              + (f'<small class="pub">انتشار: {E(pl)}</small>' if pl else '') + quote_html(e)
              + f'<a class="srcbig" href="{E(e["url"])}" rel="nofollow noopener" target="_blank">منبع: {E(e.get("outlet",""))}</a></div>')
    else:
        h += '<p class="det">تا آخرین بررسی، اطلاعیه‌ای با منبع برای این روز ثبت نشده است. این به معنای باز بودن قطعی نیست.</p>'
    return h + '</div>'

def chip(st):
    return f'<span class="chip {st}">{CHIP_FA[st]}</span>'

def cell(prov, county, cat, catfa):
    st, e = state_of(prov, county, cat)
    u = until_label(e) if st not in ('none', 'unknown') else ''
    return (f'<td data-label="{catfa}"><span class="cv">{chip(st)}' + (f'<small class="until">{E(u)}</small>' if u else '')
            + f'{src_icon(e, st == "unknown")}</span></td>')

def range_label(e):
    """Validity for lists; entries that start after forDate say so («فقط سه‌شنبه ۱ دی», «از ۱ دی تا ۵ دی»)."""
    vf = e.get('validFrom', '')
    if vf > FOR:
        if vf == e.get('validTo'): return 'فقط ' + jlabel(vf).rsplit(' ', 1)[0]
        return f'از {jshort(vf)} {until_label(e)}'
    return until_label(e)

def next_block(prov, county):
    """«پس‌فردا» card on province/county pages, only when some announcement starts on the day after forDate."""
    if not NEXT_ON: return ''
    rows = ''
    for cat, catfa in CATS:
        st, e = R2.state_of(prov, county, cat)
        u = until_label(e) if st not in ('none', 'unknown') and e.get('validTo') != NEXT else ''
        rows += (f'<div class="qrow"><span class="qcat">{catfa}</span>{chip(st)}' + (f'<small>{E(u)}</small>' if u else '')
                 + src_icon(e, st == 'unknown') + '</div>')
        if e and st not in ('none', 'unknown') and e.get('validFrom', '') > FOR and e.get('detail'):
            rows += f'<p class="ndet">{E(fa_text(e["detail"]))}</p>'
    return (f'<section class="card nextday" id="pasfarda" aria-labelledby="pasfarda-h"><h2 id="pasfarda-h">'
            f'{rel_span("، ", rel=NEXT_REL, g=NEXT_G.isoformat())}{E(NEXT_NOYEAR)}</h2>'
            f'<p class="hint">اطلاعیه‌هایی که برای {E(NEXT_NOYEAR)} اعلام شده؛ کارت‌های بالا مال {E(FOR_NOYEAR)} است.</p>{rows}</section>')

def headline(prov, county):
    return '، '.join(STATE_LONG[cat][state_of(prov, county, cat)[0]] for cat, _ in CATS)
def hl_span(st, text_html):
    """Closed / remote wording in running text: red + bold («۳۱ استان غیرحضوری»)."""
    return f'<b class="hl {st}">{text_html}</b>' if st in ('closed', 'remote') else text_html
def headline_html(prov, county):
    out = []
    for cat, _ in CATS:
        st = state_of(prov, county, cat)[0]
        out.append(hl_span(st, E(STATE_LONG[cat][st])))
    return '، '.join(out)

# ---------- «خبر فوری»: offices closed on forDate or the day after ----------
OFF_DAYS = [(FOR, FOR_G, R, FOR_REL)] + ([(NEXT, NEXT_G, R2, NEXT_REL)] if NEXT_ON else [])
def office_closures(prov, county):
    """[(entry, first day it applies (Jalali), its Gregorian date, build-time day word)] for offices closed on forDate / the next day."""
    out = {}
    for day, g, res, rel in OFF_DAYS:
        st, e = res.state_of(prov, county, 'offices')
        if st == 'closed' and e['url'] not in out: out[e['url']] = (e, day, g, rel)
    return list(out.values())
def bk_scope(e, prov=None, county=None, provs=None):
    if e.get('scope') == 'national': return 'همه‌ی ادارات و مراکز دولتی کشور'
    if county and e.get('scope') in ('county', 'bakhsh'): return f'ادارات شهرستان {county}'
    if provs is not None:
        return f'ادارات استان {provs[0]}' if len(provs) == 1 else 'ادارات استان‌های ' + '، '.join(provs)
    return f'ادارات استان {prov}'
def bk_day(e, day):
    vt = e.get('validTo') or day
    return jlabel(day).rsplit(' ', 1)[0] + (f' تا {jshort(vt)}' if vt > day else '')
def breaking_html(items):
    """items: [(entry, day, g, rel, scope text)] → red «خبر فوری» boxes (hidden by app.js once their last day has passed)."""
    h = ''
    for e, day, g, rel, scope in items:
        end = j2g(*jparse(max(e.get('validTo') or day, day))).isoformat()
        det = e.get('detail') or ''
        h += (f'<aside class="breaking" data-end="{end}" aria-label="خبر فوری: تعطیلی ادارات">'
              f'<p class="bk-top"><span class="bk-pill">خبر فوری</span><span class="bk-day">{rel_span(" ", rel=rel, g=g.isoformat())}{E(bk_day(e, day))}</span></p>'
              f'<p class="bk-title">{E(scope)} تعطیل است</p>'
              + (f'<p class="bk-det">{E(fa_text(det))}</p>' if det else '')
              + f'<a class="bk-src" href="{E(e["url"])}" rel="nofollow noopener" target="_blank">منبع: {E(e.get("outlet", ""))}</a></aside>')
    return f'<div class="bkwrap">{h}</div>' if h else ''
def breaking_place(prov, county=None):
    return breaking_html([(e, d, g, r, bk_scope(e, prov, county)) for e, d, g, r in office_closures(prov, county)])
def breaking_home():
    agg = {}
    for pn in P:
        for e, d, g, r in office_closures(pn, None):
            a = agg.setdefault(e['url'], [e, d, g, r, []]); a[4].append(pn)
    return breaking_html([(e, d, g, r, bk_scope(e, provs=ps)) for e, d, g, r, ps in agg.values()])

ORG = {"@type": "Organization", "name": "فردا تعطیله؟", "url": SITE + '/'}
def crumbs_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i+1, "name": n, "item": absu(u)} for i, (n, u) in enumerate(items)]}
def faq_ld(qas):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qas]}
def webpage_ld(title, path, desc):
    return {"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": absu(path), "description": desc,
            "inLanguage": "fa-IR", "dateModified": UPDATED_ISO, "publisher": ORG}
def faq_html(qas):
    return '<div class="faq">' + '\n'.join(f'<details><summary><h3>{E(q)}</h3></summary><p>{E(a)}</p></details>' for q, a in qas) + '</div>'

# ---------- build ----------
KEEP = ('.git', 'CNAME', 'README.md', '.nojekyll', '.github', '_generator', '.gitignore')
if os.path.exists(OUT):
    for n in os.listdir(OUT):
        if n in KEEP: continue
        p = os.path.join(OUT, n)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
os.makedirs(os.path.join(OUT, 'assets'), exist_ok=True)
for f in ('style.css', 'app.js', 'Vazirmatn.woff2', 'favicon.svg', 'og.png', 'apple-touch-icon.png', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png'):
    shutil.copy(os.path.join(HERE, 'static', f), os.path.join(OUT, 'assets', f))
    VER[f] = h8(open(os.path.join(HERE, 'static', f), 'rb').read())
for f in ('favicon.ico', 'favicon.svg', 'apple-touch-icon.png'):    # browsers request these at the site root
    shutil.copy(os.path.join(HERE, 'static', f), os.path.join(OUT, f))
open(os.path.join(OUT, '.nojekyll'), 'w').close()
if CONF.get('cname'):
    open(os.path.join(OUT, 'CNAME'), 'w').write(CONF['cname'] + '\n')

counties_of = {pi: [] for pi in range(len(P))}
for ci, (n, pi) in enumerate(C): counties_of[pi].append(ci)
bakhsh_of = {ci: [] for ci in range(len(C))}
for bi, (n, ci) in enumerate(B): bakhsh_of[ci].append(bi)
cities_of = {ci: [] for ci in range(len(C))}
for n, bi in T: cities_of[B[bi][1]].append(n)

SICON = '<svg class="sicon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.6"/><path d="M15.5 15.5L21 21" stroke="currentColor" stroke-width="2.8" stroke-linecap="round"/></svg>'
def search_box(ph='اسم شهر، شهرستان، استان یا دانشگاه…', iid='q', label='جست‌وجوی شهر، شهرستان، بخش، استان یا دانشگاه', extra='', cls='search'):
    return (f'<div class="{cls}">{SICON}<input id="{iid}" type="search" placeholder="{ph}" autocomplete="off" spellcheck="false" aria-label="{label}" '
            f'role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="{iid}r"{extra}>'
            f'<div class="results" id="{iid}r" role="listbox" aria-label="نتیجه‌ها"></div>'
            f'<div class="qmsg" id="{iid}m" hidden></div><div class="sr-only" id="{iid}l" role="status" aria-live="polite"></div></div>')

# data files
os.makedirs(os.path.join(OUT, 'data', 'v'), exist_ok=True)
def dump(obj, rel, **kw):
    b = json.dumps(obj, ensure_ascii=False, **kw).encode('utf-8')
    open(os.path.join(OUT, rel), 'wb').write(b)
    return h8(b)
UNI_REG = {u[0]: u[2] for u in F.UNIVERSITIES}
geo = {'p': [[P[i], purl(i)] for i in range(len(P))], 'c': [[n, pi, curl(ci)] for ci, (n, pi) in enumerate(C)], 'b': B, 't': T,
       'u': [[n, P.index(UNI_P[n]) if UNI_P[n] in P else -1, uurl(n), ' '.join(UNI_REG.get(n, []))] for n in UNIS]}
VER['geo'] = dump(geo, 'data/geo.json', separators=(',', ':'))
# village chunks: drop exact duplicates (same name in the same bakhsh) that exist in the source data
VDUP = 0; vh = hashlib.sha1()
for pi in range(len(P)):
    src = open(os.path.join(DATA, f'ft-p{pi:02d}.js'), encoding='utf-8').read()
    m = re.match(r'\s*window\.FT_VILLAGES&&window\.FT_VILLAGES\((\d+),(\[.*\])\);?\s*$', src, re.S)
    if not m or int(m.group(1)) != pi: die('VILLAGE DATA FORMAT', [f'ft-p{pi:02d}.js does not look like window.FT_VILLAGES&&window.FT_VILLAGES({pi},[...])'])
    arr = json.loads(m.group(2)); seen = set(); out = []
    for v in arr:
        k = (re.sub(r'\s+', ' ', v[0].replace('آ', 'ا')).strip(), v[1])
        if k in seen: VDUP += 1; continue
        seen.add(k); out.append(v)
    b = f'window.FT_VILLAGES&&window.FT_VILLAGES({pi},{json.dumps(out, ensure_ascii=False, separators=(",", ":"))});'.encode('utf-8')
    open(os.path.join(OUT, 'data', 'v', f'p{pi:02d}.js'), 'wb').write(b); vh.update(b)
VER['vv'] = vh.hexdigest()[:10]
# machine-readable statuses: one record per announcement (schema 2: national / provinces / province / county / bakhsh)
DATA_SIG = data_sig(ENTRIES + UPCOMING)
STATUS_JSON = {'schema': 2, 'checkedAt': UPDATED_ISO, 'forDate': FOR, 'sig': DATA_SIG,
               'precedence': 'county > province-level; among province-level (province, provinces, national) the newest publishedAt wins; same time: province > provinces > national; a university entry (scope university) applies only to that university and overrides the national/province universities entry for it',
               'entries': ENTRIES,
               'upcoming': UPCOMING}   # announcements that start after forDate (not applied to forDate)
dump(STATUS_JSON, 'data/status.json', indent=1)
try:
    F.validate_emitted(json.load(open(os.path.join(OUT, 'data', 'status.json'), encoding='utf-8')), IDX)
except F.DataError as ex:
    die('EMITTED data/status.json IS INVALID', ex.errors)

# --- exams (first semester) — data in ../exams.js ---
EXN = [e for e in EX['entries'] if F.url_ok(e.get('url'))]
EX_CHECKED = ts_label(parse_ts(EX.get('checkedAt', ''))) or CHECKED_LABEL
EX_URL = ROOT + 'emtehanat/'
MODE_FA = {'inperson': 'حضوری', 'online': 'مجازی', 'mixed': 'ترکیبی', 'unannounced': 'اعلام نشده'}
MODE_CLS = {'inperson': 'open', 'online': 'remote', 'mixed': 'remote', 'unannounced': 'none'}
LEVEL_FA = {'schools': 'امتحانات نوبت اول مدارس', 'retake12': 'امتحانات هماهنگ پایه‌ی دوازدهم', 'universities': 'امتحانات پایان‌ترم دانشگاه‌ها'}
def ex_find(level, prov=None):
    if prov:
        for e in EXN:
            if e['level'] == level and e.get('scope') == 'province' and e.get('province') == prov: return e
    for e in EXN:
        if e['level'] == level and e.get('scope') == 'national': return e
    return None
def ex_dates(e):
    if e.get('from') and e.get('to'): return f'از {jshort(e["from"])} تا {jshort(e["to"])}'
    if e.get('from'): return f'از {jshort(e["from"])}'
    return e.get('dates', '')
def ex_pub(e):
    p = e.get('publishedAt', '')
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', p):
        y, m, d = map(int, p.split('-')); return jlabel(jstr(datetime.date(y, m, d)), False)
    return pub_label(e)
def ex_card(level, prov=None, show_scope=True):
    e = ex_find(level, prov)
    mode = e['mode'] if e else 'unannounced'
    h = f'<div class="card stat {MODE_CLS[mode]}"><div class="cat">{LEVEL_FA[level]}</div><div class="val">{MODE_FA[mode]}</div>'
    if not e:
        return h + '<p class="det">تا آخرین بررسی، اطلاعیه‌ای با منبع ثبت نشده است.</p></div>'
    dt = ex_dates(e)
    if dt: h += f'<p class="det"><b>زمان:</b> {E(fa_text(dt))}</p>'
    if e.get('detail'): h += f'<p class="det">{E(fa_text(e["detail"]))}</p>'
    if show_scope and prov:
        h += f'<p class="det">{"اطلاعیه‌ی خود استان" if e.get("scope") == "province" else "طبق اطلاعیه‌ی کشوری؛ اطلاعیه‌ی جداگانه‌ای برای این استان ثبت نشده"}.</p>'
    pl = ex_pub(e)
    more = ''.join(f' <a class="srcbig" href="{E(l["url"])}" rel="nofollow noopener" target="_blank">{E(l["outlet"])}</a>' for l in e.get('links', []))
    h += (f'<div class="src">{badge(e)}{E(e.get("announcer",""))}' + (f'<small class="pub">انتشار: {E(pl)}</small>' if pl else '') + quote_html(e)
          + f'<a class="srcbig" href="{E(e["url"])}" rel="nofollow noopener" target="_blank">منبع: {E(e.get("outlet",""))}</a>{more}</div>')
    return h + '</div>'
def ex_box(prov):
    return f'''<h2 id="emtehanat">امتحانات نیمسال اول در {E(prov)}</h2>
<div class="answer">{ex_card("schools", prov)}{ex_card("universities", prov)}</div>
<p class="hint">جزئیات امتحانات هماهنگ دوازدهم و همه‌ی استان‌ها در <a href="{EX_URL}">صفحه‌ی امتحانات نیمسال اول</a>.</p>'''
def ex_line(prov):
    e = ex_find('schools', prov); u = ex_find('universities', prov)
    a = f'مدارس: {MODE_FA[e["mode"]]}' + (f' ({fa_text(ex_dates(e))})' if ex_dates(e) else '') if e else 'مدارس: اعلام نشده'
    b = f'دانشگاه‌ها: {MODE_FA[u["mode"]]}' + (f' ({fa_text(ex_dates(u))})' if ex_dates(u) else '') if u else 'دانشگاه‌ها: اعلام نشده'
    return f'{a}؛ {b}'

# ---------- share images (1200x630) per province, and per county only when it has its own announcement ----------
SKIP_SHARE = os.environ.get('FT_SKIP_SHARE') == '1'
os.makedirs(os.path.join(OUT, 'share'), exist_ok=True)
SLAB = {'closed': 'تعطیل', 'remote': 'غیرحضوری', 'open': 'حضوری/باز', 'none': 'اطلاعیه‌ای ثبت نشده', 'unknown': 'اطلاعیه‌ی تازه‌ای ثبت نشده'}
COL = {'closed': ('#ffffff', '#c62828'), 'remote': ('#c62828', '#fdecec'), 'open': ('#1b7f3b', '#e8f6ec'), 'none': ('#5d6673', '#eef0f3'), 'unknown': ('#a15c00', '#eef0f3')}
if not SKIP_SHARE:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    FONT_PATH = os.path.join(HERE, 'Vazirmatn-var.ttf')
    _FC = {}
    def _font(size, weight='Bold'):
        k = (size, weight)
        if k not in _FC:
            f = ImageFont.truetype(FONT_PATH, size, layout_engine=ImageFont.Layout.RAQM)
            try: f.set_variation_by_name(weight)
            except Exception: pass
            _FC[k] = f
        return _FC[k]
    _BG = None
    def _bg():
        global _BG
        if _BG is None:
            W, H = 1200, 630
            im = Image.new('RGB', (W, H), '#f6f7f9')
            for (cx, cy, r, c) in [(1050, 80, 380, (205, 222, 255)), (120, 560, 360, (214, 245, 238)), (700, 620, 300, (232, 222, 255))]:
                blob = Image.new('L', (W, H), 0); ImageDraw.Draw(blob).ellipse((cx - r, cy - r, cx + r, cy + r), fill=150)
                im.paste(Image.new('RGB', (W, H), c), (0, 0), blob.filter(ImageFilter.GaussianBlur(90)))
            _BG = im
        return _BG.copy()
def share_img(name, place_title, prov, county):
    fp = os.path.join(OUT, 'share', name + '.png')
    if SKIP_SHARE: return f"{SITE}/share/{name}.png"
    W, H = 1200, 630
    im = _bg(); d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 36, W - 40, H - 36), radius=36, fill='#ffffff', outline='#e3e6eb', width=2)
    d.rounded_rectangle((W - 120, 70, W - 76, 114), radius=10, fill='#1f4fd6')
    d.line([(W - 110, 93), (W - 100, 103), (W - 85, 84)], fill='#ffffff', width=6, joint='curve')
    d.text((W - 136, 92), 'فردا تعطیله؟', font=_font(36, 'ExtraBold'), fill='#14171c', anchor='rm', direction='rtl', language='fa')
    d.text((W - 80, 166), place_title, font=_font(54, 'ExtraBold'), fill='#14171c', anchor='rm', direction='rtl', language='fa')
    d.text((W - 80, 226), 'وضعیت برای ' + FOR_LABEL, font=_font(30, 'Medium'), fill='#5d6673', anchor='rm', direction='rtl', language='fa')
    y = 304
    for cat, catfa in CATS:
        st, e = state_of(prov, county, cat)
        fg, bg = COL[st]
        d.text((W - 80, y), catfa, font=_font(38, 'Bold'), fill='#14171c', anchor='rm', direction='rtl', language='fa')
        lab = SLAB[st]; f = _font(34, 'ExtraBold')
        tw = d.textlength(lab, font=f, direction='rtl', language='fa')
        x1 = W - 330; d.rounded_rectangle((x1 - tw - 44, y - 31, x1, y + 31), radius=31, fill=bg, outline=('#c62828' if st == 'remote' else None), width=(3 if st == 'remote' else 0))
        d.text((x1 - 22, y), lab, font=f, fill=fg, anchor='rm', direction='rtl', language='fa')
        u = until_label(e) if st not in ('none', 'unknown') else ''
        if u: d.text((x1 - tw - 74, y), u, font=_font(30, 'Medium'), fill='#5d6673', anchor='rm', direction='rtl', language='fa')
        y += 80
    d.text((80, H - 80), 'fardatatile.ir', font=_font(34, 'Bold'), fill='#1f4fd6', anchor='lm')
    d.text((W - 80, H - 80), 'با منبع هر اطلاعیه', font=_font(28, 'Medium'), fill='#5d6673', anchor='rm', direction='rtl', language='fa')
    import io
    buf = io.BytesIO(); im.save(buf, 'PNG', optimize=True); data = buf.getvalue()
    if not (os.path.exists(fp) and open(fp, 'rb').read() == data):
        open(fp, 'wb').write(data)
    return f"{SITE}/share/{name}.png"
# keep share PNGs that already exist in OUT (they are rewritten only when their content changes)
P_IMG = [share_img(f'p{pi:02d}', f'استان {P[pi]}', P[pi], None) for pi in range(len(P))]
def has_own(cn, pn):
    return any(e['scope'] == 'county' and e['province'] == pn and e.get('county') == cn for e in ENTRIES + EXPIRED)
def county_img(ci):
    cn, pi = C[ci]
    return share_img(f'c{ci:03d}', f'شهرستان {cn}', P[pi], cn) if has_own(cn, P[pi]) else P_IMG[pi]
SHARE_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 13v6a2 2 0 002 2h10a2 2 0 002-2v-6" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
def share_btn(text, url, img):
    return (f'<div class="sharebar"><button type="button" class="sharebtn" data-text="{E(text)}" data-url="{E(url)}" data-img="{E(img)}">'
            f'{SHARE_ICON}اشتراک‌گذاری وضعیت</button>'
            f'<a class="sharealt" href="https://wa.me/?text={urllib.parse.quote(text + " " + url)}" target="_blank" rel="noopener">واتساپ</a>'
            f'<a class="sharealt" href="https://t.me/share/url?url={urllib.parse.quote(url)}&amp;text={urllib.parse.quote(text)}" target="_blank" rel="noopener">تلگرام</a>'
            f'<a class="sharealt" href="{E(img)}" download>دانلود تصویر</a></div>')
def share_text(place, prov, county):
    bits = []
    for cat, catfa in CATS:
        st, e = state_of(prov, county, cat)
        u = until_label(e) if st not in ('none', 'unknown') else ''
        bits.append(f'{catfa}: {SLAB[st]}' + (f' ({u})' if u else ''))
    return f'{place} برای {FOR_NOYEAR}: ' + '؛ '.join(bits) + '.'

# compact per-place states for the in-page finder (data/st.json)
SRCS, SRC_IX = [], {}
def st_cell(prov, county, cat):
    st, e = state_of(prov, county, cat)
    k = ''
    if e:
        if e['url'] not in SRC_IX: SRC_IX[e['url']] = len(SRCS); SRCS.append([e.get('outlet', ''), e['url']])
        k = SRC_IX[e['url']]
    return [st, until_label(e) if st not in ('none', 'unknown') else '', k]
_p = [[st_cell(P[pi], None, cat) for cat, _ in CATS] for pi in range(len(P))]
_c = [[st_cell(P[pi], cn, cat) for cat, _ in CATS] for cn, pi in C]
def st_cell2(prov, county, cat):
    st, e = R2.state_of(prov, county, cat)
    k = ''
    if e:
        if e['url'] not in SRC_IX: SRC_IX[e['url']] = len(SRCS); SRCS.append([e.get('outlet', ''), e['url']])
        k = SRC_IX[e['url']]
    return [st, until_label(e) if st not in ('none', 'unknown') and e.get('validTo') != NEXT else '', k]
_nx = {'forG': NEXT_G.isoformat(), 'for': NEXT_LABEL, 'forShort': NEXT_NOYEAR,
       'p': [[st_cell2(P[pi], None, cat) for cat, _ in CATS] for pi in range(len(P))],
       'c': [[st_cell2(P[pi], cn, cat) for cat, _ in CATS] for cn, pi in C]} if NEXT_ON else None
_bn = sorted({bi for e in ENTRIES if e['scope'] == 'bakhsh' for bi, (bn, ci) in enumerate(B) if bn == e.get('bakhsh') and C[ci][0] == e.get('county') and P[C[ci][1]] == e['province']})
# «خبر فوری» boxes for the finder card: one record per announcement, with the provinces (pp) and counties (cc) it applies to
_bk = {}
def _bk_add(e, d, g, pi=None, ci=None):
    if e['url'] not in SRC_IX: SRC_IX[e['url']] = len(SRCS); SRCS.append([e.get('outlet', ''), e['url']])
    r = _bk.setdefault(e['url'], {'g': g.isoformat(), 'end': j2g(*jparse(max(e.get('validTo') or d, d))).isoformat(), 'day': bk_day(e, d),
                                  'nat': 1 if e.get('scope') == 'national' else 0, 'own': 1 if e.get('scope') in ('county', 'bakhsh') else 0,
                                  'det': fa_text(e.get('detail') or ''), 's': SRC_IX[e['url']], 'pp': [], 'cc': []})
    if pi is not None: r['pp'].append(pi)
    if ci is not None: r['cc'].append(ci)
for pi in range(len(P)):
    for e, d, g, _r in office_closures(P[pi], None): _bk_add(e, d, g, pi=pi)
for ci, (cn, pi) in enumerate(C):
    for e, d, g, _r in office_closures(P[pi], cn): _bk_add(e, d, g, ci=ci)
# universities for the finder card: per university [classes, administration], each [state, until, source idx, how]
def st_ucell(n, cat):
    st, e, how = uni_state(n, cat)
    k = ''
    if e:
        if e['url'] not in SRC_IX: SRC_IX[e['url']] = len(SRCS); SRCS.append([e.get('outlet', ''), e['url']])
        k = SRC_IX[e['url']]
    return [st, until_label(e) if st not in ('none', 'unknown') and e.get('validTo') != FOR else '', k, how]
_u = [[st_ucell(n, 'universities'), st_ucell(n, 'offices')] for n in UNIS]
# 3-day strip (forDate and the 2 days after) for «شهر من»: one 9-letter code per place (3 days × مدارس/دانشگاه‌ها/ادارات)
SCODE = {'closed': 'c', 'remote': 'r', 'open': 'o', 'none': 'n', 'unknown': 'u'}
DY_G = [FOR_G + datetime.timedelta(days=i) for i in range(3)]
DY_R = [R, R2, F.Resolver(ST['entries'], jstr(DY_G[2]), P)]
_dy = {'g': [g.isoformat() for g in DY_G], 'lab': [jlabel(jstr(g)).rsplit(' ', 1)[0] for g in DY_G],
       'p': [''.join(SCODE[r.state_of(P[pi], None, c)[0]] for r in DY_R for c, _ in CATS) for pi in range(len(P))],
       'c': [''.join(SCODE[r.state_of(P[pi], cn, c)[0]] for r in DY_R for c, _ in CATS) for cn, pi in C]}
VER['st'] = dump({'checkedAt': UPDATED_ISO, 'forDate': FOR, 'forG': FOR_G.isoformat(), 'for': FOR_LABEL, 'forShort': FOR_NOYEAR, 'pimg': P_IMG,
                  'cats': [c for _, c in CATS], 'lab': CHIP_FA, 'src': SRCS, 'p': _p, 'c': _c, 'bn': _bn, 'nx': _nx, 'bk': list(_bk.values()), 'u': _u, 'ucats': list(UCAT.values()), 'dy': _dy},
                 'data/st.json', separators=(',', ':'))

def place_table(first_col, rows_html, caption):
    head = f'<th scope="col">{first_col}</th>' + ''.join(f'<th scope="col">{c}</th>' for _, c in CATS)
    return f'<div class="tw"><table class="list rtable"><caption class="sr-only">{caption}</caption><thead><tr>{head}</tr></thead><tbody>{rows_html}</tbody></table></div>'

# --- home ---
rows = ''
for pi in range(len(P)):
    rows += '\n' + f'<tr><th scope="row"><a href="{purl(pi)}">{E(P[pi])}</a></th>' + ''.join(cell(P[pi], None, cat, cf) for cat, cf in CATS) + '</tr>'
def tally_text(cat, catfa, so=None):
    so = so or state_of
    t = {}
    for pi in range(len(P)):
        s = so(P[pi], None, cat)[0]; t[s] = t.get(s, 0) + 1
    bits = []
    for s, w in (('closed', 'تعطیل'), ('remote', 'غیرحضوری'), ('open', 'حضوری/باز')):
        if t.get(s): bits.append(f'{fa(t[s])} استان {w}')
    n = t.get('none', 0) + t.get('unknown', 0)
    if n == len(P): return f'{catfa}: برای هیچ استانی اطلاعیه‌ای ثبت نشده'
    if n: bits.append(f'برای {fa(n)} استان اطلاعیه‌ای ثبت نشده')
    return f'{catfa}: ' + '، '.join(bits)
def tally_html(cat, catfa, so=None):
    so = so or state_of
    t = {}
    for pi in range(len(P)):
        s = so(P[pi], None, cat)[0]; t[s] = t.get(s, 0) + 1
    bits = []
    for s, w in (('closed', 'تعطیل'), ('remote', 'غیرحضوری'), ('open', 'حضوری/باز')):
        if t.get(s): bits.append(hl_span(s, E(f'{fa(t[s])} استان {w}')))
    n = t.get('none', 0) + t.get('unknown', 0)
    if n == len(P): return E(f'{catfa}: برای هیچ استانی اطلاعیه‌ای ثبت نشده')
    if n: bits.append(E(f'برای {fa(n)} استان اطلاعیه‌ای ثبت نشده'))
    return E(catfa) + ': ' + '، '.join(bits)
summary_html = '؛ '.join(tally_html(cat, cf) for cat, cf in CATS)
summary = '؛ '.join(tally_text(cat, cf) for cat, cf in CATS)
CAT_ORDER = {c: i for i, (c, _) in enumerate(CATS)}
next_summary = '؛ '.join(tally_html(cat, cf, R2.state_of) for cat, cf in CATS) if NEXT_ON else ''
NEXT_NOTE = (f'<div class="note nextnote" id="pasfarda"><b>{rel_span(" ", rel=NEXT_REL, g=NEXT_G.isoformat())}{E(NEXT_NOYEAR)}:</b> {next_summary}. '
             + ''.join(f'<br><b>{dict(CATS)[e["category"]]}:</b> {E(fa_text(e["detail"]))}' for e in sorted(UPCOMING, key=lambda e: CAT_ORDER[e['category']])
                     if e['scope'] == 'national' and e['validFrom'] == NEXT and e.get('detail'))
             + f'<br><a href="#akhbar">متن و منبع اطلاعیه‌ها</a></div>') if NEXT_ON else ''
# latest announcements (unique by url)
seen, latest = set(), []
for e in sorted(ENTRIES + UPCOMING, key=F.pub_key, reverse=True):
    if e['url'] in seen: continue
    seen.add(e['url']); latest.append(e)
def superseded(e):
    """True when no province/county this announcement covers still uses it."""
    if e['scope'] == 'bakhsh': return False
    vf = e.get('validFrom', '')
    if vf > NEXT: return False
    if e['scope'] == 'university':
        res = R2 if vf > FOR else R
        return (res.uni_state(e['university'], e['category'], UNI_P.get(e['university']))[1] or {}).get('url') != e['url']
    eff = (R2 if vf > FOR else R).eff
    if e['scope'] == 'county': return (eff(e['province'], e['county'], e['category']) or {}).get('url') != e['url']
    return all((eff(p, None, e['category']) or {}).get('url') != e['url'] for p in F.provinces_of(e, P))
def lat_li(e):
    old = superseded(e)
    tag = '<span class="badge news">جایگزین شده با اطلاعیه‌ی جدیدتر</span>' if old else ''
    rng = range_label(e)
    sn = scope_note(e) or (f'استان {e["province"]}' if e.get('province') else '')
    if e.get('scope') == 'university': sn = f'{sn} ({UCAT[e["category"]]})'
    return (f'<li{" class=\"old\"" if old else ""}><small class="pub">انتشار: {E(pub_label(e))}{(" · " + E(rng)) if rng else ""}{(" · " + E(sn)) if sn else ""}</small>{tag}<b>{E(e.get("announcer",""))}</b> ({E(e.get("outlet",""))})'
            + ((": " + quote_html(e)) if quote_html(e) else "") + f' <a class="srcbig" href="{E(e["url"])}" rel="nofollow noopener" target="_blank">منبع</a></li>')
lat = '\n'.join(lat_li(e) for e in latest[:12])
def feed_scope(e):
    s = e.get('scope')
    if s == 'national': return 'سراسری'
    if s == 'provinces': return f'{fa(len(e["provinces"]))} استان'
    if s == 'university': return e.get('university', '')
    if s in ('county', 'bakhsh'): return f'شهرستان {e.get("county", "")}' + (f'، بخش {e.get("bakhsh")}' if s == 'bakhsh' else '')
    return f'استان {e.get("province", "")}'
def feed_li(e):
    d = parse_ts(e.get('publishedAt', ''))
    rng = range_label(e)
    return (f'<li class="fi"><div class="fl1">{chip(e["state"])}<b class="fcat">{E(cat_label(e))}</b><span class="fsc">{E(feed_scope(e))}</span>{ago_html(d)}</div>'
            f'<div class="fl2">{E(e.get("announcer", ""))}{(" · " + E(rng)) if rng else ""} · <a href="{E(e["url"])}" rel="nofollow noopener" target="_blank">منبع: {E(e.get("outlet", ""))}</a></div></li>')
FEED = [e for e in latest if not superseded(e)][:6]
feed_html = (f'<section class="feed" id="taze" aria-labelledby="taze-h"><h2 id="taze-h"><span class="livedot" aria-hidden="true"></span>تازه‌ترین اطلاعیه‌ها</h2>'
             f'<ul class="flist">{"".join(feed_li(e) for e in FEED)}</ul>'
             f'<p class="fmore"><a href="#akhbar">همه‌ی اطلاعیه‌ها با متن کامل</a> · <span class="hint">این صفحه هر چند دقیقه خودش اطلاعیه‌ی تازه را چک می‌کند.</span></p></section>') if FEED else ''
QUICK = ['تهران', 'خراسان رضوی', 'اصفهان', 'فارس', 'البرز', 'آذربایجان شرقی', 'خوزستان', 'مازندران', 'گیلان', 'کرمان']
chips_html = ('<div class="qchips" id="qchips" aria-label="دسترسی سریع"><span class="qcl">دسترسی سریع:</span>'
              + ''.join(f'<a class="qchip" href="{purl(P.index(n))}" data-pi="{P.index(n)}">{E(n)}</a>' for n in QUICK if n in P)
              + f'<a class="qchip uni" href="{UNI_URL}">دانشگاه‌ها</a></div>')
def uni_teaser():
    own = [n for n in UNI_OWN]
    nat = [x for x in ENTRIES if x.get('scope') == 'national' and x.get('category') == 'universities']
    natst = max(nat, key=F.rank)['state'] if nat else 'none'
    li = ''.join(f'<li><a href="{uurl(n)}">{E(n)}</a>: کلاس‌ها {chip(uni_state(n, "universities")[0])}'
                 + (f' · اداری {chip(uni_state(n, "offices")[0])}' if uni_state(n, 'offices')[2] == 'own' else '') + '</li>' for n in own)
    return (f'<h2 id="daneshgah">دانشگاه‌ها</h2><p>سایر دانشگاه‌ها طبق اطلاعیه‌ی کشوری وزارت علوم: {chip(natst)}. '
            + (f'این دانشگاه‌ها اطلاعیه‌ی اختصاصی دارند:</p><ul class="unil">{li}</ul>' if own else '</p>')
            + f'<p><a class="qmore" href="{UNI_URL}">وضعیت همه‌ی دانشگاه‌ها و جست‌وجوی دانشگاه ←</a></p>')
title = f'فردا تعطیله؟ وضعیت مدارس، دانشگاه‌ها و ادارات — {FOR_NOYEAR}'
desc = f'وضعیت تعطیلی و غیرحضوری شدن مدارس، دانشگاه‌ها و ادارات همه‌ی استان‌ها و شهرستان‌های ایران برای {FOR_LABEL}، با منبع هر اطلاعیه. {summary}.'
home_qas = [
    (f'آیا مدارس {DAYW}{FOR_LABEL} تعطیل است؟', f'طبق اطلاعیه‌های ثبت‌شده: {summary}. وضعیت هر استان و شهرستان با منبع اطلاعیه در همین سایت آمده است.'),
    ('فرق «تعطیل» و «غیرحضوری» چیست؟', 'غیرحضوری یعنی مدرسه حضوری نیست اما آموزش از طریق شبکه‌ی شاد ادامه دارد؛ تعطیل یعنی آموزش برگزار نمی‌شود.'),
    ('«اطلاعیه‌ای ثبت نشده» یعنی باز است؟', 'نه. یعنی تا آخرین بررسی، اطلاعیه‌ی صریحی با منبع پیدا نشده است؛ برای اطمینان اطلاعیه‌ی رسمی استان را ببین.'),
    ('اطلاعات از کجا می‌آید؟', 'از اطلاعیه‌های نهادهای رسمی و خبرگزاری‌های معتبر، مثل استانداری و آموزش و پرورش. زیر هر وضعیت لینک منبع آمده است.'),
]
REL_LABEL = (f'{rel_span("")} (' + FOR_LABEL.rsplit(" ", 1)[0] + ')') if FOR_REL else E(FOR_LABEL)
body = f'''<h1 class="hh">فردا تعطیله؟</h1>
<div class="finder hero" id="jostoju"><label for="q" class="flabel">شهر، استان یا دانشگاهت را جست‌وجو کن</label>{search_box('اسم شهر یا دانشگاه…')}
{chips_html}<div id="qcard" class="qcard" hidden></div></div>
<div id="mycity" class="qcard mycity" hidden></div>
<p class="sub">وضعیت مدارس، دانشگاه‌ها و ادارات برای <b>{FOR_LABEL}</b>؛ هر استان، هر شهرستان، با منبع هر اطلاعیه.</p>
{datebar(CHECKED_LABEL, CHECKED)}
<noscript><p class="hint">جست‌وجو به جاوااسکریپت نیاز دارد؛ استانت را از <a href="#ostan-ha">جدول استان‌ها</a> انتخاب کن.</p></noscript>
<div class="note" id="kholase"><b>خلاصه‌ی <span class="rellabel">{REL_LABEL}</span>:</b> {summary_html}. «غیرحضوری» یعنی آموزش در شاد ادامه دارد. «اطلاعیه‌ای ثبت نشده» به معنای باز بودن قطعی نیست.</div>
{NEXT_NOTE}{feed_html}<p class="intro">«فردا تعطیله؟» هر روز اطلاعیه‌های تعطیلی و غیرحضوری شدن مدارس، دانشگاه‌ها و ادارات را برای همه‌ی ۳۱ استان و ۴۴۸ شهرستان ایران جمع می‌کند. وضعیت هر جا با اسم اعلام‌کننده، متن اطلاعیه و لینک خبر آمده تا خودت بتوانی منبع را ببینی. اطلاعیه‌ها چند بار در روز، ظهر و عصر و شب، بررسی می‌شوند و صفحه‌ها به‌روز می‌شوند. اگر شهرت در جدول نیست، اسمش را در کادر جست‌وجو بنویس یا صفحه‌ی استانت را باز کن. برای روستاها هم وضعیت شهرستان همان روستا ملاک است، مگر بخش آن جداگانه اعلام شده باشد.</p>
<h2 id="ostan-ha">وضعیت استان‌ها برای {FOR_SHORT}</h2>
{place_table("استان", rows, f"وضعیت مدارس، دانشگاه‌ها و ادارات هر استان برای {FOR_LABEL}")}
<h2 id="emtehanat">امتحانات نیمسال اول</h2><p>{E(ex_line(None))}. <a href="{EX_URL}">جزئیات و وضعیت هر استان</a></p>
{uni_teaser()}
<h2 id="akhbar">آخرین اطلاعیه‌ها</h2><ul class="updates">{lat}</ul>
<h2 id="porsesh">پرسش‌های رایج</h2>{faq_html(home_qas)}'''
VER.setdefault('st', '')
page(ROOT, title, desc, body, top=breaking_home(), jsonld=[
    {"@context": "https://schema.org", "@type": "WebSite", "name": "فردا تعطیله؟", "url": SITE + '/', "inLanguage": "fa-IR"},
    webpage_ld(title, ROOT, desc), faq_ld(home_qas)])


# ---------- university cards (/daneshgah/ and province pages) ----------
def uni_where(n):
    pv = UNI_P[n]
    return f'استان {pv}' if pv else 'سراسری: همه‌ی واحدها در همه‌ی استان‌ها'
def uni_row(n, cat, full=True):
    st, e, how = uni_state(n, cat)
    u = until_label(e) if st not in ('none', 'unknown') and e and e.get('validTo') != FOR else ''
    h = (f'<div class="urow"><span class="qcat">{UCAT[cat]}</span>{chip(st)}' + (f'<small class="until">{E(u)}</small>' if u else '')
         + src_icon(e, st == 'unknown') + '</div>')
    if not full: return h
    if how == 'prov':
        h += f'<p class="unote">{"طبق اطلاعیه‌ی " + ("استان " + UNI_P[n] if e.get("scope") == "province" else "مشترک چند استان" if e.get("scope") == "provinces" else "کشوری وزارت علوم")}؛ اطلاعیه‌ی جداگانه‌ای برای این دانشگاه ثبت نشده.</p>'
    elif how == 'none' and cat == 'offices':
        h += '<p class="unote">برای امور اداری این دانشگاه اطلاعیه‌ای ثبت نشده؛ این به معنای باز بودن قطعی نیست.</p>'
    elif how == 'expired':
        h += f'<p class="unote">اطلاعیه‌ی قبلی فقط تا {jshort(e["validTo"])} معتبر بود.</p>'
    return h
def uni_src(n):
    """Source block(s) for a university's own announcements (one per distinct url)."""
    seen, h = set(), ''
    for cat in UCAT:
        st, e, how = uni_state(n, cat)
        if how != 'own' or e['url'] in seen: continue
        seen.add(e['url'])
        pl = pub_label(e)
        h += (f'<div class="src">' + (f'<p class="det">{E(fa_text(e["detail"]))}</p>' if e.get('detail') else '') + f'{badge(e)}{E(e.get("announcer", ""))}'
              + (f'<small class="pub">انتشار: {E(pl)}</small>' if pl else '') + quote_html(e)
              + f'<a class="srcbig" href="{E(e["url"])}" rel="nofollow noopener" target="_blank">منبع: {E(e.get("outlet", ""))}</a></div>')
    return h
def uni_keys(n):
    return ' '.join([n] + UNI_REG.get(n, []) + ([UNI_P[n]] if UNI_P[n] else ['سراسری']))
def uni_card(n):
    own = n in UNI_OWN
    return (f'<article class="card uni{" own" if own else ""}" id="u-{E(slug(n))}" data-k="{E(uni_keys(n))}"><h3 class="un">{E(n)}</h3><p class="uw">{E(uni_where(n))}</p>'
            + uni_row(n, 'universities') + uni_row(n, 'offices') + uni_src(n) + '</article>')
def uni_box(pn):
    """Universities of one province (registry + entries), plus nationwide systems that have their own announcement."""
    mine = [n for n in UNIS if UNI_P[n] == pn]
    nat = [n for n in UNIS if UNI_P[n] is None and n in UNI_OWN]
    if not mine and not nat: return ''
    rows = ''.join(f'<li><a class="un" href="{uurl(n)}">{E(n)}{" (همه‌ی واحدها)" if UNI_P[n] is None else ""}</a>'
                   f'<div class="ucells">{uni_row(n, "universities", False)}{uni_row(n, "offices", False)}</div></li>' for n in nat + mine)
    return (f'<h2 id="daneshgah-ha">دانشگاه‌های استان {E(pn)}</h2><ul class="ubox">{rows}</ul>'
            f'<p class="hint">اطلاعیه‌ی خودِ هر دانشگاه فقط برای همان دانشگاه است و بر اطلاعیه‌ی کشوری دانشگاه‌ها مقدم است. «امور اداری» بدون اطلاعیه یعنی چیزی ثبت نشده، نه باز بودن قطعی. '
            f'<a href="{UNI_URL}">همه‌ی دانشگاه‌ها</a></p>')
def compact_finder():
    return (f'<div class="finder compact jsonly" id="jostoju"><label for="q" class="flabel">جای دیگری را می‌خواهی؟</label>'
            f'{search_box("شهر، استان یا دانشگاه…")}</div>')

# --- province pages ---
for pi in range(len(P)):
    pn = P[pi]
    cards = ''.join(stat_card(cat, catfa, state_of(pn, None, cat)) for cat, catfa in CATS)
    crow = ''
    for ci in sorted(counties_of[pi], key=lambda c: C[c][0]):
        crow += '\n' + f'<tr><th scope="row"><a href="{curl(ci)}">{E(C[ci][0])}</a></th>' + ''.join(cell(pn, C[ci][0], cat, cf) for cat, cf in CATS) + '</tr>'
    hl = headline(pn, None)
    title = f'تعطیلی مدارس استان {pn} {DAYW}{FOR_NOYEAR}'
    desc = f'آیا مدارس، دانشگاه‌ها و ادارات استان {pn} {DAYW}{FOR_LABEL} تعطیل است؟ {hl}. وضعیت همه‌ی شهرستان‌های {pn} با منبع هر اطلاعیه.'
    qas = [(f'آیا مدارس استان {pn} {DAYW}تعطیل است؟', STATE_LONG['schools'][state_of(pn, None, 'schools')[0]] + f' ({FOR_LABEL}).'),
           (f'آیا دانشگاه‌های {pn} {DAYW}حضوری است؟', STATE_LONG['universities'][state_of(pn, None, 'universities')[0]] + f' ({FOR_LABEL}).'),
           (f'آیا ادارات {pn} {DAYW}تعطیل است؟', STATE_LONG['offices'][state_of(pn, None, 'offices')[0]] + f' ({FOR_LABEL}).')]
    body = f'''<h1>تعطیلی مدارس و ادارات استان {E(pn)}، {FOR_LABEL}</h1>
<p class="sub">{headline_html(pn, None)}.</p>{datebar(CHECKED_LABEL, CHECKED)}
<div class="answer">{cards}</div>
{next_block(pn, None)}{share_btn(share_text("استان " + pn, pn, None), absu(purl(pi)), P_IMG[pi])}<button type="button" class="savebtn jsonly" data-t="p" data-i="{pi}" data-n="{E(pn)}">ذخیره به‌عنوان «شهر من»</button>
{report_line(purl(pi), "استان " + pn)}
{compact_finder()}
{uni_box(pn)}
{ex_box(pn)}
<h2 id="shahrestan-ha">شهرستان‌های استان {E(pn)}</h2>
{place_table("شهرستان", crow, f"وضعیت شهرستان‌های استان {pn} برای {FOR_LABEL}")}
<h2 class="jsonly" id="rousta">روستای شما در استان {E(pn)}</h2>
{search_box('اسم روستا…', 'vq', f'جست‌وجوی روستا در استان {pn}', f' data-p="{pi}"', 'search vsearch jsonly')}
<p class="hint">روستا اطلاعیه‌ی جداگانه ندارد: وضعیتِ نشان‌داده‌شده مال شهرستانِ آن روستاست، مگر بخش آن جداگانه اعلام شده باشد.</p>
<noscript><p class="hint">جست‌وجوی روستا به جاوااسکریپت نیاز دارد؛ شهرستانِ روستا را از جدول بالا باز کن.</p></noscript>
<h2 id="porsesh">پرسش‌های رایج</h2>{faq_html(qas)}'''
    cr = [('فردا تعطیله؟', ROOT), (f'استان {pn}', purl(pi))]
    page(purl(pi), title, desc, body, crumbs=cr, jsonld=[crumbs_ld(cr), webpage_ld(title, purl(pi), desc), faq_ld(qas)], og=P_IMG[pi], top=breaking_place(pn), report_ctx="استان " + pn)

# --- county pages ---
for ci, (cn, pi) in enumerate(C):
    pn = P[pi]
    cards = ''.join(stat_card(cat, catfa, state_of(pn, cn, cat)) for cat, catfa in CATS)
    notes = bakhsh_notes(pn, cn)
    nh = ''
    if notes:
        nh = '<h2 id="bakhsh-ha">اطلاعیه‌های بخش‌ها</h2><ul class="updates">' + '\n'.join(f'<li><b>بخش {E(e.get("bakhsh",""))}</b>، {dict(CATS)[e["category"]]}: {hl_span(e["state"], STATE_FA[e["state"]])}.{(" " + quote_html(e)) if quote_html(e) else ""} <a class="srcbig" href="{E(e["url"])}" rel="nofollow noopener" target="_blank">منبع</a></li>' for e in notes) + '</ul>'
    cities = sorted(set(cities_of[ci]))
    bks = [B[b][0] for b in bakhsh_of[ci]]
    sib = sorted((c for c in counties_of[pi] if c != ci), key=lambda c: C[c][0])
    hl = headline(pn, cn)
    own = has_own(cn, pn)
    CIMG = county_img(ci)
    ss, se = state_of(pn, cn, 'schools')
    title = f'آیا مدارس {cn} {DAYW}تعطیل است؟ {FOR_NOYEAR}'
    desc = f'وضعیت تعطیلی مدارس، دانشگاه‌ها و ادارات شهرستان {cn} ({pn}) برای {FOR_LABEL}: {hl}. همراه با منبع اطلاعیه.'
    qas = [(f'آیا مدارس {cn} {DAYW}تعطیل است؟', STATE_LONG['schools'][ss] + f' ({FOR_LABEL}).' + (f' منبع: {se.get("announcer","")}.' if se and ss != 'unknown' else '')),
           (f'آیا ادارات {cn} {DAYW}تعطیل است؟', STATE_LONG['offices'][state_of(pn, cn, 'offices')[0]] + f' ({FOR_LABEL}).'),
           (f'آیا دانشگاه‌های {cn} {DAYW}حضوری است؟', STATE_LONG['universities'][state_of(pn, cn, 'universities')[0]] + f' ({FOR_LABEL}).')]
    whose = '' if own else f'<p class="hint">برای شهرستان {E(cn)} اطلاعیه‌ی جداگانه‌ای ثبت نشده؛ وضعیت‌های زیر مال استان {E(pn)} است.</p>'
    body = f'''<h1>تعطیلی مدارس {E(cn)}{rel_span("", lead=" ")}، {FOR_LABEL}</h1>
<p class="sub">شهرستان {E(cn)}، استان <a href="{purl(pi)}">{E(pn)}</a>: {headline_html(pn, cn)}.</p>{datebar(CHECKED_LABEL, CHECKED)}
{whose}<div class="answer">{cards}</div>
{next_block(pn, cn)}{share_btn(share_text(cn, pn, cn), absu(curl(ci)), CIMG)}<button type="button" class="savebtn jsonly" data-t="c" data-i="{ci}" data-n="{E(cn)}">ذخیره به‌عنوان «شهر من»</button>
{report_line(curl(ci), f"شهرستان {cn}، استان {pn}")}
{compact_finder()}{nh}
<h2 id="emtehanat">امتحانات نیمسال اول</h2><p>{E(ex_line(pn))}. <a href="{EX_URL}">جزئیات امتحانات</a></p>
<h2 id="shahr-ha">شهرها و بخش‌های شهرستان {E(cn)}</h2>
<p class="hint">این وضعیت برای همه‌ی شهرها، بخش‌ها و روستاهای شهرستان {E(cn)} است، مگر جداگانه اعلام شده باشد.</p>
<div class="tags">{''.join(f'<span>{E(x)}</span>' for x in cities)}{''.join(f'<span>بخش {E(x)}</span>' for x in bks)}</div>
<h2 id="porsesh">پرسش‌های رایج</h2>{faq_html(qas)}
<h2 id="digar">شهرستان‌های دیگر استان {E(pn)}</h2><div class="grid">{''.join(f'<a href="{curl(c)}">{E(C[c][0])}</a>' for c in sib)}</div>'''
    cr = [('فردا تعطیله؟', ROOT), (f'استان {pn}', purl(pi)), (f'شهرستان {cn}', curl(ci))]
    page(curl(ci), title, desc, body, crumbs=cr, jsonld=[crumbs_ld(cr), webpage_ld(title, curl(ci), desc), faq_ld(qas)], og=CIMG, top=breaking_place(pn, cn), report_ctx=f"شهرستان {cn}، استان {pn}")


# --- universities page (2026-12-21) ---
_own = [n for n in UNIS if n in UNI_OWN]
_nat = [n for n in UNIS if UNI_P[n] is None and n not in UNI_OWN]
_byp = {}
for n in UNIS:
    if n in UNI_OWN or UNI_P[n] is None: continue
    _byp.setdefault(UNI_P[n], []).append(n)
_natu = [x for x in ENTRIES if x.get('scope') == 'national' and x.get('category') == 'universities']
_natst = max(_natu, key=F.rank) if _natu else None
title = f'تعطیلی دانشگاه‌ها {DAYW}{FOR_NOYEAR}: دانشگاه آزاد، پیام نور، تهران، شریف و … | فردا تعطیله؟'
desc = (f'وضعیت کلاس‌ها و امور اداری دانشگاه‌ها برای {FOR_LABEL}، هر دانشگاه با منبع اطلاعیه. '
        + ('دانشگاه‌هایی با اطلاعیه‌ی اختصاصی: ' + '، '.join(_own) + '. ' if _own else '')
        + (f'بقیه طبق اطلاعیه‌ی کشوری: {STATE_FA[_natst["state"]]}.' if _natst else ''))
uni_qas = [('اطلاعیه‌ی کدام دانشگاه ملاک است؟', 'اطلاعیه‌ی خودِ هر دانشگاه فقط برای همان دانشگاه است و بر اطلاعیه‌ی کشوری وزارت علوم مقدم است. دانشگاهی که اطلاعیه‌ی جداگانه ندارد، طبق اطلاعیه‌ی کشوری یا استان خودش نشان داده می‌شود.'),
           ('«امور اداری» یعنی چه؟', 'فعالیت اداری دانشگاه (کارکنان و دفترها) جدا از کلاس‌هاست. اگر برای آن اطلاعیه‌ای ثبت نشده باشد، «اطلاعیه‌ای ثبت نشده» نشان داده می‌شود که به معنای باز بودن قطعی نیست.'),
           ('دانشگاه من در فهرست نیست؛ چه کنم؟', 'وضعیت کلاس‌ها طبق اطلاعیه‌ی استان یا کشوری است. اگر دانشگاهت اطلاعیه‌ی جداگانه داده، با لینک آن در صفحه‌ی گزارش مشکل خبر بده.')]
body = f"""<h1>وضعیت دانشگاه‌ها، {FOR_LABEL}</h1>
<p class="sub">کلاس‌ها و امور اداری هر دانشگاه، فقط از اطلاعیه‌های صریح و با منبع. اطلاعیه‌ی خودِ هر دانشگاه فقط برای همان دانشگاه است.</p>
{datebar(CHECKED_LABEL, CHECKED)}
<div class="finder ufind jsonly"><label for="uq" class="flabel">دانشگاهت را پیدا کن</label><div class="search">{SICON}<input id="uq" type="search" placeholder="مثلاً آزاد، پیام نور، شریف، شیراز…" autocomplete="off" spellcheck="false" aria-describedby="uql"></div>
<p class="hint" id="uql" role="status" aria-live="polite"></p></div>
<div class="note"><b>اطلاعیه‌ی کشوری دانشگاه‌ها:</b> {(hl_span(_natst["state"], E(STATE_FA[_natst["state"]])) + "، " + E(fa_text(_natst.get("detail") or "")) + f' <a class="srcbig" href="{E(_natst["url"])}" rel="nofollow noopener" target="_blank">منبع: {E(_natst.get("outlet", ""))}</a>') if _natst else "اطلاعیه‌ای ثبت نشده"}</div>
{('<h2 id="ekhtesasi">اطلاعیه‌ی اختصاصی دارند</h2><div class="ugrid">' + ''.join(uni_card(n) for n in _own) + '</div>') if _own else ''}
<h2 id="sarasari">دانشگاه‌های سراسری (واحد در همه‌ی استان‌ها)</h2><div class="ugrid">{''.join(uni_card(n) for n in _nat)}</div>
<h2 id="ostani">دانشگاه‌های دولتی هر استان</h2>
{''.join(f'<h3 class="uph">استان {E(pv)}</h3><div class="ugrid">' + ''.join(uni_card(n) for n in ns) + '</div>' for pv, ns in sorted(_byp.items(), key=lambda kv: P.index(kv[0]) if kv[0] in P else 99))}
<p class="nores" id="unone" hidden>دانشگاهی با این اسم در فهرست نیست. وضعیت کلاس‌هایش طبق اطلاعیه‌ی استان یا کشوری است؛ استانش را در <a href="{ROOT}#jostoju">جست‌وجوی صفحه‌ی اصلی</a> پیدا کن.</p>
<h2 id="porsesh">پرسش‌های رایج</h2>{faq_html(uni_qas)}
{report_line(UNI_URL, "دانشگاه‌ها")}"""
cr = [('فردا تعطیله؟', ROOT), ('دانشگاه‌ها', UNI_URL)]
page(UNI_URL, title, desc, body, crumbs=cr, jsonld=[crumbs_ld(cr), webpage_ld(title, UNI_URL, desc), faq_ld(uni_qas)])

# --- exams page ---
exrows = ''
for pi in range(len(P)):
    e = ex_find('schools', P[pi])
    own = e and e.get('scope') == 'province'
    m = e["mode"] if e else "unannounced"
    exrows += ('\n' + f'<tr><th scope="row"><a href="{purl(pi)}#emtehanat">{E(P[pi])}</a></th><td data-label="نحوه‌ی برگزاری"><span class="chip {MODE_CLS[m]}">{MODE_FA[m]}</span></td>'
               f'<td data-label="زمان">{E(fa_text(ex_dates(e))) if own else "طبق اطلاعیه‌ی کشوری"}</td><td data-label="منبع استان">'
               + (f'<a class="srci" href="{E(e["url"])}" rel="nofollow noopener" target="_blank" aria-label="منبع: {E(e.get("outlet",""))}">{ICON_SRC}<span class="srct">منبع</span></a>' if own else '—') + '</td></tr>')
ex_qas = [
    ('امتحانات نوبت اول مدارس حضوری است یا مجازی؟', f'{MODE_FA[ex_find("schools")["mode"] if ex_find("schools") else "unannounced"]}. ' + (ex_find("schools")["detail"] if ex_find("schools") else '')),
    ('امتحانات پایان‌ترم دانشگاه‌ها کی و چطور برگزار می‌شود؟', (ex_find("universities")["detail"] if ex_find("universities") else 'هنوز اعلام نشده است.')),
    ('امتحانات هماهنگ دوازدهم برای چه کسانی است؟', (ex_find("retake12")["detail"] if ex_find("retake12") else 'هنوز اعلام نشده است.')),
]
ex_qas = [(q, fa_text(a)) for q, a in ex_qas]
title = 'امتحانات نیمسال اول ۱۴۰۵ حضوری است یا مجازی؟ | فردا تعطیله؟'
desc = f'نحوه‌ی برگزاری امتحانات نوبت اول مدارس و پایان‌ترم دانشگاه‌ها در دی و بهمن ۱۴۰۵، با زمان و منبع هر اطلاعیه. {ex_line(None)}.'
body = f'''<h1>امتحانات نیمسال اول ۱۴۰۵</h1>
<p class="sub">نحوه‌ی برگزاری امتحانات مدارس و دانشگاه‌ها، فقط از اطلاعیه‌های صریح. تا اعلام قطعی، وضعیت «اعلام نشده» می‌ماند.</p>
{datebar(EX_CHECKED, parse_ts(EX.get("checkedAt", "")))}
<h2 id="madares">مدارس</h2>
<div class="answer">{ex_card("schools")}{ex_card("retake12")}</div>
<h2 id="daneshgah">دانشگاه‌ها</h2>
<div class="answer">{ex_card("universities")}</div>
<h2 id="ostan-ha">امتحانات مدارس در هر استان</h2>
<p class="hint">استانی که اطلاعیه‌ی جداگانه ندارد، طبق اطلاعیه‌ی کشوری است.</p>
<div class="tw"><table class="list rtable"><caption class="sr-only">نحوه‌ی برگزاری امتحانات مدارس در هر استان</caption><thead><tr><th scope="col">استان</th><th scope="col">نحوه‌ی برگزاری</th><th scope="col">زمان</th><th scope="col">منبع استان</th></tr></thead><tbody>{exrows}</tbody></table></div>
<h2 id="porsesh">پرسش‌های رایج</h2>{faq_html(ex_qas)}'''
cr = [('فردا تعطیله؟', ROOT), ('امتحانات نیمسال اول', EX_URL)]
page(EX_URL, title, desc, body, crumbs=cr, jsonld=[crumbs_ld(cr), webpage_ld(title, EX_URL, desc), faq_ld(ex_qas)], fresh=False)

# --- method page ---
body = '''<h1>منابع و روش کار «فردا تعطیله؟»</h1>
<div class="card"><p>چند بار در روز (ظهر، عصر و شب) اخبار تعطیلی بررسی می‌شود و صفحه‌ها دوباره ساخته می‌شوند. اگر بررسی‌ها متوقف شود، بالای صفحه هشدار «کهنه بودن اطلاعات» نشان داده می‌شود.</p>
<p><b>منابع رسمی:</b> استانداری‌ها و فرمانداری‌ها، اداره‌کل مدیریت بحران، کارگروه مدیریت مصرف انرژی، شورای سلامت استان، آموزش و پرورش استان و وزارت آموزش و پرورش، وزارت علوم و دانشگاه‌ها، سخنگوی دولت، سازمان اداری و استخدامی.</p>
<p><b>خبرگزاری‌ها:</b> مهر، ایسنا، ایرنا، تسنیم، فارس، ایلنا، باشگاه خبرنگاران جوان، همشهری آنلاین، صداوسیما، انتخاب، فرارو و تابناک.</p>
<p><b>قواعد:</b> فقط اعلام صریح، از اطلاعیه‌های نهادهای رسمی و خبرگزاری‌های معتبر، ثبت می‌شود و «احتمال تعطیلی» یا گمانه‌زنی ثبت نمی‌شود. «غیرحضوری» (آموزش در شاد) جدا از «تعطیل» است. تصمیم مدارس به معنای تعطیلی ادارات یا دانشگاه‌ها نیست. هر وضعیت نوع منبع («اعلام رسمی» یا «گزارش خبرگزاری»)، اعلام‌کننده، متن اطلاعیه، لینک و بازه‌ی اعتبار دارد.</p>
<p><b>چهار وضعیت:</b> برای هر دسته (مدارس، دانشگاه‌ها، ادارات) در هر استان و شهرستان یکی از این‌ها نشان داده می‌شود: «تعطیل»، «غیرحضوری»، «حضوری/باز» یا «اطلاعیه‌ای ثبت نشده». «اطلاعیه‌ای ثبت نشده» به معنای باز بودن قطعی نیست.</p>
<p><b>کدام اطلاعیه ملاک است؟</b> اطلاعیه‌ی خودِ شهرستان بر اطلاعیه‌ی استان مقدم است. بین اطلاعیه‌های استانی، فهرست‌های چنداستانی و اطلاعیه‌های کشوری، تازه‌ترین اطلاعیه (بر اساس زمان انتشار) ملاک است؛ اگر هم‌زمان باشند، اطلاعیه‌ی خاص‌تر (استان، بعد فهرست چنداستانی، بعد کشوری) ملاک است.</p>
<p><b>تقسیمات کشوری:</b> ۳۱ استان، ۴۴۸ شهرستان، ۱۰۹۹ بخش، ۱۳۵۴ شهر و حدود ۹۴ هزار روستا، از داده‌ی مرکز آمار ایران. روستاها اطلاعیه‌ی جداگانه ندارند و وضعیت شهرستانشان برایشان نشان داده می‌شود.</p>
<p>اطلاعیه‌ای که بازه‌ی اعتبارش (مثلاً «تا پایان آذر») تمام شده، برای روزهای بعد تکرار نمی‌شود؛ آن روزها تا اطلاعیه‌ی تازه «اطلاعیه‌ی تازه‌ای ثبت نشده» نشان داده می‌شوند.</p>
<p><b>گزارش اشتباه:</b> اگر اطلاعیه‌ای جا افتاده یا اشتباه ثبت شده، با لینک اطلاعیه در <a href="''' + report_link(ROOT + 'ravesh/') + '''">صفحه‌ی گزارش مشکل</a> خبر بده. تصمیم نهایی با اطلاعیه‌ی رسمی استان است.</p></div>'''
cr = [('فردا تعطیله؟', ROOT), ('منابع و روش کار', ROOT + 'ravesh/')]
page(ROOT + 'ravesh/', 'منابع و روش کار | فردا تعطیله؟', 'فردا تعطیله چطور وضعیت تعطیلی مدارس و ادارات را از اطلاعیه‌های نهادهای رسمی و خبرگزاری‌های معتبر جمع می‌کند.', body, crumbs=cr, jsonld=[crumbs_ld(cr)], fresh=False)

# --- report page (/gozaresh/, 2026-12-21): form → email through FormSubmit (no server). Endpoint in config.json "report_endpoint". ---
REPORT_EP = CONF.get('report_endpoint', '')
REPORT_MAIL = CONF.get('report_mail', '')        # only used for the fallback mailto, assembled by app.js (not printed as text)
RTYPES = ['اطلاعات اشتباه یا قدیمی', 'اطلاعیه‌ی جاافتاده', 'مشکل فنی سایت', 'پیشنهاد', 'سایر']
_mu, _md = (REPORT_MAIL.split('@', 1) + [''])[:2] if REPORT_MAIL else ('', '')
body = f"""<h1>گزارش مشکل</h1>
<p class="sub">اطلاعیه‌ای جا افتاده، وضعیتی اشتباه یا قدیمی است، یا چیزی در سایت درست کار نمی‌کند؟ بنویس تا بررسی شود. اگر لینک اطلاعیه را داری، حتماً بگذار.</p>
<form class="card rform" id="rform" method="POST" action="{E(REPORT_EP)}" accept-charset="UTF-8" novalidate data-mu="{E(_mu)}" data-md="{E(_md)}">
<input type="hidden" name="_subject" value="گزارش مشکل — فردا تعطیله؟">
<input type="hidden" name="_template" value="table">
<input type="hidden" name="_captcha" value="false">
<input type="hidden" name="_next" value="{SITE}{REPORT_URL}?ok=1">
<input type="hidden" name="آمده از صفحه" id="r-from" value="">
<div class="hp" aria-hidden="true"><label for="r-hp">این خانه را خالی بگذار</label><input type="text" name="_honey" id="r-hp" tabindex="-1" autocomplete="off"></div>
<div class="fld"><label for="r-type">نوع مشکل</label>
<select id="r-type" name="نوع مشکل" required>{''.join(f'<option>{E(t)}</option>' for t in RTYPES)}</select></div>
<div class="fld"><label for="r-msg">متن <span class="req">(لازم)</span></label>
<textarea id="r-msg" name="متن" rows="6" minlength="10" maxlength="2000" required placeholder="مثلاً: آموزش و پرورش استان … برای فردا اطلاعیه‌ی غیرحضوری داده که اینجا ثبت نشده."></textarea>
<p class="fhint"><span id="r-cnt">۰</span> از ۲۰۰۰ حرف</p><p class="ferr" id="r-msg-err" hidden></p></div>
<div class="fld"><label for="r-place">صفحه یا شهر مربوط</label>
<input id="r-place" name="صفحه یا شهر" type="text" maxlength="150" autocomplete="off" placeholder="مثلاً شهرستان شیراز، استان فارس"></div>
<div class="fld"><label for="r-src">لینک منبع <span class="opt">(اختیاری)</span></label>
<input id="r-src" name="لینک منبع" type="url" inputmode="url" dir="ltr" maxlength="500" autocomplete="off" placeholder="https://…"><p class="ferr" id="r-src-err" hidden></p></div>
<div class="fld"><label for="r-contact">ایمیل یا راه تماس <span class="opt">(اختیاری)</span></label>
<input id="r-contact" name="راه تماس" type="text" dir="auto" maxlength="150" autocomplete="email" placeholder="اگر جواب می‌خواهی"></div>
<button type="submit" class="rbtn" id="r-send">ارسال گزارش</button>
<p class="fstatus" id="r-status" role="status" aria-live="polite" hidden></p>
</form>
<div class="card rdone" id="r-ok" hidden tabindex="-1"><p class="rdone-t">گزارشت رسید. ممنون!</p><p>بررسی می‌شود و اگر لازم باشد، وضعیت اصلاح می‌شود.</p><p><a href="{ROOT}">بازگشت به صفحه‌ی اصلی</a> · <a href="{REPORT_URL}" id="r-again">فرستادن گزارش دیگر</a></p></div>
<div class="card rfail" id="r-fail" hidden tabindex="-1"><p class="rfail-t">ارسال انجام نشد</p>
<p>ممکن است سرویس ارسال فرم از اینترنت تو در دسترس نباشد. متن زیر را کپی کن و با ایمیل بفرست؛ همان کار را می‌کند.</p>
<textarea id="r-copytext" rows="7" readonly dir="auto"></textarea>
<div class="rfail-b"><button type="button" class="rbtn" id="r-copy">کپی متن</button><a class="rbtn ghost" id="r-mail" href="#">فرستادن با ایمیل</a><button type="button" class="rbtn ghost" id="r-retry">تلاش دوباره</button></div></div>
<p class="hint">گزارش فقط برای گرداننده‌ی سایت فرستاده می‌شود و جایی منتشر نمی‌شود. راه تماس اختیاری است. وضعیت‌ها فقط با اطلاعیه‌ی صریح و منبع معتبر عوض می‌شوند. درباره‌ی سایت در <a href="{ABOUT_URL}">درباره‌ی ما</a>.</p>"""
cr = [('فردا تعطیله؟', ROOT), ('گزارش مشکل', REPORT_URL)]
page(REPORT_URL, 'گزارش مشکل | فردا تعطیله؟', 'اطلاعیه‌ی جاافتاده، وضعیت اشتباه یا مشکل سایت «فردا تعطیله؟» را گزارش بده.', body, crumbs=cr, jsonld=[crumbs_ld(cr)], fresh=False)

# --- about page (/darbare-ma/, 2026-12-21) ---
ABOUT_TEXT = [
    ('«فردا تعطیله؟» چیست؟', [
        'یک جا برای اینکه بدانی فردا مدرسه، دانشگاه و اداره‌ی شهرت تعطیل است، غیرحضوری است یا اطلاعیه‌ای برایش نیامده. وضعیت هر ۳۱ استان و ۴۴۸ شهرستان، و دانشگاه‌هایی که اطلاعیه‌ی جداگانه می‌دهند، در یک صفحه‌ی ساده جمع شده است.']),
    ('چرا ساخته شد؟', [
        'هر بار هوا آلوده می‌شود، برف می‌آید یا برق کم می‌آید، خیلی از دانش‌آموزها، دانشجوها و خانواده‌ها تا دیروقت شب بین کانال‌ها و سایت‌های خبری دنبال یک جواب ساده می‌گردند: «فردا تعطیله؟». خبرها پراکنده‌اند، بعضی مال یک شهرستان‌اند و بعضی فقط گمانه‌زنی. این سایت ساخته شد تا آن جواب، با منبعش، در چند ثانیه پیدا شود.']),
    ('اطلاعات از کجا می‌آید؟', [
        'فقط اعلام صریح ثبت می‌شود: اطلاعیه‌های نهادهای رسمی مثل استانداری، مدیریت بحران، آموزش و پرورش و وزارت علوم، و گزارش خبرگزاری‌های معتبر. «احتمال تعطیلی» و شایعه ثبت نمی‌شود.',
        'زیر هر وضعیت، منبع، اسم اعلام‌کننده و متن دقیق اطلاعیه آمده تا خودت هم بتوانی ببینی. «اطلاعیه‌ای ثبت نشده» یعنی تا آخرین بررسی اطلاعیه‌ی صریحی پیدا نشده؛ به معنای باز بودن نیست.',
        'اخبار در طول روز و شب، به‌طور مرتب بررسی می‌شود و زمان آخرین بررسی بالای هر صفحه نوشته شده است. جزئیات بیشتر در صفحه‌ی منابع و روش کار.']),
    ('مستقل', [
        '«فردا تعطیله؟» به هیچ نهاد دولتی یا سازمانی وابسته نیست و تصمیمی درباره‌ی تعطیلی نمی‌گیرد؛ فقط اطلاعیه‌ها را کنار هم می‌گذارد. تصمیم نهایی همیشه با اطلاعیه‌ی رسمی استان است.']),
    ('اپ اندروید', [
        'نسخه‌ی اندروید «فردا تعطیله؟» هم آماده شده و به‌زودی در مایکت در دسترس است؛ همین اطلاعات، با «شهر من» و اشتراک‌گذاری سریع.']),
]
_ab = ''.join(f'<section class="card about"><h2>{E(h)}</h2>' + ''.join(f'<p>{E(t)}</p>' for t in ps) + '</section>' for h, ps in ABOUT_TEXT)
body = f"""<h1>درباره‌ی ما</h1>
<p class="sub">«فردا تعطیله؟» را برای همه‌ی کسانی ساختیم که شب‌های سرد و آلوده منتظر یک خبرند.</p>
{_ab}
<section class="card about"><h2>با ما در تماس باش</h2><p>اگر اطلاعیه‌ای جا افتاده، وضعیتی اشتباه است یا پیشنهادی داری، از صفحه‌ی <a href="{report_link(ABOUT_URL)}">گزارش مشکل</a> بنویس. هر گزارش خوانده می‌شود.</p>
<p class="alinks"><a class="rbtn" href="{report_link(ABOUT_URL)}">گزارش مشکل</a><a class="rbtn ghost" href="{ROOT}ravesh/">منابع و روش کار</a></p></section>"""
cr = [('فردا تعطیله؟', ROOT), ('درباره‌ی ما', ABOUT_URL)]
page(ABOUT_URL, 'درباره‌ی ما | فردا تعطیله؟', '«فردا تعطیله؟» چیست، چرا ساخته شد و وضعیت تعطیلی مدارس، دانشگاه‌ها و ادارات را از کجا می‌آورد.', body, crumbs=cr,
     jsonld=[crumbs_ld(cr), {"@context": "https://schema.org", "@type": "AboutPage", "name": "درباره‌ی فردا تعطیله؟", "url": absu(ABOUT_URL), "inLanguage": "fa-IR", "publisher": ORG}], fresh=False)

# --- 404 ---
SITEMAP_KEEP = list(SITEMAP)
page(ROOT + '404.html', 'صفحه پیدا نشد | فردا تعطیله؟', 'صفحه پیدا نشد', f'<h1>این صفحه پیدا نشد</h1><p class="sub">شهر یا شهرستانت را جست‌وجو کن:</p>{search_box()}<p><a href="{ROOT}">بازگشت به صفحه‌ی اصلی</a></p>', extra_head='<meta name="robots" content="noindex">', fresh=False)
SITEMAP = SITEMAP_KEEP

# --- sitemap / robots / manifest ---
lm = (CHECKED or NOW).date().isoformat()
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
for u in SITEMAP:
    pr = '1.0' if u == SITE + '/' else ('0.8' if u.count('/ostan/') and u.rstrip('/').count('/') == SITE.count('/') + 2 else '0.6')
    sm += f'<url><loc>{xesc(urllib.parse.quote(u, safe=":/"))}</loc><lastmod>{lm}</lastmod><changefreq>hourly</changefreq><priority>{pr}</priority></url>\n'
sm += '</urlset>\n'
open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write(sm)
open(os.path.join(OUT, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nDisallow: {ROOT}_generator/\nSitemap: {SITE}/sitemap.xml\n')
# No service worker on purpose: the site must never show cached (possibly stale) statuses as if fresh while offline.
json.dump({"name": "فردا تعطیله؟", "short_name": "فردا تعطیله", "description": "وضعیت تعطیلی مدارس، دانشگاه‌ها و ادارات هر استان و شهرستان، با منبع هر اطلاعیه.",
           "lang": "fa", "dir": "rtl", "id": ROOT, "start_url": ROOT, "scope": ROOT, "display": "standalone",
           "background_color": "#f6f7f9", "theme_color": "#f6f7f9",
           "icons": [{"src": ROOT + "assets/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                     {"src": ROOT + "assets/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                     {"src": ROOT + "assets/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
                     {"src": ROOT + "favicon.svg", "sizes": "any", "type": "image/svg+xml"}]},
          open(os.path.join(OUT, 'manifest.webmanifest'), 'w', encoding='utf-8'), ensure_ascii=False)
if VDUP: print(f'villages: dropped {VDUP} exact duplicates')
print('pages', len(SITEMAP), 'forDate', FOR, FOR_LABEL, 'freshness', freshness(NOW)[0])
