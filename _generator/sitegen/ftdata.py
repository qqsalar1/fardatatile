"""Data layer for «فردا تعطیله؟»: Jalali dates, loading, validation, normalisation and the precedence rule.

Pure functions only (no file output), so tests can import it.

Status entry scopes (status.js, window.FT_STATUS.entries[]):
  national   one announcement for every province             (no province field)
  provinces  one announcement naming several provinces        ("provinces": [..])
  province   one province                                     ("province")
  county     one county                                       ("province", "county")
  bakhsh     note for one bakhsh, shown on its county page    ("province", "county", "bakhsh")

PRECEDENCE (which announcement decides a place + category on forDate; only entries whose
validFrom..validTo covers forDate and that have a source URL take part):
  1. A county's own announcement beats anything province-level for that county.
  2. Among province-level announcements covering the province (province, provinces, national),
     the NEWEST publishedAt wins (a newer announcement replaces an older one).
  3. Same publishedAt: the more specific scope wins (province > provinces > national).
  4. Still tied with a different state = unresolved conflict -> validation error (build fails).
  Within county scope: newest wins, a tie with a different state is a conflict.
"""
import datetime, json, os, re, subprocess, urllib.parse

TEH = datetime.timezone(datetime.timedelta(hours=3, minutes=30))
CATS = [('schools', 'مدارس'), ('universities', 'دانشگاه‌ها'), ('offices', 'ادارات')]
CAT_KEYS = [c for c, _ in CATS]
STATES = ('closed', 'remote', 'open')
SCOPES = ('national', 'provinces', 'province', 'county', 'bakhsh')
SPEC = {'national': 0, 'provinces': 1, 'province': 2, 'county': 3, 'bakhsh': 4}
REQUIRED = ('scope', 'category', 'state', 'sourceType', 'outlet', 'announcer', 'text', 'url', 'publishedAt', 'validFrom', 'validTo')
MAX_WINDOW_DAYS = 200


