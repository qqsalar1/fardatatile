"""Unit tests for the data layer: validation and the precedence rule.  python3 -m unittest discover -s tests"""
import copy, datetime, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ftdata as F

IDX = {'p': ['فارس', 'تهران', 'قم'], 'c': [['شیراز', 0], ['مرودشت', 0], ['تهران', 1], ['قم', 2]], 'b': [['مرکزی', 0], ['ارژن', 0]], 't': []}
NOW = datetime.datetime(2026, 12, 19, 20, 0, tzinfo=F.TEH)


def ent(**kw):
    e = {'scope': 'province', 'province': 'فارس', 'category': 'schools', 'state': 'remote', 'detail': '', 'reason': '',
         'sourceType': 'official', 'outlet': 'مهر', 'announcer': 'استاندار', 'text': 'متن کامل اطلاعیه.',
         'url': 'https://www.mehrnews.com/news/1/', 'publishedAt': 'Thu 2026-12-17 10:00 AM (UTC+03:30)',
         'validFrom': '1405-09-21', 'validTo': '1405-09-30'}
    e.update(kw)
    if e['scope'] in ('national', 'provinces'): e.pop('province', None)
    return e


def st(*entries, **kw):
    d = {'checkedAt': 'Sat 2026-12-19 7:00 PM (UTC+03:30)', 'forDate': '1405-09-29', 'entries': list(entries)}
    d.update(kw)
    return d


class Dates(unittest.TestCase):
    def test_jalali(self):
        self.assertEqual(F.jdate('1405-09-29'), datetime.date(2026, 12, 20))
        self.assertTrue(F.jvalid('1405-09-30'))
        self.assertFalse(F.jvalid('1405-07-31'))   # months 7-11 have 30 days
        self.assertFalse(F.jvalid('1405-13-01'))
        self.assertFalse(F.jvalid('2026-12-20'))
        self.assertFalse(F.jvalid('1405-9-1'))

    def test_ts(self):
        self.assertEqual(F.parse_ts('Sat 2026-12-19 2:30 PM (UTC+03:30)').hour, 14)
        self.assertIsNone(F.parse_ts('yesterday'))


class Validation(unittest.TestCase):
    def ok(self, s):
        return F.validate_status(s, IDX, now=NOW)

    def bad(self, s, needle):
        with self.assertRaises(F.DataError) as cm:
            F.validate_status(s, IDX, now=NOW)
        self.assertTrue(any(needle in x for x in cm.exception.errors), cm.exception.errors)

    def test_good(self): self.assertEqual(self.ok(st(ent())), [])
    def test_missing_field(self): self.bad(st(ent(announcer='')), 'missing required field "announcer"')
    def test_bad_url(self): self.bad(st(ent(url='mehrnews.com/x')), 'url is not a valid')
    def test_bad_jalali(self): self.bad(st(ent(validTo='1405-09-31')), 'validTo')
    def test_reversed_window(self): self.bad(st(ent(validFrom='1405-10-01', validTo='1405-09-30')), 'before validFrom')
    def test_long_window(self): self.bad(st(ent(validFrom='1405-01-01', validTo='1405-12-01')), 'not plausible')
    def test_bad_publishedAt(self): self.bad(st(ent(publishedAt='2026-12-40 1:00 PM')), 'publishedAt')
    def test_future_published(self): self.bad(st(ent(publishedAt='Mon 2026-12-21 1:00 PM (UTC+03:30)')), 'after checkedAt')
    def test_unknown_province(self): self.bad(st(ent(province='آتلانتیس')), 'unknown province')
    def test_unknown_county(self): self.bad(st(ent(scope='county', county='کازرون')), 'is not a county')
    def test_bad_state(self): self.bad(st(ent(state='maybe')), 'state must be')
    def test_bad_forDate(self): self.bad(st(ent(), forDate='1405-09-40'), 'forDate')
    def test_forDate_far(self): self.bad(st(ent(), forDate='1405-10-20'), 'days from checkedAt')
    def test_checked_future(self): self.bad(st(ent(), checkedAt='Mon 2026-12-21 7:00 PM (UTC+03:30)'), 'in the future')
    def test_provinces_needs_list(self): self.bad(st(ent(scope='provinces', provinces=['فارس'])), '2+ names')
    def test_all_provinces_must_be_national(self): self.bad(st(ent(scope='provinces', provinces=['فارس', 'تهران', 'قم'])), 'use scope "national"')

    def test_duplicate_same_place(self):
        self.bad(st(ent(), ent(detail='x')), 'duplicate')

    def test_duplicate_national_vs_province(self):
        self.bad(st(ent(scope='national'), ent()), 'duplicate')

    def test_conflict_same_time(self):
        self.bad(st(ent(), ent(url='https://www.isna.ir/news/2/', state='closed')), 'conflict')

    def test_no_conflict_when_newer(self):
        self.ok(st(ent(), ent(url='https://www.isna.ir/news/2/', state='closed', publishedAt='Fri 2026-12-18 10:00 AM (UTC+03:30)')))

    def test_exams(self):
        ex = {'checkedAt': 'Sat 2026-12-19 7:00 PM (UTC+03:30)', 'entries': [
            {'scope': 'national', 'level': 'schools', 'mode': 'inperson', 'announcer': 'a', 'outlet': 'b', 'text': 'c', 'url': 'https://x.ir/1', 'from': '1405-10-07', 'to': '1405-10-21'}]}
        F.validate_exams(ex, IDX['p'])
        ex['entries'][0]['mode'] = 'perhaps'
        with self.assertRaises(F.DataError): F.validate_exams(ex, IDX['p'])


