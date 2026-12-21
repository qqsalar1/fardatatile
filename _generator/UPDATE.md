# «فردا تعطیله؟» — روال به‌روزرسانی وضعیت (status.js)

Page: website_coding_agent project «فردا تعطیله», project_id 481f80d3-48e8-4a6d-977d-c5ce7c887446.
Status file (source of truth): /workspace/projects/9daf7d71-f4fa-4a71-b296-fe52deccc0df/ft/status.js
Schema is in that file's header comment and in the «Data model v2» section below (2026-12-20). County/bakhsh names must match FT_INDEX (iran-cities v3.0): /workspace/work/ft_data/ft-index.js (window.FT_INDEX: p=provinces, c=[county, provIdx], b=[bakhsh, countyIdx]).

## Target day
forDate = "tomorrow" in Asia/Tehran at run time, as Jalali YYYY-MM-DD. Before 06:00 Tehran, also treat "today" as relevant (morning announcements) — but forDate stays the next calendar day after the evening runs; a 06:30 run sets forDate = today.

## Sources (search each run; prefer official)
- اعلام رسمی: استانداری/فرمانداری، اداره‌کل مدیریت بحران استان، کارگروه مدیریت مصرف انرژی، شورای سلامت/تأمین سلامت استان، اداره‌کل آموزش و پرورش استان، وزارت آموزش و پرورش، وزارت علوم/دانشگاه، سخنگوی دولت، سازمان اداری و استخدامی.
- گزارش خبرگزاری: mehrnews.com، isna.ir، irna.ir، entekhab.ir، fararu.com، tabnak.ir؛ همچنین tasnimnews.com، farsnews.ir، ilna.ir، yjc.ir، hamshahrionline.ir، irib-news.ir/iribnews.ir.
- Aggregators (vista.ir, nabzgheymat, …) are leads only: follow to the original agency/official page and cite THAT url.
- sourceType = "official" when the url is an official body's own site OR the article directly quotes the official decision-maker by name/title (استاندار، مدیرکل مدیریت بحران، فرماندار…) — set announcer to that person/body. Otherwise "news".

## Hard rules
1. Record closed/remote ONLY when the text explicitly announces it for forDate (or a range covering forDate). «احتمال تعطیلی»، «گمانه‌زنی»، «در حال بررسی» → do NOT record.
2. remote (غیرحضوری / آموزش مجازی / بستر شاد) ≠ closed (تعطیل). Use the wording of the announcement. Ministry/province saying «تعطیل» for schools while education continues on Shad = remote.
3. Each entry: category schools/offices/universities separately. A school decision does not imply offices or universities. Offices: «تعطیلی ادارات» explicit only; «دورکاری» counts as closed only if text says ادارات تعطیل; otherwise skip.
4. Partial scope (only ابتدایی, only certain counties, only morning shift) → put in detail, and use county scope entries for named counties (names matched to FT_INDEX).
5. validFrom/validTo from the announcement («تا پایان آذر» → 1405-09-30). Keep still-valid entries from previous runs; drop expired ones. A newer announcement for the same scope+category replaces the older.
6. text = short verbatim quote (1–2 sentences) from the article. url = the article page you actually opened (web_fetch it before using). Never invent.
7. Official holidays (تعطیل رسمی from the national calendar) → province-wide entries for all three categories only if forDate is an official holiday; cite time.ir or the government source.

## Publish
1. Write the new status.js (same header comment; checkedAt = the real time this check ran, Tehran ISO e.g. 2026-12-19T14:30:00+03:30; keep updated = same value for the old Hark page; forDate = the TARGET day, a separate field — never put the target day into checkedAt).
2. Validate: node -e "global.window={};require('<path>');console.log(window.FT_STATUS.entries.length)"
3. Build the legacy v1 copy with `python3 ft/sitegen/legacy_status.py` (writes /workspace/work/ft_status/status.js; never copy the v2 status.js directly, the old page does not understand national/provinces scopes) and call website_coding_agent action=edit, project_id above, project_name «فردا تعطیله», assets=[that file], prompt: "Replace status.js with the staged file. Change nothing else." Skip publishing if nothing changed since last run (compare entries ignoring `updated`) — but still publish once a day after 20:00 so «آخرین بررسی» stays fresh.
4. Silence rule for the scheduled run: post to the user only if a publish failed or a source is blocked; otherwise end without a message.

