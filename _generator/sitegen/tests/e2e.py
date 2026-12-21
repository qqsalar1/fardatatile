#!/usr/bin/env python3
"""Browser smoke/E2E tests (Playwright, Chromium).
  python3 e2e.py SITE_DIR [--shots DIR]      serve SITE_DIR on a local server and run everything (incl. broken-data + stale tests)
  python3 e2e.py --url https://fardatatile.ir [--shots DIR]   read-only smoke tests against a live site
Exit code 1 when any check fails. Prints one line per check."""
import datetime, functools, http.server, io, json, os, re, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright

args = sys.argv[1:]
SHOTS = args[args.index('--shots') + 1] if '--shots' in args else None
LIVE = args[args.index('--url') + 1].rstrip('/') if '--url' in args else None
SITE_DIR = None if LIVE else args[0]
if SHOTS: os.makedirs(SHOTS, exist_ok=True)
RESULTS = []


def check(name, ok, info=''):
    RESULTS.append((name, bool(ok), info))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info else ''), flush=True)


# ---------- local server (GitHub Pages-like: /404.html for missing paths) ----------
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_error(self, code, message=None, explain=None):
        if code == 404 and os.path.exists(os.path.join(self.directory, '404.html')):
            b = open(os.path.join(self.directory, '404.html'), 'rb').read()
            self.send_response(404); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else:
            super().send_error(code, message, explain)


if LIVE:
    BASE = LIVE
else:
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=os.path.abspath(SITE_DIR)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = f'http://127.0.0.1:{srv.server_address[1]}'
st_json = None


def u(path): return BASE + urllib.parse.quote(path, safe='/#?=&')


ERRORS = []


def new_page(ctx, label):
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.on('console', lambda m: ERRORS.append((label, m.text)) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: ERRORS.append((label, 'pageerror: ' + str(e))))
    # third-party beacon is not part of what we test (and the sandbox may have no route to it)
    pg.route(re.compile(r'https://static\.cloudflareinsights\.com/.*'), lambda r: r.fulfill(status=200, body='', content_type='text/javascript'))
    return pg


def lum(c):
    def ch(v):
        v /= 255.0; return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)


def parse_rgb(s):
    m = re.findall(r'[\d.]+', s); return tuple(int(float(x)) for x in m[:3])


def text_contrast(pg, box_sel, text_sel):
    """Approximate WCAG contrast: text colour vs the dominant (background) pixel colour of the rendered box."""
    from PIL import Image
    box = pg.locator(box_sel).first
    if not box.count() or not box.is_visible(): return None
    img = Image.open(io.BytesIO(box.screenshot())).convert('RGB')
    w, h = img.size
    # sample the box, excluding a 4px rim; the most common colour is the effective background
    px = img.crop((4, 4, max(5, w - 4), max(5, h - 4))).getcolors(w * h)
    bg = max(px)[1]
    fg = parse_rgb(pg.locator(text_sel).first.evaluate('e=>getComputedStyle(e).color'))
    return round(contrast(fg, bg), 2)


def shot(pg, name, full=False):
    if SHOTS: pg.screenshot(path=os.path.join(SHOTS, name + '.png'), full_page=full)