class Precedence(unittest.TestCase):
    def R(self, *entries): return F.Resolver(list(entries), '1405-09-29', IDX['p'])

    def test_county_beats_province(self):
        r = self.R(ent(state='remote'), ent(scope='county', county='شیراز', state='closed', url='https://x.ir/c', publishedAt='Wed 2026-12-16 10:00 AM (UTC+03:30)'))
        self.assertEqual(r.state_of('فارس', 'شیراز', 'schools')[0], 'closed')     # county's own, even though older
        self.assertEqual(r.state_of('فارس', 'مرودشت', 'schools')[0], 'remote')    # other counties use the province

    def test_newer_province_level_wins(self):
        # West Azerbaijan case: a national/multi-province list and the province's own newer extension
        lst = ent(scope='provinces', provinces=['فارس', 'تهران'], validTo='1405-09-30', url='https://www.entekhab.ir/fa/news/951986/', publishedAt='Thu 2026-12-10 11:39 PM (UTC+03:30)')
        own = ent(validTo='1405-10-05', url='https://www.mehrnews.com/news/7041520/', publishedAt='Sun 2026-12-13 7:41 PM (UTC+03:30)')
        r = self.R(lst, own)
        s, e = r.state_of('فارس', None, 'schools')
        self.assertEqual(e['url'], own['url'])
        self.assertEqual(r.state_of('تهران', None, 'schools')[1]['url'], lst['url'])

    def test_newer_national_replaces_older_province(self):
        old = ent(state='closed', publishedAt='Mon 2026-12-14 10:00 AM (UTC+03:30)')
        nat = ent(scope='national', state='remote', url='https://x.ir/n', publishedAt='Thu 2026-12-17 10:00 AM (UTC+03:30)')
        self.assertEqual(self.R(old, nat).state_of('فارس', None, 'schools')[0], 'remote')

    def test_same_time_more_specific_wins(self):
        nat = ent(scope='national', state='remote', url='https://x.ir/n')
        own = ent(state='closed', url='https://x.ir/p')
        self.assertEqual(self.R(nat, own).state_of('فارس', None, 'schools')[0], 'closed')
        self.assertEqual(self.R(nat, own).state_of('قم', None, 'schools')[0], 'remote')

    def test_expired_is_unknown_not_open(self):
        r = self.R(ent(validTo='1405-09-28'))
        self.assertEqual(r.state_of('فارس', None, 'schools')[0], 'unknown')
        self.assertEqual(r.state_of('فارس', None, 'offices')[0], 'none')

    def test_category_independent(self):
        r = self.R(ent(category='schools'))
        self.assertEqual(r.state_of('فارس', None, 'universities')[0], 'none')


class Normalize(unittest.TestCase):
    def test_merge_repeated(self):
        es = [ent(province=p) for p in ('فارس', 'تهران')]
        out, w = F.normalize(es, IDX['p'])
        self.assertEqual(len(out), 1); self.assertEqual(out[0]['scope'], 'provinces'); self.assertEqual(out[0]['provinces'], ['فارس', 'تهران']); self.assertTrue(w)

    def test_merge_all_to_national(self):
        out, _ = F.normalize([ent(province=p) for p in IDX['p']], IDX['p'])
        self.assertEqual(out[0]['scope'], 'national')

    def test_real_duplicate_not_merged(self):
        out, _ = F.normalize([ent(), ent()], IDX['p'])
        self.assertEqual(len(out), 2)
        with self.assertRaises(F.DataError): F.validate_status(st(*out), IDX, now=NOW)