## Publish to the real site (GitHub Pages) — added 2026-12-19
Main site: https://fardatatile.ir/ (old github.io redirects) (repo qqsalar1/fardatatile, branch main, Pages from root).
Run `ft/sitegen/publish.sh` with shell credentials [{"provider":"github"}] after writing status.js. It runs `ft/sitegen/build.py` (config in `ft/sitegen/config.json`: site/root/cname) into the clone /workspace/work/ft_repo and pushes.
Generator: 1 home + 31 province (/ostan/<استان>/) + 448 county (/ostan/<استان>/<شهرستان>/) + /ravesh/ + 404, sitemap.xml, robots.txt, data/geo.json, data/status.json, data/v/pNN.js (villages).
When a custom domain is added: set config.json site="https://<domain>", root="/", cname="<domain>", rebuild + push.

- Rule (user, 2026-12-19): a province's status counts if EITHER its own provincial announcement OR a national/ministry list from a reputable outlet that names that province explicitly (e.g. Entekhab 951986 quoting the government portal). Both are valid sources.

## Exams (first semester) — ft/exams.js (added 2026-12-19)
- On every scheduled check, also search for new exam-format announcements (مدارس نوبت اول دی، هماهنگ دوازدهم، پایان‌ترم دانشگاه‌ها; national and per province) and update ft/exams.js (schema in its header). Fetch the article before recording.
- Rule (user): only explicit wording sets حضوری/مجازی. «اولویت حضوری», «ترجیحاً», «در صورت شرایط» = mode "unannounced" (shown «اعلام نشده»).
- A province's own announcement overrides the national one for that province; provinces without one show «طبق اطلاعیه‌ی کشوری».
- Quote text must be a full sentence from the article (no «...»). publishedAt may be date-only when the page shows no time.
- Rendered at /emtehanat/, a box on each province page (#emtehanat), one line on county pages and home. publish.sh rebuilds everything.

## checkedAt (2026-12-19, user rule)
- status.js `checkedAt` = the real time this check finished, in Tehran time (get_current_time), e.g. "Sat 2026-12-19 7:20 PM (UTC+03:30)". Never the target day (forDate) and never a rounded or guessed time. The site shows it as «آخرین بررسی اخبار» with a live «… ساعت پیش».
- Summary counts come only from table data. A province is non-«اطلاعیه‌ای ثبت نشده» only with an explicit source naming it (its own announcement or a national list that names it).
- When a province gets a newer announcement, keep the older one only if still valid for other provinces; the site picks the newest by publishedAt and greys out fully-replaced ones in «آخرین اطلاعیه‌ها».

## Data model v2 + validation (2026-12-20 overhaul) — READ BEFORE WRITING status.js
- ONE entry per announcement. scope is one of:
  - "national" — one decision for every province (e.g. وزارت علوم for all universities). No "province" field.
  - "provinces" — one list naming several provinces (e.g. the 22-province آموزش و پرورش list): "provinces": ["مازندران", ...] (2+ names, not all 31 → then use national).
  - "province" (province), "county" (province + county), "bakhsh" (province + county + bakhsh) as before.
  Never copy the same announcement once per province (the build merges such copies with a warning, but write it the v2 way).
- Precedence (implemented in sitegen/ftdata.py Resolver): county's own > province-level; among province/provinces/national the NEWEST publishedAt wins; same publishedAt → province > provinces > national; still tied with different state = conflict → build fails.
  So to override a national/list decision for one province, add a newer province entry; keep the list entry as is.
- publish.sh now runs: data validation + unit tests → build → static checks → sync generator into the repo (_generator/) → commit/push.
  It STOPS (exit 2) on bad data with a clear "DATA VALIDATION FAILED" list: missing required field, invalid Jalali/Gregorian date, validFrom > validTo or window > 200 days,
  invalid url, unknown province/county, duplicate (same url+category twice for one place), unresolved conflict, publishedAt after checkedAt, forDate not within -1..+7 days of checkedAt.
  Fix status.js and run publish.sh again. Nothing is published while it fails.
- Site shows for every category (مدارس، دانشگاه‌ها، ادارات) one of: تعطیل / غیرحضوری / حضوری/باز / «اطلاعیه‌ای ثبت نشده» (expired → «اطلاعیه‌ی تازه‌ای ثبت نشده»). Missing ≠ open.
- Freshness warning (build + browser, Tehran time): aging if checkedAt > 14 h old; stale if > 30 h or forDate has passed. So keep checkedAt = the real check time.
- Generator source lives in ft/sitegen (build.py, ftdata.py, static/, tests/, README.md → repo README, ci.yml → .github/workflows/ci.yml). Never hand-edit generated HTML in the repo.
- Tests: `python3 -m unittest discover -s ft/sitegen/tests`; `python3 ft/sitegen/tests/check_site.py <built dir> --data /workspace/work/ft_data`;
  browser: `LD_LIBRARY_PATH=/workspace/work/pwlibs/root/usr/lib/aarch64-linux-gnu PYTHONPATH=/workspace/work/pylib PLAYWRIGHT_BROWSERS_PATH=/workspace/work/pw python3 ft/sitegen/tests/e2e.py <built dir|--url https://fardatatile.ir>`.

## Universities — scope "university" (added 2026-12-21) — READ THIS, and KEEP these entries when you rewrite status.js
- Per-institution notices go in status.js as normal entries with `"scope": "university"` and `"university": "<exact registry name>"` (registry = `UNIVERSITIES` in ft/sitegen/ftdata.py; optional `"province"` for a university not in the registry).
  - `"category": "universities"` = that university's CLASSES; `"category": "offices"` = its ADMINISTRATION (فعالیت اداری). Nothing else.
  - One announcement that covers both (e.g. «فعالیت اداری تعطیل … آموزش مجازی با دو ساعت تأخیر») = two entries with the same url, one per category.
  - Same required fields and rules as every entry (explicit wording only, full-sentence quote, url you opened, validFrom/validTo, publishedAt). remote ≠ closed: «مجازی / با تأخیر مجازی» = remote; «کلاس‌ها لغو / تعطیل» = closed; partial («فقط کلاس‌های ۸ صبح لغو، بقیه مجازی») = remote + say it in detail.
- Precedence: a university's own entry applies ONLY to that university and overrides the national/province «universities» entry for it (its newest own entry wins). It never changes any province/county status, never triggers «خبر فوری», and is never copied per province. Without an own entry, its classes follow its province (or the national entry for nationwide systems); its administration shows «اطلاعیه‌ای ثبت نشده».
- Nationwide systems (no province): «دانشگاه آزاد اسلامی»، «دانشگاه پیام نور»، «دانشگاه فرهنگیان»، «دانشگاه جامع علمی-کاربردی»، «دانشگاه فنی و حرفه‌ای». A notice from one Azad unit only (e.g. «واحد خمینی‌شهر») is NOT the national Azad entry: skip it unless it is the central organisation (سازمان مرکزی) or a news agency reports it for all units.
- Use the registry names exactly (e.g. «دانشگاه صنعتی شریف»، «دانشگاه صنعتی امیرکبیر»، «دانشگاه علم و صنعت ایران»، «دانشگاه تهران»، «دانشگاه شیراز»، «دانشگاه فردوسی مشهد»، «دانشگاه تبریز»، «دانشگاه اصفهان»). An unknown name only gives a build warning; add new ones to UNIVERSITIES in ftdata.py.
- Drop a university entry when its validTo has passed (like every entry). Keep still-valid ones across runs — they are not replaced by national/school/office entries.
- Search keywords each run (fetch the article before recording): «دانشگاه آزاد فردا»، «اطلاعیه دانشگاه آزاد اسلامی کلاس‌ها»، «پیام نور فردا کلاس»، «دانشگاه فرهنگیان اطلاعیه کلاس»، «علمی کاربردی اطلاعیه»، «فنی و حرفه‌ای کلاس‌ها»، «دانشگاه تهران اطلاعیه کلاس»، «شریف کلاس‌ها فردا»، «امیرکبیر اطلاعیه»، «علم و صنعت کلاس‌ها»، «دانشگاه شیراز اطلاعیه»، «فردوسی مشهد کلاس‌ها»، «دانشگاه تبریز اطلاعیه»، «دانشگاه اصفهان کلاس‌ها»، plus «دانشگاه … تعطیل / مجازی / با تأخیر» for the target day. Prefer mehrnews.com/isna.ir/irna.ir/tasnimnews.ir/farsnews.ir/irib-news.ir/ana.ir/snn.ir or the university's own site; Telegram channels and «شورای صنفی» posts are leads only (not sources).
- Rendered at /daneshgah/ (filterable list), in the home finder (search a university name), in a «دانشگاه‌های استان …» box on province pages, and in «تازه‌ترین اطلاعیه‌ها».
- Example entry:
  {"scope":"university","university":"دانشگاه آزاد اسلامی","category":"offices","state":"closed","detail":"…","reason":"…","sourceType":"official","outlet":"خبرگزاری تسنیم","announcer":"دانشگاه آزاد اسلامی (اطلاعیه)","text":"<full sentence>","url":"https://www.tasnimnews.ir/fa/news/…/","publishedAt":"Mon 2026-12-21 10:22 AM (UTC+03:30)","validFrom":"1405-10-01","validTo":"1405-10-01"}

## Site features that depend on the data (2026-12-21)
- data/status.json now has `"sig"` (hash of the announcements); open pages poll it every ~4 min and show «اطلاعیه‌ی تازه آمد — به‌روزرسانی» when it changes. Only a real publish changes it, so nothing to do in status.js.
- «شهر من» shows a 3-day strip (forDate and the next 2 days) computed from validFrom/validTo, so correct validTo ranges matter.
- Geolocation («موقعیت من») is NOT implemented: the iran-cities data has no coordinates.