class DataError(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__('\n'.join(errors))


# ---------- Jalali <-> Gregorian ----------
def j2g(jy, jm, jd):
    jy += 1595
    days = -355668 + 365*jy + (jy//33)*8 + ((jy % 33)+3)//4 + jd + ((jm-1)*31 if jm < 7 else (jm-7)*30+186)
    gy = 400*(days//146097); days %= 146097
    if days > 36524:
        days -= 1; gy += 100*(days//36524); days %= 36524
        if days >= 365: days += 1
    gy += 4*(days//1461); days %= 1461
    if days > 365:
        gy += (days-1)//365; days = (days-1) % 365
    gd = days+1
    ml = [0, 31, 29 if (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 1
    while gm <= 12 and gd > ml[gm]: gd -= ml[gm]; gm += 1
    return datetime.date(gy, gm, gd)


def g2j(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + (365*gy) + ((gy2+3)//4) - ((gy2+99)//100) + ((gy2+399)//400) + gd + g_d_m[gm-1]
    jy = -1595 + 33*(days//12053); days %= 12053
    jy += 4*(days//1461); days %= 1461
    if days > 365:
        jy += (days-1)//365; days = (days-1) % 365
    jm = 1 + days//31 if days < 186 else 7 + (days-186)//30
    jd = 1 + (days % 31 if days < 186 else (days-186) % 30)
    return jy, jm, jd


def jstr(d):
    y, m, dd = g2j(d.year, d.month, d.day); return f"{y:04d}-{m:02d}-{dd:02d}"


def jparse(s):
    y, m, d = map(int, s.split('-')); return y, m, d


def jvalid(s):
    """True for a real Jalali date written YYYY-MM-DD (e.g. 1405-12-30 only in a leap year)."""
    if not isinstance(s, str) or not re.fullmatch(r'1[34]\d\d-\d\d-\d\d', s): return False
    y, m, d = jparse(s)
    if not (1 <= m <= 12 and 1 <= d <= 31): return False
    try:
        g = j2g(y, m, d)
    except (ValueError, OverflowError):
        return False
    return g2j(g.year, g.month, g.day) == (y, m, d)


def jdate(s): return j2g(*jparse(s))


def parse_ts(s):
    """'Sat 2026-12-19 2:30 PM (UTC+03:30)' or ISO -> aware datetime in Tehran, or None."""
    s = (s or '').strip()
    m = re.search(r'(\d{4})-(\d{2})-(\d{2}) (\d{1,2}):(\d{2}) (AM|PM)', s)
    if m:
        h = int(m.group(4)) % 12 + (12 if m.group(6) == 'PM' else 0)
        try:
            return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), h, int(m.group(5)), tzinfo=TEH)
        except ValueError:
            return None
    try:
        d = datetime.datetime.fromisoformat(s)
        return (d if d.tzinfo else d.replace(tzinfo=TEH)).astimezone(TEH)
    except ValueError:
        return None


def url_ok(u):
    if not isinstance(u, str) or re.search(r'\s', u): return False
    p = urllib.parse.urlparse(u)
    return p.scheme in ('http', 'https') and '.' in p.netloc and not p.netloc.startswith('.')


def nodeload(path, var):
    js = f"global.window={{}};require({json.dumps(os.path.abspath(path))});process.stdout.write(JSON.stringify(window.{var}))"
    return json.loads(subprocess.check_output(['node', '-e', js]))


# ---------- normalisation (legacy files repeated one announcement per province) ----------
def _sig(e):
    return json.dumps({k: v for k, v in e.items() if k != 'province'}, ensure_ascii=False, sort_keys=True)


def normalize(entries, provinces):
    """Collapse identical province-scope copies of one announcement into one 'provinces' (or 'national') entry.
    Returns (entries, warnings). Order of first appearance is kept."""
    groups, order = {}, []
    for e in entries:
        if e.get('scope') == 'province':
            k = _sig(e)
            if k not in groups: groups[k] = []; order.append(('g', k))
            groups[k].append(e)
        else:
            order.append(('e', e))
    out, warns = [], []
    for kind, x in order:
        if kind == 'e': out.append(x); continue
        g = groups[x]
        names = [e.get('province') for e in g]
        if len(g) == 1 or len(set(names)) != len(names):   # real duplicates are reported by validate()
            out.extend(g); continue
        base = {k: v for k, v in g[0].items() if k != 'province'}
        if set(names) == set(provinces):
            ne = dict(base, scope='national')
        else:
            ne = dict(base, scope='provinces', provinces=[p for p in provinces if p in names])
        out.append(ne)
        warns.append(f"merged {len(g)} identical province entries ({g[0].get('url')}, {g[0].get('category')}) into one '{ne['scope']}' entry; write it that way in status.js")
    return out, warns


# ---------- coverage / precedence ----------
def provinces_of(e, all_provinces):
    s = e.get('scope')
    if s == 'national': return list(all_provinces)
    if s == 'provinces': return list(e.get('provinces') or [])
    return [e.get('province')]


def pub_key(e):
    return parse_ts(e.get('publishedAt', '')) or datetime.datetime.min.replace(tzinfo=TEH)


def covers_province(e, prov):
    s = e.get('scope')
    return (s == 'national') or (s == 'provinces' and prov in (e.get('provinces') or [])) or (s == 'province' and e.get('province') == prov)


def covers_county(e, prov, county):
    return e.get('scope') == 'county' and e.get('province') == prov and e.get('county') == county


def rank(e):
    return (pub_key(e), SPEC.get(e.get('scope'), 0))


class Resolver:
    """Decides the state of (province, county, category) for one target day (forDate)."""

    def __init__(self, entries, for_date, provinces, expired_window_days=14):
        self.FOR = for_date
        self.P = provinces
        self.forg = jdate(for_date)
        src = [e for e in entries if url_ok(e.get('url'))]
        self.valid = [e for e in src if e.get('validFrom', for_date) <= for_date <= e.get('validTo', for_date)]
        self.expired = [e for e in src if e.get('validTo', for_date) < for_date and jvalid(e.get('validTo', '')) and (self.forg - jdate(e['validTo'])).days <= expired_window_days]

    def candidates(self, prov, county, cat, pool=None):
        pool = self.valid if pool is None else pool
        if county is not None:
            return [e for e in pool if e.get('category') == cat and covers_county(e, prov, county)]
        return [e for e in pool if e.get('category') == cat and covers_province(e, prov)]

    def eff(self, prov, county, cat):
        if county:
            xs = self.candidates(prov, county, cat)
            if xs: return max(xs, key=rank)
        xs = self.candidates(prov, None, cat)
        return max(xs, key=rank) if xs else None

    def expired_for(self, prov, county, cat):
        xs = []
        if county: xs = self.candidates(prov, county, cat, self.expired)
        if not xs: xs = self.candidates(prov, None, cat, self.expired)
        return max(xs, key=lambda e: e.get('validTo', ''), default=None)

    def state_of(self, prov, county, cat):
        """('closed'|'remote'|'open', entry) | ('unknown', expired entry) | ('none', None)."""
        e = self.eff(prov, county, cat)
        if e: return e['state'], e
        old = self.expired_for(prov, county, cat)
        return ('unknown', old) if old else ('none', None)

    def bakhsh_notes(self, prov, county):
        return [e for e in self.valid if e.get('scope') == 'bakhsh' and e.get('province') == prov and e.get('county') == county]


# ---------- validation ----------
def _where(i, e):
    place = e.get('province') or (f"{len(e.get('provinces') or [])} provinces" if e.get('scope') == 'provinces' else e.get('scope'))
    if e.get('county'): place += '/' + e['county']
    return f"entries[{i}] ({place}, {e.get('category')}, {e.get('url')})"


def validate_status(st, idx, now=None, strict_window=True):
    """Validate FT_STATUS against the FT_INDEX (provinces/counties/bakhsh). Returns warnings; raises DataError."""
    errs, warns = [], []
    P = idx['p']
    counties = {(idx['p'][pi], n) for n, pi in idx['c']}
    bakhsh = {(idx['c'][ci][0], idx['p'][idx['c'][ci][1]], n) for n, ci in idx['b']}
    if not isinstance(st, dict) or not isinstance(st.get('entries'), list):
        raise DataError(['status: top level must be {checkedAt, forDate, entries: [...]}'])
    fd = st.get('forDate')
    if not jvalid(fd): errs.append(f'status: forDate {fd!r} is not a valid Jalali date YYYY-MM-DD')
    ck = parse_ts(st.get('checkedAt') or st.get('updated', ''))
    if not ck: errs.append(f"status: checkedAt {st.get('checkedAt')!r} is not a time like 'Sat 2026-12-19 7:20 PM (UTC+03:30)'")
    now = now or datetime.datetime.now(TEH)
    if ck and ck > now + datetime.timedelta(minutes=15): errs.append(f'status: checkedAt {ck.isoformat()} is in the future')
    if ck and jvalid(fd) and strict_window:
        dd = (jdate(fd) - ck.date()).days
        if not (-1 <= dd <= 7): errs.append(f'status: forDate {fd} is {dd} days from checkedAt {ck.date()} (allowed -1..7)')
    if jvalid(fd) and jdate(fd) < now.date():
        warns.append(f'status: forDate {fd} is already in the past (site will show the stale warning)')
    for i, e in enumerate(st['entries']):
        w = _where(i, e)
        if not isinstance(e, dict): errs.append(f'entries[{i}]: not an object'); continue
        for k in REQUIRED:
            if not str(e.get(k, '')).strip(): errs.append(f'{w}: missing required field "{k}"')
        s = e.get('scope')
        if s not in SCOPES: errs.append(f'{w}: scope must be one of {SCOPES}'); continue
        if s == 'national' and e.get('province'): errs.append(f'{w}: a national entry must not have "province"')
        if s == 'provinces':
            ps = e.get('provinces')
            if not isinstance(ps, list) or len(ps) < 2: errs.append(f'{w}: scope "provinces" needs a list "provinces" with 2+ names')
            else:
                for p in ps:
                    if p not in P: errs.append(f'{w}: unknown province {p!r}')
                if len(set(ps)) != len(ps): errs.append(f'{w}: a province is listed twice in "provinces"')
                if set(ps) == set(P): errs.append(f'{w}: lists all 31 provinces; use scope "national"')
        if s in ('province', 'county', 'bakhsh'):
            if e.get('province') not in P: errs.append(f'{w}: unknown province {e.get("province")!r}')
        if s in ('county', 'bakhsh') and (e.get('province'), e.get('county')) not in counties:
            errs.append(f'{w}: county {e.get("county")!r} is not a county of {e.get("province")!r} in FT_INDEX')
        if s == 'bakhsh' and (e.get('county'), e.get('province'), e.get('bakhsh')) not in bakhsh:
            warns.append(f'{w}: bakhsh {e.get("bakhsh")!r} not found in FT_INDEX for that county')
        if e.get('category') not in CAT_KEYS: errs.append(f'{w}: category must be one of {CAT_KEYS}')
        if e.get('state') not in STATES: errs.append(f'{w}: state must be one of {STATES}')
        if e.get('sourceType') not in ('official', 'news'): errs.append(f'{w}: sourceType must be official or news')
        if not url_ok(e.get('url')): errs.append(f'{w}: url is not a valid http(s) URL')
        if e.get('publishedAt') and not parse_ts(e['publishedAt']): errs.append(f'{w}: publishedAt {e["publishedAt"]!r} is not a valid date/time')
        elif ck and parse_ts(e.get('publishedAt')) and parse_ts(e['publishedAt']) > ck + datetime.timedelta(hours=1):
            errs.append(f'{w}: publishedAt is after checkedAt')
        vf, vt = e.get('validFrom'), e.get('validTo')
        if not jvalid(vf): errs.append(f'{w}: validFrom {vf!r} is not a valid Jalali date')
        if not jvalid(vt): errs.append(f'{w}: validTo {vt!r} is not a valid Jalali date')
        if jvalid(vf) and jvalid(vt):
            n = (jdate(vt) - jdate(vf)).days
            if n < 0: errs.append(f'{w}: validTo is before validFrom')
            elif n > MAX_WINDOW_DAYS: errs.append(f'{w}: validity window of {n} days is not plausible (max {MAX_WINDOW_DAYS})')
    if errs: raise DataError(errs)
    # duplicates: the same announcement (url + category) twice for one place
    seen = {}
    for i, e in enumerate(st['entries']):
        keys = [('c', e['province'], e.get('county'))] if e['scope'] in ('county', 'bakhsh') else [('p', p, None) for p in provinces_of(e, P)]
        if e['scope'] == 'bakhsh': keys = [('b', e['province'], e.get('county'), e.get('bakhsh'))]
        for k in keys:
            kk = (k, e['url'], e['category'])
            if kk in seen: errs.append(f'{_where(i, e)}: duplicate of entries[{seen[kk]}] (same source and category for {k[1]}{"/" + k[2] if k[2] else ""})')
            else: seen[kk] = i
    # unresolved conflicts on forDate
    if jvalid(fd):
        R = Resolver(st['entries'], fd, P)
        def check(xs, label):
            if len(xs) < 2: return
            top = max(rank(x) for x in xs)
            best = [x for x in xs if rank(x) == top]
            if len({x['state'] for x in best}) > 1:
                errs.append(f'conflict for {label}: ' + ' vs '.join(f"{x['state']} ({x['url']})" for x in best) + ' have the same publishedAt and scope; fix publishedAt or drop one')
        for p in P:
            for c in CAT_KEYS: check(R.candidates(p, None, c), f'{p} / {c}')
        for (p, cn) in counties:
            for c in CAT_KEYS: check(R.candidates(p, cn, c), f'{p}/{cn} / {c}')
    if errs: raise DataError(errs)
    return warns


EX_LEVELS = ('schools', 'retake12', 'universities')
EX_MODES = ('inperson', 'online', 'mixed', 'unannounced')


def validate_exams(ex, provinces):
    errs = []
    if not isinstance(ex, dict) or not isinstance(ex.get('entries'), list): raise DataError(['exams: need {checkedAt, entries: []}'])
    if not parse_ts(ex.get('checkedAt', '')): errs.append(f"exams: checkedAt {ex.get('checkedAt')!r} invalid")
    seen = set()
    for i, e in enumerate(ex['entries']):
        w = f"exams.entries[{i}] ({e.get('scope')}, {e.get('province', '')}, {e.get('level')})"
        if e.get('scope') not in ('national', 'province'): errs.append(f'{w}: scope must be national|province')
        if e.get('scope') == 'province' and e.get('province') not in provinces: errs.append(f'{w}: unknown province')
        if e.get('level') not in EX_LEVELS: errs.append(f'{w}: level must be one of {EX_LEVELS}')
        if e.get('mode') not in EX_MODES: errs.append(f'{w}: mode must be one of {EX_MODES}')
        for k in ('announcer', 'outlet', 'text', 'url'):
            if not str(e.get(k, '')).strip(): errs.append(f'{w}: missing "{k}"')
        if not url_ok(e.get('url')): errs.append(f'{w}: invalid url')
        for l in e.get('links', []) or []:
            if not url_ok(l.get('url')): errs.append(f'{w}: invalid url in links')
        for k in ('from', 'to'):
            if e.get(k) and not jvalid(e[k]): errs.append(f'{w}: {k} {e[k]!r} is not a valid Jalali date')
        if e.get('from') and e.get('to') and jvalid(e['from']) and jvalid(e['to']) and e['to'] < e['from']: errs.append(f'{w}: to is before from')
        p = e.get('publishedAt', '')
        if p and not (parse_ts(p) or re.fullmatch(r'\d{4}-\d{2}-\d{2}', p)): errs.append(f'{w}: publishedAt invalid')
        k = (e.get('scope'), e.get('province'), e.get('level'))
        if k in seen: errs.append(f'{w}: two entries for the same scope/province/level')
        seen.add(k)
    if errs: raise DataError(errs)


def validate_emitted(js, idx):
    """Check the data/status.json the build wrote (schema 2)."""
    errs = []
    if js.get('schema') != 2: errs.append('status.json: schema must be 2')
    if not jvalid(js.get('forDate')): errs.append('status.json: bad forDate')
    if not parse_ts(js.get('checkedAt', '')): errs.append('status.json: bad checkedAt')
    if errs: raise DataError(errs)
    st = {'checkedAt': js['checkedAt'], 'forDate': js['forDate'], 'entries': js['entries']}
    return validate_status(st, idx, strict_window=False)