class RealData(unittest.TestCase):
    """The committed status.js / exams.js must validate (skipped when the files are not next to the generator)."""
    def test_real(self):
        root = os.environ.get('FT_SRC') or os.path.dirname(os.path.dirname(HERE))
        data = os.environ.get('FT_DATA') or '/workspace/work/ft_data'
        sp, ip = os.path.join(root, 'status.js'), os.path.join(data, 'ft-index.js')
        if not (os.path.exists(sp) and os.path.exists(ip)): self.skipTest('data not found')
        idx = F.nodeload(ip, 'FT_INDEX'); s = F.nodeload(sp, 'FT_STATUS')
        s['entries'], _ = F.normalize(s['entries'], idx['p'])
        F.validate_status(s, idx, strict_window=False, now=F.parse_ts(s.get('checkedAt') or s.get('updated')) + datetime.timedelta(minutes=1))
        F.validate_exams(F.nodeload(os.path.join(root, 'exams.js'), 'FT_EXAMS'), idx['p'])


class Universities(unittest.TestCase):
    """scope "university" (2026-12-21): applies only to that university, overrides the national universities entry for it."""
    def uni(self, **kw):
        e = ent(scope='university', university='دانشگاه صنعتی شریف', category='universities', state='open',
                url='https://www.mehrnews.com/news/9/', publishedAt='Fri 2026-12-18 09:00 AM (UTC+03:30)')
        e.pop('province', None); e.update(kw); return e

    def test_valid_and_no_effect_on_province(self):
        s = st(ent(scope='national', category='universities', state='remote'), self.uni())
        self.assertEqual(F.validate_status(s, IDX, now=NOW), [])
        R = F.Resolver(s['entries'], s['forDate'], IDX['p'])
        self.assertEqual(R.state_of('تهران', None, 'universities')[0], 'remote')   # province untouched
        self.assertEqual(R.uni_state('دانشگاه صنعتی شریف', 'universities', 'تهران')[:1], ('open',))
        self.assertEqual(R.uni_state('دانشگاه صنعتی شریف', 'universities', 'تهران')[2], 'own')

    def test_older_own_entry_still_wins_over_newer_national(self):
        s = st(ent(scope='national', category='universities', state='remote', publishedAt='Sat 2026-12-19 10:00 AM (UTC+03:30)'), self.uni())
        R = F.Resolver(s['entries'], s['forDate'], IDX['p'])
        self.assertEqual(R.uni_state('دانشگاه صنعتی شریف', 'universities', 'تهران')[0], 'open')

    def test_fallback_to_province_and_national(self):
        s = st(ent(scope='national', category='universities', state='remote'), ent(province='تهران', category='universities', state='closed', url='https://www.isna.ir/news/5/', publishedAt='Fri 2026-12-18 10:00 AM (UTC+03:30)'))
        R = F.Resolver(s['entries'], s['forDate'], IDX['p'])
        self.assertEqual(R.uni_state('دانشگاه تهران', 'universities', 'تهران')[:1], ('closed',))   # its province's newer entry
        self.assertEqual(R.uni_state('دانشگاه آزاد اسلامی', 'universities', None)[:1], ('remote',))  # nationwide system → national
        self.assertEqual(R.uni_state('دانشگاه آزاد اسلامی', 'offices', None)[0], 'none')            # administration never falls back

    def test_needs_name(self):
        with self.assertRaises(F.DataError) as cm: F.validate_status(st(self.uni(university='')), IDX, now=NOW)
        self.assertTrue(any('needs "university"' in x for x in cm.exception.errors))

    def test_bad_category(self):
        with self.assertRaises(F.DataError) as cm: F.validate_status(st(self.uni(category='schools')), IDX, now=NOW)
        self.assertTrue(any('category' in x for x in cm.exception.errors))

    def test_unknown_university_is_a_warning(self):
        w = F.validate_status(st(self.uni(university='دانشگاه ناشناخته')), IDX, now=NOW)
        self.assertTrue(any('not in the registry' in x for x in w))

    def test_conflict_same_university(self):
        with self.assertRaises(F.DataError) as cm:
            F.validate_status(st(self.uni(), self.uni(url='https://www.isna.ir/news/7/', state='closed')), IDX, now=NOW)
        self.assertTrue(any('conflict' in x for x in cm.exception.errors))

    def test_same_url_classes_and_offices_ok(self):
        self.assertEqual(F.validate_status(st(self.uni(), self.uni(category='offices', state='closed')), IDX, now=NOW), [])

    def test_registry_provinces_exist(self):
        real = F.nodeload(os.path.join(os.environ.get('FT_DATA', '/workspace/work/ft_data'), 'ft-index.js'), 'FT_INDEX')['p'] if os.path.exists(os.path.join(os.environ.get('FT_DATA', '/workspace/work/ft_data'), 'ft-index.js')) else None
        if real:
            self.assertEqual([u for u in F.UNIVERSITIES if u[1] and u[1] not in real], [])
        self.assertEqual(len(F.UNI_NAMES), len(set(F.UNI_NAMES)))


if __name__ == '__main__':
    unittest.main()