with sync_playwright() as p:
    _px = next((os.environ[k] for k in ('HTTPS_PROXY', 'https_proxy', 'ALL_PROXY', 'all_proxy', 'HTTP_PROXY', 'http_proxy') if os.environ.get(k)), '')
    if LIVE: print('proxy:', 'yes' if _px else 'no', 'with auth' if _px and urllib.parse.urlparse(_px).username else '')
    if LIVE and _px:   # sandboxes that reach the internet only through a proxy
        _u = urllib.parse.urlparse(_px)
        _pk = {'server': f'{_u.scheme}://{_u.hostname}:{_u.port}'}
        if _u.username: _pk.update(username=urllib.parse.unquote(_u.username), password=urllib.parse.unquote(_u.password or ''))
        br = p.chromium.launch(proxy=_pk)
    else:
        br = p.chromium.launch()

    def ctx_for(w=393, h=852, scheme='light', mobile=True, ua=None, perms=None):
        kw = dict(viewport={'width': w, 'height': h}, color_scheme=scheme, locale='fa-IR', timezone_id='Asia/Tehran', ignore_https_errors=bool(LIVE and _px))
        if mobile: kw.update(is_mobile=True, has_touch=True, device_scale_factor=2)
        if ua: kw['user_agent'] = ua
        c = br.new_context(**kw)
        if perms: c.grant_permissions(perms, origin=BASE)
        return c

    # ===== 1. home: search, keyboard, mouse, «شهر من» =====
    c = ctx_for(1280, 900, mobile=False)
    pg = new_page(c, 'home')
    r = pg.goto(u('/'))
    check('home loads 200', r.status == 200, str(r.status))
    q = pg.locator('#q')
    check('search is a combobox', q.get_attribute('role') == 'combobox' and q.get_attribute('aria-controls') == 'qr' and q.get_attribute('aria-expanded') == 'false')
    q.fill('شیراز'); pg.wait_for_selector('#qr.show [role=option]')
    n1 = pg.locator('#qr [role=option]').count(); first = pg.locator('#qr [role=option]').first.inner_text()
    check('search «شیراز» returns results', n1 > 0 and 'شیراز' in first, f'{n1} results, first: {first.splitlines()[0]}')
    check('aria-expanded true when open', q.get_attribute('aria-expanded') == 'true')
    pg.wait_for_timeout(200)
    live = pg.locator('#ql').inner_text()
    check('live region announces count', 'نتیجه' in live, live)
    q.fill(''); q.fill('شيراز'); pg.wait_for_selector('#qr.show [role=option]')
    check('Arabic-letter «شيراز» matches', 'شیراز' in pg.locator('#qr [role=option]').first.inner_text())
    q.fill('قلعه‌نامعلومزز'); pg.wait_for_selector('#qm:not([hidden])')
    check('no-result message shown', 'پیدا نشد' in pg.locator('#qm').inner_text() and q.get_attribute('aria-expanded') == 'false')
    # keyboard
    q.fill('شیراز'); pg.wait_for_selector('#qr.show [role=option]')
    q.press('ArrowDown'); q.press('ArrowDown')
    ad = q.get_attribute('aria-activedescendant')
    act = pg.locator('#qr [role=option].act')
    bg_act = act.evaluate('e=>getComputedStyle(e).backgroundColor') if act.count() else ''
    bg_other = pg.locator('#qr [role=option]:not(.act)').first.evaluate('e=>getComputedStyle(e).backgroundColor')
    check('ArrowDown moves aria-activedescendant to 2nd option', ad == 'qo1' and act.get_attribute('aria-selected') == 'true', ad)
    check('active option visibly highlighted', bg_act and bg_act != bg_other, f'{bg_act} vs {bg_other}')
    shot(pg, 'search-keyboard-desktop')
    q.press('ArrowUp'); check('ArrowUp moves back', q.get_attribute('aria-activedescendant') == 'qo0')
    q.press('Escape'); check('Escape closes list', q.get_attribute('aria-expanded') == 'false' and not pg.locator('#qr.show').count())
    q.press('ArrowDown'); q.press('Enter')
    pg.wait_for_selector('#qcard:not([hidden]) .qhead')
    check('Enter selects option → status card', 'شیراز' in pg.locator('#qcard').inner_text())
    check('card shows 3 categories incl. ادارات', pg.locator('#qcard .qsec').first.locator('.qrow').count() == 3 and 'ادارات' in pg.locator('#qcard').inner_text())
    # mouse
    q.fill('مرودشت'); pg.wait_for_selector('#qr.show [role=option]')
    pg.locator('#qr [role=option]').first.click()
    pg.wait_for_function("document.querySelector('#qcard .qhead b') && document.querySelector('#qcard .qhead b').textContent.indexOf('مرودشت')>=0")
    check('mouse click selects option', True)
    # «شهر من»
    pg.locator('#qcard .savebtn').click()
    pg.wait_for_selector('#mycity:not([hidden]) .mytag')
    check('save «شهر من»', 'مرودشت' in pg.locator('#mycity').inner_text())
    pg.reload(); pg.wait_for_selector('#mycity:not([hidden]) .mytag')
    check('«شهر من» persists after reload', 'مرودشت' in pg.locator('#mycity').inner_text())
    pg.locator('#mycity [data-act=del]').click()
    check('delete «شهر من»', pg.locator('#mycity').is_hidden())
    pg.reload(); pg.wait_for_timeout(500)
    check('deletion persists after reload', pg.locator('#mycity').is_hidden())
    check('no javascript: links', pg.locator('a[href^="javascript:"]').count() == 0)
    c.close()

    # ===== 2. pages =====
    c = ctx_for(1280, 900, mobile=False)
    pg = new_page(c, 'pages')
    for path, must in [('/ostan/فارس/', 'شهرستان‌های استان فارس'), ('/ostan/فارس/شیراز/', 'شیراز'), ('/ostan/قم/', 'استان قم'),
                       ('/emtehanat/', 'امتحانات نیمسال اول'), ('/ravesh/', 'روش کار')]:
        r = pg.goto(u(path))
        ok = r.status == 200 and must in ' '.join(pg.locator('h1, h2').all_inner_texts())
        check(f'page {path} 200 + content', ok, str(r.status))
        if path.startswith('/ostan/') and path.count('/') == 3:
            cells = pg.locator('.answer').first.locator('.stat .cat').all_inner_texts()
            check(f'{path}: cards for مدارس/دانشگاه‌ها/ادارات', cells == ['مدارس', 'دانشگاه‌ها', 'ادارات'], str(cells))
            rows = pg.locator('table.rtable tbody tr')
            check(f'{path}: county table has 3 categories per row', rows.count() > 0 and rows.first.locator('td').count() == 3)
    r = pg.goto(u('/ostan/فارس/شیراز/'))
    check('county page: 3 state cards', pg.locator('.answer .stat').count() == 3)
    r = pg.goto(u('/no-such-page/'))
    check('404 page served with status 404', r.status == 404 and 'پیدا نشد' in pg.locator('h1').inner_text(), str(r.status))
    q = pg.locator('#q'); q.fill('شیراز'); pg.wait_for_selector('#qr.show [role=option]')
    check('404 page search works', pg.locator('#qr [role=option]').count() > 0)
    # villages (Fars)
    pg.goto(u('/ostan/فارس/'))
    vq = pg.locator('#vq'); vq.click(); vq.fill('حسین آباد'); pg.wait_for_selector('#vqr.show [role=option]')
    opts = pg.locator('#vqr [role=option]').all_inner_texts()
    check('village «حسین آباد»: no exact duplicates', len(opts) == len(set(opts)) and len(opts) > 0, f'{len(opts)} results')
    check('village result says county status applies', 'شهرستان' in opts[0] and 'ملاک' in opts[0], opts[0].replace('\n', ' | '))
    vq.fill('قلات'); pg.wait_for_selector('#vqr.show [role=option]')
    check('village «قلات» returns results', pg.locator('#vqr [role=option]').count() > 0, str(pg.locator('#vqr [role=option]').count()))
    vq.fill('قلاتززز'); pg.wait_for_selector('#vqm:not([hidden])')
    check('village no-result message', 'پیدا نشد' in pg.locator('#vqm').inner_text())
    vq.fill('قلات'); pg.wait_for_selector('#vqr.show [role=option]'); vq.press('ArrowDown'); vq.press('Enter'); pg.wait_for_load_state()
    check('village Enter → county page', '/ostan/' in pg.url and pg.url.count('/') >= 6, urllib.parse.unquote(pg.url))
    c.close()

    # ===== 3. layouts: widths × schemes, overflow, ago line, anchors, glass contrast, reduced transparency, high contrast =====
    for w in (360, 393, 1280):
        for scheme in ('light', 'dark'):
            c = ctx_for(w, 860 if w < 1000 else 900, scheme, mobile=w < 1000)
            pg = new_page(c, f'layout-{w}-{scheme}')
            for path in ('/', '/ostan/فارس/', '/ostan/فارس/شیراز/', '/emtehanat/', '/daneshgah/', '/ostan/تهران/', '/gozaresh/', '/darbare-ma/'):
                pg.goto(u(path)); pg.wait_for_timeout(150)
                ov = pg.evaluate('document.scrollingElement.scrollWidth - window.innerWidth')
                inner = pg.evaluate("[...document.querySelectorAll('.tw')].map(e=>e.scrollWidth-e.clientWidth).reduce((a,b)=>Math.max(a,b),0)")
                check(f'{w}/{scheme} {path}: no horizontal overflow', ov <= 0 and inner <= 1, f'page {ov}px, table {inner}px')
            pg.goto(u('/'))
            lines = pg.locator('.datebar .ago').first.evaluate('e=>e.getClientRects().length')
            check(f'{w}/{scheme}: «(… پیش)» stays on one line', lines == 1)
            if w in (360, 1280) and scheme == 'light':
                pg.goto(u('/#ostan-ha')); pg.wait_for_timeout(400)
                hb = pg.locator('header.top .wrap').bounding_box(); tb = pg.locator('#ostan-ha').bounding_box()
                check(f'{w}: /#ostan-ha heading not hidden under sticky header', tb['y'] >= hb['y'] + hb['height'] - 1, f"heading y={tb['y']:.0f}, header bottom={hb['y'] + hb['height']:.0f}")
            if w < 1000:
                pg.goto(u('/')); pg.mouse.wheel(0, 900); pg.wait_for_timeout(300)
                cr = text_contrast(pg, 'header.top .wrap', 'header.top nav a')
                check(f'{w}/{scheme}: header text contrast ≥ 4.5', cr and cr >= 4.5, str(cr))
                pg.evaluate('window.scrollTo(0,0)')
                pg.locator('#q').fill('شیراز'); pg.wait_for_selector('#qr.show [role=option]')
                cr = text_contrast(pg, '#qr', '#qr [role=option]:not(.act) small')
                check(f'{w}/{scheme}: results list secondary text contrast ≥ 4.5', cr and cr >= 4.5, str(cr))
                pg.locator('#q').press('ArrowDown')
                cr = text_contrast(pg, '#qr [role=option].act', '#qr [role=option].act .on')
                check(f'{w}/{scheme}: active option contrast ≥ 4.5', cr and cr >= 4.5, str(cr))
                if w == 360 and scheme == 'dark': shot(pg, 'search-keyboard-mobile-dark')
                pg.locator('#q').press('Enter'); pg.wait_for_selector('#qcard:not([hidden]) .qhead')
                pg.locator('#qcard .savebtn').click(); pg.wait_for_selector('#mycity:not([hidden]) .mytag')
                cr = text_contrast(pg, '#mycity', '#mycity .qfor')
                check(f'{w}/{scheme}: «شهر من» card muted text contrast ≥ 4.5', cr and cr >= 4.5, str(cr))
                pg.wait_for_timeout(3200)
                if w == 360: shot(pg, f'home-mobile-{scheme}')
                pg.locator('#mycity [data-act=del]').click()
                pg.goto(u('/ostan/فارس/'))
                pg.locator('#vq').fill('قلات'); pg.wait_for_selector('#vqr.show [role=option]')
                cr = text_contrast(pg, '#vqr', '#vqr [role=option]:not(.act) small')
                check(f'{w}/{scheme}: village list text contrast ≥ 4.5', cr and cr >= 4.5, str(cr))
                if w == 360:
                    pg.locator('#vq').fill('')
                    pg.locator('#shahrestan-ha').scroll_into_view_if_needed(); pg.evaluate("document.querySelector('#shahrestan-ha').scrollIntoView()"); pg.wait_for_timeout(300)
                    shot(pg, f'province-table-mobile-{scheme}')
                    sz = pg.locator('table.rtable .srci').first.bounding_box()
                    check(f'{w}/{scheme}: source link touch target ≥ 44px', sz['width'] >= 43.5 and sz['height'] >= 43.5, f"{sz['width']:.0f}x{sz['height']:.0f}")
            c.close()
    # reduced transparency + more contrast (CDP media emulation)
    for feat, val in (('prefers-reduced-transparency', 'reduce'), ('prefers-contrast', 'more')):
        for scheme in ('light', 'dark'):
            c = ctx_for(360, 800, scheme); pg = new_page(c, feat)
            cdp = c.new_cdp_session(pg)
            cdp.send('Emulation.setEmulatedMedia', {'features': [{'name': feat, 'value': val}, {'name': 'prefers-color-scheme', 'value': scheme}]})
            pg.goto(u('/'))
            active = pg.evaluate(f"matchMedia('({feat}: {val})').matches")
            bf = pg.locator('header.top .wrap').evaluate('e=>getComputedStyle(e).backdropFilter')
            bgc = pg.locator('header.top .wrap').evaluate('e=>getComputedStyle(e).backgroundColor')
            check(f'{feat}:{val} {scheme}: emulated + solid header', active and bf in ('none', '') and not bgc.startswith('rgba'), f'{active} {bf} {bgc}')
            shot(pg, f'{feat}-{scheme}')
            c.close()

    # ===== 4. broken data → error + retry (local only) =====
    if not LIVE:
        c = ctx_for(393, 852); pg = new_page(c, 'broken')
        pg.goto(u('/'))
        pg.route('**/data/geo.json*', lambda r: r.fulfill(status=500, body='oops'))
        pg.locator('#q').fill('شیراز'); pg.wait_for_selector('#qm:not([hidden]) .retry')
        check('geo.json 500 → Persian error + «تلاش دوباره»', 'بارگیری نشد' in pg.locator('#qm').inner_text() and pg.locator('#qm .retry').inner_text() == 'تلاش دوباره')
        pg.unroute('**/data/geo.json*')
        pg.route('**/data/geo.json*', lambda r: r.fulfill(status=200, body='{not json', content_type='application/json'))
        pg.locator('#qm .retry').click(); pg.wait_for_selector('#qm:not([hidden]) .retry')
        check('geo.json malformed → error again', 'بارگیری نشد' in pg.locator('#qm').inner_text())
        pg.unroute('**/data/geo.json*')
        pg.locator('#qm .retry').click(); pg.wait_for_selector('#qr.show [role=option]')
        check('retry after geo.json recovers → results', pg.locator('#qr [role=option]').count() > 0)
        pg.route('**/data/st.json*', lambda r: r.abort())
        pg.locator('#q').press('ArrowDown'); pg.locator('#q').press('Enter')
        pg.wait_for_selector('#qcard:not([hidden]) [data-card-retry]')
        check('st.json network error → card error + retry', 'بارگیری نشد' in pg.locator('#qcard').inner_text())
        shot(pg, 'broken-st-json-mobile')
        pg.unroute('**/data/st.json*')
        pg.locator('#qcard [data-card-retry]').click(); pg.wait_for_selector('#qcard .qhead b')
        check('retry after st.json recovers → status card', pg.locator('#qcard .qrow').count() >= 3)
        pg.goto(u('/ostan/فارس/'))
        pg.route('**/data/v/p16.js*', lambda r: r.fulfill(status=404, body='nope'))
        pg.locator('#vq').fill('قلات'); pg.wait_for_selector('#vqm:not([hidden]) .retry')
        check('village chunk 404 → error + retry', 'روستاهای این استان بارگیری نشد' in pg.locator('#vqm').inner_text())
        pg.unroute('**/data/v/p16.js*')
        pg.route('**/data/v/p16.js*', lambda r: r.fulfill(status=200, body='/* empty */', content_type='text/javascript'))
        pg.locator('#vqm .retry').click(); pg.wait_for_selector('#vqm:not([hidden]) .retry')
        check('village chunk with no data → error (not silent)', 'بارگیری نشد' in pg.locator('#vqm').inner_text())
        pg.unroute('**/data/v/p16.js*')
        pg.locator('#vqm .retry').click(); pg.wait_for_selector('#vqr.show [role=option]')
        check('retry after village chunk recovers', pg.locator('#vqr [role=option]').count() > 0)
        # «شهر من» with st.json down on page load
        pg.goto(u('/')); pg.evaluate("localStorage.setItem('ft_my', JSON.stringify({t:'c',i:5,n:'تست'}))")
        pg.route('**/data/st.json*', lambda r: r.fulfill(status=503, body=''))
        pg.reload(); pg.wait_for_selector('#mycity:not([hidden]) [data-card-retry]')
        check('«شهر من» load error → message + retry', 'بارگیری نشد' in pg.locator('#mycity').inner_text())
        pg.unroute('**/data/st.json*'); pg.locator('#mycity [data-card-retry]').click(); pg.wait_for_selector('#mycity .qrow')
        check('«شهر من» retry recovers', True)
        pg.evaluate("localStorage.removeItem('ft_my')")
        unh = [e for l, e in ERRORS if l == 'broken' and ('Uncaught' in e or 'pageerror' in e)]
        check('no unhandled rejections/page errors while data is broken', not unh, '; '.join(unh)[:200])
        c.close()

    # ===== 5. freshness: fresh / aging / stale (simulated clock) =====
    c = ctx_for(393, 852); pg = new_page(c, 'fresh')
    pg.goto(u('/'))
    fr = pg.locator('#fresh')
    checked = datetime.datetime.fromisoformat(fr.get_attribute('data-checked'))
    forg = fr.get_attribute('data-forg')
    c.close()
    cases = [('fresh', checked + datetime.timedelta(hours=1)), ('aging', checked + datetime.timedelta(hours=14, minutes=30)),
             ('stale', datetime.datetime.fromisoformat(forg + 'T10:00:00+03:30') + datetime.timedelta(days=1))]
    for want, when in cases:
        if want == 'aging' and when.date().isoformat() > forg:   # aging time already past the target day → would be stale
            when = datetime.datetime.fromisoformat(forg + 'T20:00:00+03:30')
            if (when - checked).total_seconds() / 3600 <= 14: check('aging case reachable', False, 'checkedAt too close to the end of forDate'); continue
        for path in ('/', '/ostan/فارس/'):
            c = ctx_for(360, 800, 'dark'); pg = new_page(c, 'fresh-' + want)
            pg.clock.install(time=when)
            pg.goto(u(path)); pg.wait_for_timeout(200)
            lvl = pg.locator('#fresh').get_attribute('data-level')
            vis = pg.locator('#fresh').is_visible()
            txt = pg.locator('#fresh').inner_text() if vis else ''
            ok = lvl == want and (vis == (want != 'fresh'))
            if want == 'stale': tt = pg.title().replace('فردا تعطیله', ''); ok = ok and 'گذشته' in txt and 'فردا' not in tt and 'امروز' not in tt
            check(f'freshness {want} at {when.isoformat(timespec="minutes")} on {path}', ok, f'level={lvl} visible={vis} title={pg.title()[:60]}')
            if path == '/':   # regression 2026-12-20: the day-word fix turned the site name into «امروز تعطیله؟» / «تعطیله؟»
                check(f'{want}: site name in <title> untouched', pg.title().startswith('فردا تعطیله؟'), pg.title()[:40])
            nd = pg.locator('#pasfarda-h, #pasfarda > b .rel').first
            if nd.count():   # «پس‌فردا» block: its day word follows the reading day too (فردا on the target day, امروز the day after)
                g = nd.get_attribute('data-g') if nd.get_attribute('data-g') else nd.locator('.rel').first.get_attribute('data-g')
                dd = (datetime.date.fromisoformat(g) - when.date()).days
                exp = {0: 'امروز', 1: 'فردا', 2: 'پس‌فردا'}.get(dd, '')
                t = nd.inner_text().strip()
                check(f'{want}: next-day block says «{exp or "no day word"}» on {path}', t.startswith(exp) if exp else not re.match(r'(امروز|فردا|پس‌فردا)', t), t[:40])
            if want != 'fresh' and path == '/':
                shot(pg, f'stale-warning-{want}-mobile')
            if want == 'stale' and path == '/':
                check('stale: home summary label not «فردا/امروز»', 'گذشته' in pg.locator('.rellabel').inner_text(), pg.locator('.rellabel').inner_text())
            c.close()

    # ===== 5b. red states + «خبر فوری» (2026-12-20) =====
    def is_red(rgb): return rgb[0] >= 150 and rgb[1] <= 120 and rgb[2] <= 120
    for scheme in ('light', 'dark'):
        c = ctx_for(390, 844, scheme); pg = new_page(c, 'red-' + scheme)
        pg.goto(u('/'))
        sj = pg.evaluate("fetch('/data/status.json',{cache:'no-store'}).then(r=>r.json())")
        nxt_g = pg.locator('#fresh').get_attribute('data-forg')
        rc = pg.locator('.chip.remote').first
        if rc.count():
            fg = parse_rgb(rc.evaluate('e=>getComputedStyle(e).color')); bd = parse_rgb(rc.evaluate('e=>getComputedStyle(e).borderTopColor'))
            check(f'{scheme}: «غیرحضوری» chip is red', is_red(fg) and is_red(bd), f'color={fg} border={bd}')
        cc = pg.locator('.chip.closed').first
        if cc.count():
            bg = parse_rgb(cc.evaluate('e=>getComputedStyle(e).backgroundColor')); fg = parse_rgb(cc.evaluate('e=>getComputedStyle(e).color'))
            check(f'{scheme}: «تعطیل» chip is solid red with white text', is_red(bg) and fg == (255, 255, 255) and contrast(bg, fg) >= 4.5, f'bg={bg} fg={fg}')
        hl = pg.locator('#kholase .hl.remote, #kholase .hl.closed, #pasfarda .hl').first
        if hl.count():
            fg = parse_rgb(hl.evaluate('e=>getComputedStyle(e).color')); fw = int(hl.evaluate('e=>getComputedStyle(e).fontWeight'))
            check(f'{scheme}: summary state words red + bold', is_red(fg) and fw >= 700, f'{fg} {fw}')
        fd = sj['forDate']; up = sj.get('upcoming', [])
        stj = pg.evaluate("fetch('/data/st.json',{cache:'no-store'}).then(r=>r.json())")
        offc = [e for e in sj['entries'] if e['category'] == 'offices' and e['state'] == 'closed'] + \
               ([1] if stj.get('nx') and any(row[2][0] == 'closed' for row in stj['nx']['p']) else [])
        bk = pg.locator('.breaking:not([hidden])')
        if offc:
            ok = bk.count() > 0 and bk.first.is_visible()
            check(f'{scheme}: «خبر فوری» box shown on home (offices closed)', ok, str(bk.count()))
            if ok:
                bg = parse_rgb(bk.first.evaluate('e=>getComputedStyle(e).backgroundColor'))
                check(f'{scheme}: «خبر فوری» box is red with white text', is_red(bg) and contrast(bg, (255, 255, 255)) >= 4.5, str(bg))
                txt = bk.first.inner_text()
                check(f'{scheme}: «خبر فوری» box has label, scope and source', 'خبر فوری' in txt and 'تعطیل' in txt and bk.first.locator('a.bk-src').count() == 1, txt[:80])
                bb = bk.first.bounding_box(); h1 = pg.locator('h1').first.bounding_box()
                check(f'{scheme}: «خبر فوری» box is above the h1', bb['y'] < h1['y'])
            sw = pg.evaluate('document.documentElement.scrollWidth'); check(f'{scheme}: no horizontal overflow at 390px with the box', sw <= 391, str(sw))
            if scheme == 'light':
                shot(pg, 'breaking-home-light')
                pg.goto(u('/ostan/تهران/'))
                check('«خبر فوری» on the Tehran province page', pg.locator('.breaking:not([hidden])').count() > 0)
                pg.goto(u('/')); pg.locator('#q').fill('تهران'); pg.wait_for_selector('#qr.show [role=option]'); pg.keyboard.press('Enter')
                pg.wait_for_selector('#qcard:not([hidden]) .qrow')
                check('«خبر فوری» in the finder card', pg.locator('#qcard .breaking').count() > 0)
        c.close()
    c = ctx_for(360, 740); pg = new_page(c, 'red-360'); pg.goto(u('/'))
    sw = pg.evaluate('document.documentElement.scrollWidth'); check('no horizontal overflow at 360px (home)', sw <= 361, str(sw)); c.close()
    c = ctx_for(390, 844, ua='Mozilla/5.0 (Linux; Android 14) FardaTatileApp/1.0'); pg = new_page(c, 'red-app'); pg.goto(u('/'))
    if pg.locator('.breaking').count():
        bb = pg.locator('.breaking').first.bounding_box()
        hd = pg.locator('header.top').bounding_box()
        check('app mode: «خبر فوری» box visible below the header', pg.locator('.breaking').first.is_visible() and bb['y'] >= hd['y'] + hd['height'] - 1, f'{bb} {hd}')
    c.close()

    # ===== 6. share feedback =====
    def share_case(name, init, perms=None, expect=''):
        c = ctx_for(393, 852, perms=perms); c.add_init_script(init); pg = new_page(c, 'share-' + name)
        pg.goto(u('/ostan/فارس/')); pg.locator('.sharebtn').first.click(); pg.wait_for_timeout(600)
        st = pg.locator('.sharebtn').first.get_attribute('data-state')
        t = pg.locator('.toast').inner_text() if pg.locator('.toast').count() else ''
        extra = pg.locator('.copybox textarea').count()
        c.close(); return st, t, extra
    s = share_case('ok', 'navigator.share=()=>Promise.resolve();navigator.canShare=()=>false')
    check('share success → «انجام شد»', s[0] == 'ok' and 'انجام شد' in s[1], str(s))
    s = share_case('cancel', "navigator.share=()=>Promise.reject(new DOMException('x','AbortError'))")
    check('share cancel (AbortError) → neutral, not error', s[0] == 'cancel' and 'لغو' in s[1] and 'نشد' not in s[1], str(s))
    s = share_case('fail-copy', "navigator.share=()=>Promise.reject(new DOMException('x','NotAllowedError'))", perms=['clipboard-read', 'clipboard-write'])
    check('share error → copy-link fallback', s[0] == 'copied' and 'کپی' in s[1], str(s))
    s = share_case('nocopy', "delete Navigator.prototype.share; navigator.share=undefined; Object.defineProperty(navigator,'clipboard',{get(){return {writeText:()=>Promise.reject(new Error('denied'))}}})")
    check('no share + clipboard denied → manual copy box', s[0] == 'err' and s[2] == 1, str(s))
    # ===== 7. Android app mode =====
    c = ctx_for(393, 852, ua='Mozilla/5.0 (Linux; Android 14) FardaTatileApp/1.0'); c.add_init_script('window.__shared=[];window.FTApp={share:function(a,b,c){window.__shared.push([a,b,c])}}')
    pg = new_page(c, 'app'); pg.goto(u('/ostan/فارس/'))
    check('app mode: html.app + tab bar (5 tabs incl. دانشگاه)', pg.evaluate("document.documentElement.classList.contains('app')") and pg.locator('nav.tabbar a').count() == 5)
    pg.locator('.sharebtn').first.click()
    check('app mode: share goes through FTApp bridge', pg.evaluate('window.__shared.length') == 1)
    shot(pg, 'app-mode-province')
    pg.goto(u('/daneshgah/'))
    check('app mode: «دانشگاه» tab active on /daneshgah/', pg.locator('nav.tabbar a.on').get_attribute('data-tab') == 'uni')
    c.close()

    POLL_RE = re.compile(r'/data/status\.json\?t=')
    # ===== 8. 2026-12-21: hero search, quick chips, universities, live feed, auto-refresh, 3-day strip =====
    for scheme in ('light', 'dark'):
        c = ctx_for(390, 844, scheme); pg = new_page(c, 'new-' + scheme)
        pg.goto(u('/'))
        q = pg.locator('#q')
        fs = float(q.evaluate('e=>parseFloat(getComputedStyle(e).fontSize)')); bw = float(q.evaluate('e=>parseFloat(getComputedStyle(e).borderTopWidth)'))
        bb = q.bounding_box()
        check(f'{scheme}: hero search is big and bold (font ≥ 20px, border ≥ 2px)', fs >= 20 and bw >= 2, f'{fs}px / {bw}px')
        check(f'{scheme}: hero search visible in the first screen on mobile', bb['y'] + bb['height'] <= 844, f"bottom={bb['y'] + bb['height']:.0f}")
        check(f'{scheme}: search icon does not cover the placeholder', pg.locator('.finder.hero .sicon').count() == 1 and float(q.evaluate('e=>parseFloat(getComputedStyle(e).paddingRight)')) >= 44)
        if scheme == 'light': shot(pg, 'hero-mobile-light')
        c.close()
    c = ctx_for(390, 844); pg = new_page(c, 'new')
    pg.goto(u('/'))
    sj = pg.evaluate("fetch('/data/status.json',{cache:'no-store'}).then(r=>r.json())")
    unis = [e for e in sj['entries'] if e.get('scope') == 'university']
    q = pg.locator('#q')
    q.fill('شریف'); pg.wait_for_selector('#qr.show [role=option]')
    top = pg.locator('#qr [role=option]').all_inner_texts()[:3]
    check('search «شریف» lists دانشگاه صنعتی شریف in the top 3', any('دانشگاه صنعتی شریف' in t for t in top), ' | '.join(t.replace('\n', ' ') for t in top))
    q.fill('دانشگاه آزاد')
    try:
        pg.wait_for_function("(()=>{var o=document.querySelector('#qr.show [role=option]');return o&&o.textContent.indexOf('دانشگاه آزاد اسلامی')>=0})()", timeout=4000); ok = True
    except Exception: ok = False
    check('search «دانشگاه آزاد» → first result', ok, pg.locator('#qr [role=option]').first.inner_text()[:60] if pg.locator('#qr [role=option]').count() else 'no list')
    q.press('Enter'); pg.wait_for_selector('#qcard:not([hidden]) .qhead')
    t = pg.locator('#qcard').inner_text()
    check('university card shows کلاس‌ها + امور اداری', 'کلاس‌ها' in t and 'امور اداری' in t and pg.locator('#qcard .qrow').count() == 2, t[:80].replace('\n', ' '))
    az = [e for e in unis if e['university'] == 'دانشگاه آزاد اسلامی' and e['category'] == 'universities']
    if az:
        lab = {'closed': 'تعطیل', 'remote': 'غیرحضوری', 'open': 'حضوری/باز'}[az[0]['state']]
        check('Azad card uses its own announcement (not the national one)', lab in pg.locator('#qcard .qrow').first.inner_text() and 'اختصاصی' in t)
    shot(pg, 'search-university-mobile')
    pg.locator('.qchip[data-pi]').filter(has_text='فارس').first.click()
    pg.wait_for_function("document.querySelector('#qcard .qhead b') && document.querySelector('#qcard .qhead b').textContent.indexOf('فارس')>=0")
    check('quick chip «فارس» opens the province card in place', '/ostan/' not in pg.url)
    pg.locator('#qcard .savebtn').click(); pg.wait_for_selector('#mycity:not([hidden]) .mytag')
    check('saved city → «شهر من» chip at the start of the quick chips', pg.locator('#qchips .qchip.my').count() == 1 and 'فارس' in pg.locator('#qchips .qchip.my').inner_text())
    pg.wait_for_selector('#mycity .dstrip')
    cols = pg.locator('#mycity .dstrip .dcol').count()
    check('«شهر من» shows the 3-day strip', 1 <= cols <= 3 and pg.locator('#mycity .dstrip .dc').count() == cols * 3, str(cols))
    pg.locator('#mycity [data-act=del]').click()
    check('deleting «شهر من» removes its chip', pg.locator('#qchips .qchip.my').count() == 0)
    fi = pg.locator('#taze .fi')
    check('live feed «تازه‌ترین اطلاعیه‌ها» has items with «… پیش»', fi.count() > 0 and 'پیش' in fi.first.inner_text() and fi.first.locator('.chip').count() == 1, str(fi.count()))
    # auto-refresh: same announcements + newer check → «آخرین بررسی» updates; changed announcements → toast
    newer = dict(sj, checkedAt=(datetime.datetime.fromisoformat(sj['checkedAt']) + datetime.timedelta(minutes=30)).isoformat())
    pg.route(POLL_RE, lambda r: r.fulfill(status=200, body=json.dumps(newer), content_type='application/json'))
    pg.evaluate('window.__ftPoll && window.__ftPoll()'); pg.wait_for_timeout(700)
    check('auto-refresh: newer check time updates the date pill, no toast', pg.locator('.toast-new').count() == 0 and pg.locator('.datebar time.ago').first.get_attribute('datetime') == newer['checkedAt'])
    pg.unroute(POLL_RE)
    changed = dict(newer, sig='00000000')
    pg.route(POLL_RE, lambda r: r.fulfill(status=200, body=json.dumps(changed), content_type='application/json'))
    pg.evaluate('window.__ftPoll && window.__ftPoll()'); pg.wait_for_selector('.toast-new', timeout=3000)
    check('auto-refresh: new announcement → toast «اطلاعیه‌ی تازه آمد» + button', 'اطلاعیه‌ی تازه' in pg.locator('.toast-new').inner_text() and pg.locator('.toast-new .newbtn').count() == 1)
    shot(pg, 'new-data-toast-mobile')
    pg.unroute(POLL_RE)
    pg.locator('.toast-new .newbtn').click(); pg.wait_for_load_state(); pg.wait_for_timeout(400)
    check('«به‌روزرسانی» reloads and cleans the URL', '?r=' not in pg.url and pg.locator('#q').count() == 1, pg.url)
    # /daneshgah/
    r = pg.goto(u('/daneshgah/'))
    check('/daneshgah/ 200 + heading', r.status == 200 and 'دانشگاه' in pg.locator('h1').inner_text(), str(r.status))
    for e in unis:
        slug = re.sub(r'\s+', '-', e['university'].strip()).replace('\u200c', '-')
        card = pg.locator(f'article#u-{slug}')
        check(f'/daneshgah/: card for {e["university"]} with its source', card.count() == 1 and card.locator(f'a[href="{e["url"]}"]').count() >= 1)
    uq = pg.locator('#uq'); uq.fill('شریف'); pg.wait_for_timeout(200)
    vis = pg.locator('article.uni:not([hidden])').count()
    check('/daneshgah/ filter «شریف» → 1 card', vis == 1, str(vis))
    uq.fill('امیرکبیر'); pg.wait_for_timeout(150)
    check('/daneshgah/ filter by name «امیرکبیر»', pg.locator('article.uni:not([hidden])').count() == 1)
    uq.fill('پلی تکنیک'); pg.wait_for_timeout(150)
    check('/daneshgah/ filter by alias «پلی تکنیک»', pg.locator('article.uni:not([hidden])').count() == 1)
    uq.fill('زززز'); pg.wait_for_timeout(150)
    check('/daneshgah/ no match → message', pg.locator('#unone').is_visible() and pg.locator('article.uni:not([hidden])').count() == 0)
    uq.fill(''); pg.wait_for_timeout(150)
    check('/daneshgah/ clearing the filter shows all cards', pg.locator('article.uni:not([hidden])').count() == pg.locator('article.uni').count())
    pg.evaluate('scrollTo(0,0)'); shot(pg, 'daneshgah-mobile')
    # Tehran province: universities box + compact search
    pg.goto(u('/ostan/تهران/'))
    check('Tehran province page: universities box', pg.locator('#daneshgah-ha').count() == 1 and pg.locator('.ubox li').count() >= 5)
    pq = pg.locator('#q'); pq.fill('دانشگاه تهران'); pg.wait_for_selector('#qr.show [role=option]'); pq.press('Enter'); pg.wait_for_load_state(); pg.wait_for_timeout(300)
    check('compact search on a province page → picks a university → /daneshgah/#u-…', '/daneshgah/' in urllib.parse.unquote(pg.url) and '#u-' in pg.url, urllib.parse.unquote(pg.url))
    pg.goto(u('/ostan/فارس/شیراز/'))
    check('county page: compact search present', pg.locator('#q').count() == 1)
    c.close()
    c = ctx_for(390, 844, ua='Mozilla/5.0 (Linux; Android 14) FardaTatileApp/1.0'); pg = new_page(c, 'new-app'); pg.goto(u('/'))
    pg.route(POLL_RE, lambda r: r.fulfill(status=200, body=json.dumps(dict(sj, sig='00000000')), content_type='application/json'))
    pg.evaluate('window.__ftPoll && window.__ftPoll()'); pg.wait_for_selector('.toast-new', timeout=3000)
    tb = pg.locator('.toast-new').bounding_box(); nb = pg.locator('nav.tabbar').bounding_box()
    check('app mode: new-data toast sits above the tab bar', tb['y'] + tb['height'] <= nb['y'] + 1, f"toast bottom {tb['y'] + tb['height']:.0f}, tabbar top {nb['y']:.0f}")
    c.close()

    # ===== 9. report page (/gozaresh/) + about page (/darbare-ma/), 2026-12-21 — the form service is always mocked =====
    FS_RE = re.compile(r'https://formsubmit\.co/.*')
    AI_RE = re.compile(r'هوش\s*مصنوعی|(?<![A-Za-z])AI(?![A-Za-z])|artificial|ربات|Hark|chatgpt|gpt|مدل زبانی|خودکار', re.I)
    c = ctx_for(390, 844); pg = new_page(c, 'report')
    sent = []
    def fs_ok(r):
        sent.append(r.request.post_data or ''); r.fulfill(status=200, body='{"success":"true","message":"The form was submitted successfully."}', content_type='application/json', headers={'Access-Control-Allow-Origin': '*'})
    pg.route(FS_RE, fs_ok)
    pg.goto(u('/ostan/فارس/شیراز/'))
    rl = pg.locator('.rline a.rlink')
    check('county page: «گزارش مشکل» link → /gozaresh/ with context', rl.count() == 1 and '/gozaresh/?az=' in (rl.get_attribute('href') or ''))
    check('footer: links to «درباره‌ی ما» and «گزارش مشکل»', pg.locator('footer .fnav a[href="/darbare-ma/"]').count() == 1 and pg.locator('footer .fnav a[href^="/gozaresh/"]').count() == 1)
    rl.click(); pg.wait_for_load_state(); pg.wait_for_timeout(200)
    check('report page opens from the county link', '/gozaresh/' in pg.url)
    pv = pg.locator('#r-place').input_value()
    check('report form: place prefilled from the page the reader came from', 'شیراز' in pv and 'فارس' in pv, pv)
    check('report form: «آمده از صفحه» holds the source page', '/ostan/' in urllib.parse.unquote(pg.locator('#r-from').input_value()))
    check('report form: 5 problem types', pg.locator('#r-type option').count() == 5)
    check('report form: honeypot field exists and is not visible', pg.locator('input[name="_honey"]').count() == 1 and not pg.locator('input[name="_honey"]').is_visible())
    check('report page: owner email not printed as visible text', '@' not in pg.locator('main').inner_text())
    pg.locator('#r-send').click(); pg.wait_for_timeout(150)
    check('validation: empty text → error, nothing sent', pg.locator('#r-msg-err').is_visible() and not sent)
    pg.locator('#r-msg').fill('کوتاه'); pg.locator('#r-send').click(); pg.wait_for_timeout(150)
    check('validation: too-short text → error', pg.locator('#r-msg-err').is_visible() and not sent)
    pg.locator('#r-msg').fill('اطلاعیه‌ی آموزش و پرورش فارس برای فردا ثبت نشده است.'); pg.locator('#r-src').fill('mehrnews'); pg.locator('#r-send').click(); pg.wait_for_timeout(150)
    check('validation: bad source link → error', pg.locator('#r-src-err').is_visible() and not sent)
    check('validation: maxlength 2000 on the text', pg.locator('#r-msg').get_attribute('maxlength') == '2000')
    pg.locator('#r-src').fill('https://www.mehrnews.com/news/1/'); pg.locator('#r-send').click()
    pg.wait_for_selector('#r-ok:not([hidden])', timeout=5000)
    body = json.loads(sent[0]) if sent else {}
    check('submit: one request with the text, type, place and link', len(sent) == 1 and 'فارس' in body.get('متن', '') and body.get('لینک منبع', '').startswith('https://') and body.get('_honey') == '' and '_next' not in body, str(list(body))[:200])
    check('submit: Persian success message', 'رسید' in pg.locator('#r-ok').inner_text())
    shot(pg, 'gozaresh-ok')
    # honeypot: a filled hidden field shows «success» but sends nothing
    pg.evaluate("localStorage.removeItem('ft_rep_t')"); pg.goto(u('/gozaresh/')); sent.clear()
    pg.locator('#r-msg').fill('این یک پیام اسپم آزمایشی است برای تست.'); pg.evaluate("document.getElementById('r-hp').value='spam'")
    pg.locator('#r-send').click(); pg.wait_for_timeout(400)
    check('honeypot filled → nothing sent', not sent and pg.locator('#r-ok').is_visible())
    c.close()
    # failure → copy/mailto fallback; button disabled while sending
    for scheme in ('light', 'dark'):
        c = ctx_for(360, 760, scheme); pg = new_page(c, 'report-fail-' + scheme)
        def fs_fail(r):
            r.fulfill(status=403, body='<html>Just a moment...</html>', content_type='text/html')
        pg.route(FS_RE, fs_fail)
        pg.goto(u('/gozaresh/?n=استان تهران'))
        check(f'{scheme}: ?n= prefills the place', pg.locator('#r-place').input_value() == 'استان تهران')
        pg.locator('#r-msg').fill('آزمایش خطا: سرویس ارسال در دسترس نیست و باید متن نشان داده شود.')
        pg.evaluate("document.getElementById('r-send').addEventListener('click',()=>setTimeout(()=>{window.__dis=document.getElementById('r-send').disabled},0))")
        pg.locator('#r-send').click(); pg.wait_for_selector('#r-fail:not([hidden])', timeout=5000)
        check(f'{scheme}: send button was disabled while sending', pg.evaluate('window.__dis') is True)
        check(f'{scheme}: failed send → message text + «کپی متن» + mailto', 'سرویس ارسال' in pg.locator('#r-copytext').input_value() and pg.locator('#r-copy').is_visible()
              and (pg.locator('#r-mail').get_attribute('href') or '').startswith('mailto:'))
        ov = pg.evaluate('document.scrollingElement.scrollWidth - window.innerWidth')
        check(f'360/{scheme} report fallback: no horizontal overflow', ov <= 0, f'{ov}px')
        pg.locator('#r-retry').click(); pg.wait_for_timeout(100)
        check(f'{scheme}: «تلاش دوباره» brings the form back with the text kept', pg.locator('#rform').is_visible() and 'آزمایش خطا' in pg.locator('#r-msg').input_value())
        c.close()
    # about page: content, links, and no AI wording anywhere in it
    c = ctx_for(390, 844); pg = new_page(c, 'about'); pg.goto(u('/darbare-ma/'))
    html_src = pg.content(); txt = pg.locator('body').inner_text()
    check('/darbare-ma/: has the about sections', pg.locator('section.about').count() >= 5 and 'مستقل' in txt and 'مایکت' in txt)
    check('/darbare-ma/: links to the report page', pg.locator('main a[href^="/gozaresh/"]').count() >= 1)
    m = AI_RE.search(re.sub(r'<script[\s\S]*?</script>', '', html_src))
    check('/darbare-ma/: no AI / bot / automation wording', not m, m.group(0) if m else '')
    pg.evaluate('scrollTo(0,0)'); shot(pg, 'darbare-ma-mobile')
    c.close()
    c = ctx_for(390, 844, ua='Mozilla/5.0 (Linux; Android 14) FardaTatileApp/1.0'); pg = new_page(c, 'report-app'); pg.goto(u('/gozaresh/'))
    check('app mode: report page draws with the tab bar («روش کار» tab active)', pg.locator('nav.tabbar a.on').get_attribute('data-tab') == 'info' and pg.locator('#rform').is_visible())
    sb = pg.locator('#r-send').bounding_box(); tbb = pg.locator('nav.tabbar').bounding_box()
    pg.locator('#r-send').scroll_into_view_if_needed(); sb = pg.locator('#r-send').bounding_box()
    check('app mode: send button not covered by the tab bar', sb['y'] + sb['height'] <= tbb['y'] + 1, f"btn bottom {sb['y'] + sb['height']:.0f}, tabbar top {tbb['y']:.0f}")
    c.close()
    br.close()

errs = [(l, e) for l, e in ERRORS if not (l.startswith('report-fail') and ('Failed to load resource' in e or '[fardatatile]' in e)) and not (l == 'broken' and ('Failed to load resource' in e or '[fardatatile]' in e)) and not ('Failed to load resource' in e and '404' in e and l == 'pages')]
check('no console errors on main paths', not errs, '; '.join(f'{l}: {e}' for l, e in errs)[:400])
fails = [r for r in RESULTS if not r[1]]
print(f'\n{len(RESULTS) - len(fails)}/{len(RESULTS)} checks passed')
sys.exit(1 if fails else 0)
