"""Unit behaviour of cleaning, tagging, platform detection, metrics and releases."""
import datetime as dt

import pandas as pd
import pytest

from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.classify import PlatformClassifier
from ticket_analysis.pipeline.clean import Cleaner, find_template_lines
from ticket_analysis.pipeline.releases import breakdown, business_days, phase_days, release_impact, windows_for
from ticket_analysis.pipeline.rules import RulesError, rules_from_texts
from ticket_analysis.pipeline.tags import Tagger, knowledge_articles
from ticket_analysis.tests.conftest import classify_one


def test_template_line_counted_once_per_ticket():
    tc = {'applies_to': ['Work notes', 'Additional comments'], 'min_repeat_tickets': 2, 'min_length': 5,
          'always_drop_patterns': ['DO NOT DELETE']}
    df = pd.DataFrame({'Work notes': ['Repeated line\nRepeated line\nRepeated line', 'other'],
                       'Additional comments': ['Repeated line', '']})
    assert find_template_lines(df, tc) == set()
    df2 = pd.DataFrame({'Work notes': ['Repeated line', 'Repeated line'], 'Additional comments': ['', '']})
    assert find_template_lines(df2, tc) == {'Repeated line'}


def test_repair_the_problem_is_not_a_repair(example_rules):
    tagger = Tagger(example_rules.tags)
    tc = example_rules.themes['template_cleaning']
    note = '5.  Repair the problem\n0000000000000001 - DO NOT DELETE\nReset OneDrive sync client.'
    clean = Cleaner({'5.  Repair the problem'}, tc)(note)
    assert 'Repair' not in clean and 'DO NOT DELETE' not in clean
    assert tagger(clean)[0] == ()


def test_template_cleaning_on_synthetic(analyzed, raw, package_rules):
    out, info = analyzed
    assert info.template_lines == 31
    tmpl = find_template_lines(raw, package_rules.themes['template_cleaning'])
    for notes in out['clean_work_notes'].head(500):
        lines = {ln.strip() for ln in notes.splitlines()}
        assert not lines & tmpl
    assert not out['clean_work_notes'].str.contains('DO NOT DELETE').any()
    assert not out['clean_work_notes'].str.contains('Knowledge article').any()
    # Short checklist lines stay (under min_length) but must never produce a re-pair tag.
    pairing = out[out['tags'].map(lambda t: 'smartcard_pairing' in t)]
    from ticket_analysis.pipeline.run import tag_evidence
    assert not any('Repair the problem' in e['smartcard_pairing'] for e in tag_evidence(pairing, package_rules))


def test_low_information_not_guessed(analyzed):
    out, _ = analyzed
    low = out[out['low_info']]
    assert len(low) > 0
    assert set(low['Close notes'].str.strip()) <= {'Resolved.', 'Closed.', ''}
    assert all(len(t) == 0 for t in low['tags'])


def test_platform_detection(example_rules):
    p = PlatformClassifier(example_rules.themes['platform'])
    assert p('Standard Laptop (macOS)', 'MacOS', '') == 'macOS'
    assert p('Tablet (iPadOS)', 'Other', '') == 'mobile'
    assert p('Standard Laptop (macOS)', 'Mobile MDM', '') == 'mobile'
    assert p('Standard Laptop (macOS)', 'Other', 'Type of Device (iPad | iPhone | Android): Android') == 'mobile'
    assert p('Desktop (Windows)', 'Other', '') == 'windows'


def test_android_and_mobile_themes(analyzed):
    out, _ = analyzed
    mob = out[out['platform'] == 'mobile']
    assert (mob['subtheme'] == 'Android').sum() == 15
    assert set(mob['mobile_theme']) <= {'Enrollment', 'Compliance', 'Mail & chat apps', 'Sign-in & MFA', 'Mobile / other'}
    assert (mob['mobile_theme'] == 'Mail & chat apps').any()
    assert (out.loc[out['platform'] != 'mobile', 'mobile_theme'] == '').all()


def test_knowledge_articles():
    notes = 'Knowledge article KB9100003:\nSmart Card Support: Exemptions\nlater text'
    assert knowledge_articles(notes) == (('KB9100003', 'Smart Card Support: Exemptions'),)


def test_tag_evidence_snippet(analyzed, package_rules):
    from ticket_analysis.pipeline.run import tag_evidence
    out, _ = analyzed
    rows = out[out['tags'].map(lambda t: 'filevault_recovery' in t)].head(1)
    ev, = tag_evidence(rows, package_rules)
    assert 'filevault_recovery' in ev
    assert len(ev['filevault_recovery']) < 200


def test_business_days_and_baseline_skip_other_windows():
    assert business_days(dt.date(2031, 2, 14), 2) == [dt.date(2031, 2, 14), dt.date(2031, 2, 17)]
    rel = [{'name': 'A', 'start': '2031-03-03', 'rollout_business_days': 5},
           {'name': 'B', 'start': '2031-03-10', 'rollout_business_days': 5}]
    ph = phase_days(rel[1], windows_for(rel), baseline_days=10)
    a_days = set(windows_for(rel)['A'])
    assert len(ph['baseline']) == 10 and not a_days & set(ph['baseline'])
    assert ph['baseline'][-1] < dt.date(2031, 3, 3)


def test_release_impact_excess_formula():
    days = pd.bdate_range('2031-01-01', '2031-03-31')
    rows = []
    for d in days:
        n = 10 + (5 if dt.date(2031, 3, 3) <= d.date() <= dt.date(2031, 3, 7) else 0)
        rows += [{'Created': d + pd.Timedelta(hours=9)}] * n
    df = pd.DataFrame(rows)
    imp = release_impact(df, [{'name': 'X', 'start': '2031-03-03', 'rollout_business_days': 5}])
    r = imp.iloc[0]
    assert r['baseline_per_day'] == 10 and r['window_per_day'] == 15
    assert r['excess_tickets'] == 25 and r['pct_change'] == 50.0
    assert r['after_per_day'] == 10


def test_followup_and_repeats():
    df = pd.DataFrame({'asset_id': ['A', 'A', 'A', 'B'], 'Number': ['1', '2', '3', '4'],
                       'theme': ['x', 'y', 'x', 'x'],
                       'Created': pd.to_datetime(['2031-01-01', '2031-01-10', '2031-03-01', '2031-01-02'])})
    pairs = M.followup_pairs(df)
    assert list(zip(pairs['from'], pairs['to'])) == [('x', 'y')]
    flags = M.add_repeat_flags(df)
    assert flags['repeat_30d'].tolist() == [False, True, False, False]


def test_trend_fills_empty_weeks_and_flags_partial_edges():
    created = pd.to_datetime(['2031-07-05', '2031-07-08', '2031-07-30', '2031-08-20'])
    df = pd.DataFrame({'Created': created, 'week': created.to_period('W-SUN').start_time})
    wk = M.trend(df, 'week', start='2031-07-05', end='2031-08-20')
    assert len(wk) == 8 and wk['tickets'].sum() == 4
    assert (wk.loc[wk['tickets'] == 0, 'partial'] == False).all()  # noqa: E712
    assert wk['partial'].tolist()[0] and wk['partial'].tolist()[-1]
    assert not wk['partial'].iloc[1:-1].any()


def test_release_baseline_ignores_days_before_the_data(analyzed):
    """A release a week into the data must not count the empty days before it as zero-ticket days."""
    df = analyzed[0]
    mac = df[df['platform'] == 'macOS']
    first = mac['Created'].min().date()
    early = release_impact(mac, [{'name': 'x', 'start': first + dt.timedelta(days=7), 'rollout_business_days': 5}])
    r = early.iloc[0]
    assert 0 < r['baseline_days'] < 20
    assert abs(r['pct_change']) < 50
    none = release_impact(mac, [{'name': 'y', 'start': first, 'rollout_business_days': 5}]).iloc[0]
    assert none['baseline_days'] == 0 and none['pct_change'] is None and none['excess_tickets'] is None


def test_release_window_past_the_data_end_is_trimmed(analyzed):
    out, _ = analyzed
    mac = out[out['platform'] == 'macOS']
    end = mac['Created'].max().date()
    start = business_days(end, 1, forward=False)[0]
    row = release_impact(mac, [{'name': 'late', 'start': str(start), 'rollout_business_days': 10}]).iloc[0]
    assert row['business_days'] <= 2
    assert row['pct_change'] is None or row['pct_change'] > -50
    gone = release_impact(mac, [{'name': 'after', 'start': str(end + dt.timedelta(days=30)),
                                 'rollout_business_days': 5}]).iloc[0]
    assert gone['business_days'] == 0 and gone['excess_tickets'] is None


def test_breakdown_after_the_data_is_empty_and_blank_assets_not_counted(analyzed):
    out, _ = analyzed
    mac = out[out['platform'] == 'macOS']
    late = {'name': 'late', 'start': str(mac['Created'].max().date() + dt.timedelta(days=30)),
            'rollout_business_days': 5}
    assert breakdown(mac, late, [late]).empty
    t = mac.head(3).assign(asset_id='')
    assert M.theme_table(t)['unique_assets'].sum() == 0


def test_baseline_days_after_the_data_end_are_dropped(analyzed):
    out, _ = analyzed
    mac = out[out['platform'] == 'macOS']
    april = mac[(mac['Created'] >= '2031-04-01') & (mac['Created'] < '2031-05-01')]
    rel = {'name': 'May', 'start': '2031-05-13', 'rollout_business_days': 5}
    row = release_impact(april, [rel]).iloc[0]
    days = april.groupby(april['Created'].dt.date).size()
    weekdays = [d for d in days.index if d.weekday() < 5]
    assert row['baseline_per_day'] >= round(days[weekdays].mean(), 1) - 0.1


def test_release_uses_the_loaded_range_not_the_filtered_subset():
    sub = pd.DataFrame({'Created': pd.to_datetime(['2031-03-03 10:00', '2031-03-10 10:00', '2031-03-11 10:00'])})
    rel = [{'name': 'R', 'start': '2031-03-10', 'rollout_business_days': 5}]
    row = release_impact(sub, rel, 20, data_range=(dt.date(2031, 1, 1), dt.date(2031, 3, 31))).iloc[0]
    assert row['business_days'] == 5 and row['baseline_days'] == 20


def test_breakdown_without_a_baseline_is_empty(analyzed):
    out, _ = analyzed
    mac = out[out['platform'] == 'macOS']
    lo, hi = out['Created'].min().date(), out['Created'].max().date()
    rel = {'name': 'Custom change', 'start': lo, 'rollout_business_days': 5}
    assert breakdown(mac, rel, [rel], 'theme', 20, data_range=(lo, hi)).empty


def test_breakdown_excess_adds_up_to_release_total(analyzed, example_rules):
    out, _ = analyzed
    mac = out[out['platform'] == 'macOS']
    rel = example_rules.releases['releases']
    totals = release_impact(mac, rel).set_index('name')['excess_tickets']
    for r in rel:
        assert breakdown(mac, r, rel, 'theme')['excess_tickets'].sum() == totals[r['name']]
        assert breakdown(mac, r, rel, ['theme', 'subtheme'])['excess_tickets'].sum() == totals[r['name']]


def test_tag_evidence_has_no_carriage_return(package_rules):
    _, ev = Tagger(package_rules.tags)('Close\r\nWe granted exemption today\r\nmore')
    assert ev and all('\r' not in v for v in ev.values())


def test_breakdown_total_on_exact_half():
    days = business_days(dt.date(2031, 1, 6), 80)
    base, win = days[:36], days[36:58]
    rows = []
    for theme, nbase, nwin in (('a', 8, 2), ('b', 28, 26), ('c', 9, 6)):
        rows += [(theme, base[i % 36]) for i in range(nbase)] + [(theme, win[i % 22]) for i in range(nwin)]
    df = pd.DataFrame({'theme': [r[0] for r in rows], 'Created': pd.to_datetime([r[1] for r in rows])})
    rel = [{'name': 'R', 'start': str(win[0]), 'rollout_business_days': 22}]
    total = release_impact(df, rel, baseline_days=36, data_range=(days[0], days[-1]))['excess_tickets'].iloc[0]
    got = breakdown(df, rel[0], rel, 'theme', baseline_days=36, data_range=(days[0], days[-1]))
    assert got['excess_tickets'].sum() == total


def _classify(rules, short, desc, category='Other', model='MacBook Pro'):
    return classify_one(rules, short, desc, category, model, close_notes='Cleared caches and rebooted.')


CONTACT_FORMS = ['Fans are loud.\nCallback: (555) 012-3456  Email: user001@example.com', 'Email : a@x.com',
                 'E-mail address: a@x.com', 'Email - a@x.com', 'Email: "A B" <a@x.com>', 'Email: John Doe <j@corp.com>',
                 'Email ID: x@y.com', 'Email address x@y.com', 'Email (work): x@y.com', 'Email = x@y.com',
                 'Email: N/A', 'Email: TBD', 'Email: -', 'Email: \nPhone: 555-0100', 'Fans are loud.\nEmail:',
                 'Contact email.support@corp.com', 'Voicemail full']


@pytest.mark.parametrize('desc', CONTACT_FORMS)
def test_contact_details_do_not_pick_email_theme(package_rules, desc):
    row = _classify(package_rules, 'Laptop running slow', desc)
    assert row['theme'] != 'Microsoft 365 apps on Mac'
    assert _classify(package_rules, 'Word crashes', desc, category='Office Apps')['subtheme'] == 'Office apps'
    mob = _classify(package_rules, 'Device not working', desc, category='Mobile MDM', model='iPhone 15')
    assert mob['platform'] != 'mobile' or mob['mobile_theme'] != 'Mail & chat apps'


@pytest.mark.parametrize('short,desc', [('Emails stuck in outbox', ''), ('email: bounce errors', ''),
                                        ('e-mail not syncing', ''), ('Help', 'Email: none of my messages sync'),
                                        ('Help', 'Email - none arrive since Monday')])
def test_email_subjects_still_count(package_rules, short, desc):
    assert _classify(package_rules, short, desc)['theme'] == 'Microsoft 365 apps on Mac'
    assert _classify(package_rules, short, desc, category='Office Apps')['subtheme'] == 'Outlook'


def test_ignore_patterns_must_be_patterns(package_rules):
    t = dict(package_rules.texts)
    t['themes'] = t['themes'].replace('ignore_patterns:\n', "ignore_patterns:\n  - '(unclosed'\n", 1)
    with pytest.raises(RulesError):
        rules_from_texts(t)


@pytest.mark.parametrize('pat', ['[0-9-]*', 'phone|', r'(?=\w)', r'(?<=\w)', r'\B', '(?m)^',
                                 '(?=[A-Z])', '(?=[0-9]{3})'])
def test_ignore_pattern_matching_empty_text_does_not_split_words(package_rules, pat):
    t = dict(package_rules.texts)
    t['themes'] = t['themes'].replace('ignore_patterns:\n', f"ignore_patterns:\n  - '{pat}'\n", 1)
    rules = rules_from_texts(t)
    row = _classify(rules, 'Help', 'VPN fine. Outlook keeps crashing on launch, call 555-123-4567')
    assert row['theme'] == 'Microsoft 365 apps on Mac'


def test_empty_email_label_in_short_description_is_ignored(package_rules):
    assert _classify(package_rules, 'Printer not working - Email:', '')['theme'] != 'Microsoft 365 apps on Mac'


@pytest.mark.parametrize('cell', ['a' * 32000, 'a.' * 16000])
def test_active_ignore_patterns_stay_fast_on_long_cells(package_rules, cell):
    import time
    t = time.perf_counter()
    _classify(package_rules, 'Help', cell)
    assert time.perf_counter() - t < 0.2


def test_back_to_back_releases_keep_full_baselines():
    import datetime as dt
    from ticket_analysis.pipeline.releases import business_days, phase_days, windows_for
    starts = business_days(dt.date(2031, 5, 5), 40)[::10]
    releases = [{'name': f'R{i}', 'start': s, 'rollout_business_days': 10} for i, s in enumerate(starts)]
    wins = windows_for(releases, None)
    busy = {d for ws in wins.values() for d in ws}
    for r in releases:
        ph = phase_days(r, wins, 20, 20)
        assert len(ph['baseline']) == 20 and len(ph['after']) == 20, r['name']
        assert not busy & set(ph['baseline']) and not busy & set(ph['after'])
        assert max(ph['baseline']) < min(wins[r['name']]) < max(wins[r['name']]) < min(ph['after'])


def test_repeat_flag_ignores_load_order_on_tied_times():
    import pandas as pd
    from ticket_analysis.pipeline.metrics import add_repeat_flags
    t = pd.Timestamp('2031-03-03 09:00')
    df = pd.DataFrame({'asset_id': ['A1', 'A1'], 'Created': [t, t], 'Number': ['INC0000002', 'INC0000001'],
                       'theme': ['X', 'Y']})
    for frame in (df, df.iloc[::-1]):
        flags = add_repeat_flags(frame).set_index('Number')['repeat_30d']
        assert flags.to_dict() == {'INC0000001': False, 'INC0000002': True}


def test_drop_patterns_compile_one_by_one():
    from ticket_analysis.pipeline.clean import Cleaner
    c = Cleaner(set(), {'always_drop_patterns': ['(?i)do not delete', r'(KB)\d{7}', r'(\w)\1{3}',
                                                 r'(?P<x>ref)\d', r'(?P<x>tmp)\d']})
    assert c('keep\nDO NOT DELETE\naaaa\nref1\ntmp2\nalso keep') == 'keep\nalso keep'


def test_coded_columns_are_trimmed():
    import pandas as pd
    from ticket_analysis.pipeline.load import REQUIRED_COLUMNS, normalize
    row = {c: '' for c in REQUIRED_COLUMNS}
    row.update({'Created': '2031-03-03 09:00', 'Category 3': 'Wi-Fi ', 'Number': ' INC0000001 '})
    out = normalize(pd.DataFrame([row]))
    assert out.loc[0, 'Category 3'] == 'Wi-Fi' and out.loc[0, 'Number'] == 'INC0000001'


def test_ipad_model_naming_its_os_is_an_ipad():
    from ticket_analysis.pipeline.subthemes import MODEL_DEVICE_HINTS
    hit = next(name for rx, name in MODEL_DEVICE_HINTS if rx.search('iPad Air (iOS 17)'))
    assert hit == 'iPad'


def test_ios_inside_a_word_is_not_mobile(package_rules):
    import re
    pat = re.compile(package_rules.themes['platform'][0]['model_pattern'])
    assert not pat.search('Kiosk Laptop (macOS)') and not pat.search('Studios Workstation (macOS)')
    assert pat.search('iPhone 15 (iOS 18)') and pat.search('Galaxy Tab (Android)')


def test_shipped_text_patterns_are_linear(package_rules):
    import re
    import time
    from ticket_analysis.pipeline.tags import DEFAULT_LOW_INFO
    cases = [(p, 'email address' + '\t' * 32000 + 'x') for p in package_rules.themes['ignore_patterns']]
    cases += [(package_rules.tags['low_information_pattern'], '-' * 32000 + 'x'), (DEFAULT_LOW_INFO, '-' * 32000 + 'x')]
    for pat, text in cases:
        t = time.perf_counter()
        re.compile(pat).sub(' ', text)
        assert time.perf_counter() - t < 0.5, pat


def test_evidence_snippet_keeps_whole_words():
    from ticket_analysis.pipeline.privacy import scrub
    from ticket_analysis.pipeline.tags import Tagger
    t = Tagger({'tags': {'u': '(?i)unlocked'}})
    for text in ['Account unlocked for user, confirmed by phone with them, contact john.smith@corp.example.com today',
                 'reach jane.doe@corp.example.com who saw the Account unlocked fine']:
        snip = scrub(t(text)[1]['u'])
        assert '@' not in snip and 'unlocked' in snip
    assert t('x' * 300 + ' Account unlocked ' + 'y' * 300)[1]['u'] == '… Account unlocked…'


def test_asset_with_empty_id_or_model_after_trim():
    import pandas as pd
    from ticket_analysis.pipeline.load import REQUIRED_COLUMNS, normalize
    rows = []
    for asset in (' - Standard Laptop (macOS)', 'MAC-1 - ', ' MAC-2 - MacBook Pro '):
        row = {c: '' for c in REQUIRED_COLUMNS}
        row.update({'Created': '2031-03-03 09:00', 'Asset': asset})
        rows.append(row)
    out = normalize(pd.DataFrame(rows))
    assert out['asset_id'].tolist() == ['', 'MAC-1', 'MAC-2']
    assert out['model'].tolist() == ['Standard Laptop (macOS)', '', 'MacBook Pro']


def test_evidence_context_is_scrubbed_before_the_cut():
    from ticket_analysis.pipeline.tags import Tagger
    t = Tagger({'tags': {'t': '(?i)password reset'}})
    serial = t('Serial Number: C02XK1ABJG5H ' + 'w ' * 29 + 'password reset ok')[1]['t']
    phone = t('call +44 7700 900123 ' + 'w ' * 28 + 'password reset ok')[1]['t']
    assert 'C02XK1ABJG5H' not in serial and '900123' not in phone


@pytest.mark.parametrize('tag, text, want', [
    ('unlock', 'Sent https://sso.corp.example/login?next=/unlock&user=jsmith&token=8f3a9c2e77 to user',
     'Sent https://sso.corp.example/login?[URL_QUERY] to user'),
    ('reset', 'https://portal.example/pw?action=reset#access_token=eyJsecret more',
     'https://portal.example/pw?[URL_QUERY] more'),
    ('admin', 'mail admin.john.smith@corp.example now', 'mail [EMAIL] now'),
])
def test_evidence_never_splits_personal_data(tag, text, want):
    from ticket_analysis.pipeline.tags import Tagger
    assert Tagger({'tags': {'t': f'(?i){tag}'}})(text)[1]['t'] == want


def test_evidence_keeps_the_label_of_a_long_serial_list():
    from ticket_analysis.pipeline.tags import Tagger
    text = 'Serial numbers: ' + ', '.join(f'C02XK1ABJG{i:02d}' for i in range(17)) + ' password reset done'
    snip = Tagger({'tags': {'t': '(?i)password reset'}})(text)[1]['t']
    assert 'C02XK1ABJG' not in snip and snip.endswith('[SERIAL] password reset done')


@pytest.mark.parametrize('asset, want', [
    ('MAC-1 -', ('MAC-1', '')), ('- Standard Laptop (macOS)', ('', 'Standard Laptop (macOS)')),
    ('MAC-1 - Laptop', ('MAC-1', 'Laptop')), ('  MAC-2  -  MacBook Pro  ', ('MAC-2', 'MacBook Pro')),
    ('-', ('', '')), ('MAC-3 - Dell - XPS', ('MAC-3', 'Dell - XPS')),
])
def test_split_asset_with_trimmed_separator(asset, want):
    from ticket_analysis.pipeline.load import split_asset
    assert split_asset(asset) == want


def test_evidence_keeps_a_label_that_reaches_its_serials_after_another_scrub():
    from ticket_analysis.pipeline.privacy import scrub
    from ticket_analysis.pipeline.tags import Tagger
    codes = [f'C02X{i:04d}AB{i % 10}Z' for i in range(30)]
    text = ('Serial numbers for jane.doe.external.contractor@example.com: ' + ', '.join(codes)
            + ' - replaced the card reader for user.')
    ev = scrub(Tagger({'tags': {'r': '(?i)replaced (the )?card reader'}})(text)[1]['r'])
    assert not any(c in ev for c in codes)


def test_evidence_fuzz_shows_nothing_a_whole_cell_scrub_removes():
    import random
    import re
    from ticket_analysis.pipeline.privacy import scrub
    from ticket_analysis.pipeline.tags import Tagger
    rnd = random.Random(50)
    pieces = ['jane.doe.contractor@example.com', '+44 7700 900123', '10.1.2.3', 'a4:83:e7:01:02:03',
              'https://sso.corp/login?next=/reset&token=8f3a9c', 'https://u:pw@intranet/x', '/Users/jsmith/Desktop',
              'jsmith@CORP', 'INC0012345', 'Serial numbers for jane.doe.contractor@example.com:', 'reset', 'ok']
    tagger = Tagger({'tags': {'t': '(?i)reset', 'd': r'\d{3}', 'a': '@'}})
    for _ in range(300):
        words = [rnd.choice(pieces) for _ in range(rnd.randint(3, 12))]
        words += [', '.join(f'C02X{rnd.randrange(10000):04d}AB{rnd.randrange(10)}Z' for _ in range(rnd.randint(1, 25)))]
        rnd.shuffle(words)
        text = ' '.join(words)
        gone = set(re.findall(r'[\w.@:/+-]{6,}', text)) - set(re.findall(r'[\w.@:/+-]{6,}', scrub(text)))
        for snip in tagger(text)[1].values():
            shown = scrub(snip)
            assert scrub(shown) == shown
            assert not [g for g in gone if g in shown], (text, shown)


def test_release_ranks_share_ties_and_skip_unmeasured():
    import pandas as pd
    from ticket_analysis.pipeline.releases import rank_releases
    rows = [{'name': f'R{i:02d}', 'start': f'2031-01-{i + 1:02d}', 'excess_tickets': 5} for i in range(20)]
    rows += [{'name': 'Big', 'start': '2031-02-01', 'excess_tickets': 9},
             {'name': 'Later', 'start': '2032-01-01', 'excess_tickets': None}]
    out = rank_releases(pd.DataFrame(rows))
    assert out['name'].tolist() == ['Big'] + [f'R{i:02d}' for i in range(20)] + ['Later']
    assert out['rank'].tolist()[:3] == [1, 2, 2] and out['rank'].isna().tolist()[-1]


@pytest.mark.parametrize('text, tag', [
    ('Steps at https://wiki.corp/home/Serial: C02QZXK1ABJG', 'wiki'),
    ('Doc https://' + 'a' * 220 + '.corp/home/S/N: C02QZXK1ABJG unlocked', 'unlocked'),
    ('x https://wiki/home/a,+44 7700 900123 wiki', 'wiki'),
])
def test_evidence_never_cuts_a_url_from_its_path(text, tag):
    from ticket_analysis.pipeline.privacy import scrub
    from ticket_analysis.pipeline.tags import Tagger
    shown = scrub(Tagger({'tags': {'t': tag}})(text)[1]['t'])
    assert 'C02QZXK1ABJG' not in shown and '900123' not in shown


def test_kb_cited_twice_is_one_ticket_with_its_title():
    from ticket_analysis.pipeline.tags import knowledge_articles
    got = knowledge_articles('Knowledge article KB0010001:\n\nPlease follow the steps.',
                             'Knowledge article KB0010001:\nReset FileVault key')
    assert got == (('KB0010001', 'Reset FileVault key'),)


def test_kb_title_does_not_come_from_the_next_field():
    from ticket_analysis.pipeline.tags import knowledge_articles
    assert knowledge_articles('Done.\nKnowledge article KB0010003:', 'Caller rang back') == (('KB0010003', ''),)


def test_kb_counts_one_per_ticket():
    import pandas as pd
    from ticket_analysis.pipeline import metrics as M
    from ticket_analysis.pipeline.tags import knowledge_articles
    df = pd.DataFrame({'kb_articles': [knowledge_articles('Knowledge article KB1:\nA', 'Knowledge article KB1:\n\nx'),
                                       knowledge_articles('Knowledge article KB1:\nB')]})
    t = M.kb_table(df)
    assert t['tickets'].sum() == 2 and t.groupby('article')['tickets'].sum()['KB1'] == 2


def test_sentence_citing_a_kb_keeps_its_tags(package_rules, raw):
    from ticket_analysis.pipeline.load import normalize
    from ticket_analysis.pipeline.run import analyze
    df = normalize(raw.head(30)).reset_index(drop=True)
    df.loc[0, 'Work notes'] = 'Followed KB0012345 and reset keychain for the user, login works now.'
    df.loc[0, 'Close notes'] = 'Resolved.'
    out, _ = analyze(df, package_rules)
    assert 'keychain_reset' in out.loc[0, 'tags']
    assert not out.loc[0, 'low_info']


def test_business_days_back_ends_the_day_before_start():
    # 2032-01-01 is a Thursday; the three weekdays before it run Mon 29 to Wed 31 December.
    assert business_days(dt.date(2032, 1, 1), 3, forward=False) == [dt.date(2031, 12, 29), dt.date(2031, 12, 30),
                                                                     dt.date(2031, 12, 31)]


def test_one_day_window_keeps_the_next_day_out_of_its_baseline():
    days = pd.bdate_range('2031-03-03', '2031-03-14')
    rows = [d for d in days for _ in range(2)] + [pd.Timestamp('2031-03-11')] * 10
    df = pd.DataFrame({'Created': rows, 'theme': 'T'})
    rel = {'name': 'r', 'start': '2031-03-10', 'rollout_business_days': 1}
    ph = phase_days(rel, windows_for([rel]), baseline_days=3, after_days=3)
    assert ph['baseline'] == [dt.date(2031, 3, 5), dt.date(2031, 3, 6), dt.date(2031, 3, 7)]
    row = release_impact(df, [rel], baseline_days=3, after_days=3).iloc[0]
    assert row['excess_tickets'] == 0


@pytest.mark.parametrize('notes, want', [
    ('Followed Knowledge article KB0012345.', (('KB0012345', ''),)),
    ('(Knowledge article KB0012345)', (('KB0012345', ''),)),
    ('Knowledge article KB0012345, then reset keychain', (('KB0012345', ''),)),
    ('Used Knowledge article KB1.\nKnowledge article KB1: Real Title', (('KB1', 'Real Title'),)),
    ('Knowledge article KB3:\n  Next line title', (('KB3', 'Next line title'),)),
    ('Knowledge article KB4\nNext line title', (('KB4', 'Next line title'),)),
    ('Knowledge article KB5: Title\rnext note line', (('KB5', 'Title'),)),
])
def test_kb_title_follows_a_colon_or_a_line_break(notes, want):
    assert knowledge_articles(notes) == want


def test_long_word_at_either_end_of_the_text_is_kept_whole():
    t = Tagger({'tags': {'k': 'keychain'}})
    assert t('keychain ' + 'z' * 70)[1]['k'] == 'keychain ' + 'z' * 70
    assert t('w' * 70 + ' keychain')[1]['k'] == 'w' * 70 + ' keychain'


def test_rule_categories_with_stray_spaces_still_match():
    from ticket_analysis.pipeline.classify import ThemeClassifier
    tc = ThemeClassifier({'Net': ['Wi-Fi '], 'Other app': ['Other']}, ['Other ', ' '],
                         [{'theme': 'Print', 'pattern': 'print'}], 'Unc')
    assert tc('Wi-Fi', 'printer down', '') == ('Net', 'category')
    assert tc('Other', 'printer down', '') == ('Print', 'keyword-short')
    assert PlatformClassifier([{'platform': 'mobile', 'categories': ['Mobile MDM ']}])('MacBook', 'Mobile MDM', '') \
        == 'mobile'


def test_trend_marks_partial_from_coverage_and_only_on_sides_given():
    days = pd.to_datetime(['2031-03-03', '2031-03-12', '2031-03-19'])
    df = pd.DataFrame({'Created': days, 'week': days.to_period('W-SUN').start_time})
    # Coverage starts mid-week: that week is partial even with no start or end.
    t = M.trend(df, 'week', ranges=[(dt.date(2031, 3, 5), dt.date(2031, 3, 23))])
    assert t['partial'].tolist() == [True, False, False]
    # Start only: the last week is not cut short.
    t = M.trend(df, 'week', start='2031-03-03')
    assert not t['partial'].any()


def test_tag_matrix_keeps_a_theme_without_tags():
    df = pd.DataFrame({'theme': ['A', 'A', 'B'], 'tags': [('x',), (), ()]})
    m = M.tag_matrix(df)
    assert m.index.tolist() == ['A', 'B'] and m.loc['B', 'x'] == 0.0


def test_analyze_without_evidence_tags_the_same(raw, package_rules):
    from ticket_analysis.pipeline.run import analyze
    head = raw.head(1500)
    full, _ = analyze(head, package_rules, evidence=True)
    fast, _ = analyze(head, package_rules)
    assert fast['tags'].equals(full['tags']) and fast['low_info'].equals(full['low_info'])
    assert full['tag_evidence'].map(bool).any() and 'tag_evidence' not in fast


def _with_cleaning(rules, fields):
    from ticket_analysis.pipeline.rules import rules_from_texts
    old = 'applies_to: [Work notes, Additional comments]'
    assert old in rules.texts['themes']
    return rules_from_texts(dict(rules.texts, themes=rules.texts['themes'].replace(old, f'applies_to: {fields}')))


@pytest.mark.parametrize('fields', ['[Work notes, Additional comments]', '[Work notes, Additional comments, Close notes]',
                                    '[Close notes]'])
def test_snippets_built_later_are_the_ones_analyze_builds(raw, package_rules, fields):
    """tag_evidence rebuilds the text tagged, cleaned fields included, from the columns analyze keeps."""
    from ticket_analysis.pipeline.run import analyze, tag_evidence
    rules = _with_cleaning(package_rules, fields)
    head = raw.head(1500)
    full, _ = analyze(head, rules, evidence=True)
    fast, _ = analyze(head, rules)
    assert tag_evidence(fast, rules) == full['tag_evidence'].tolist()
    # One row on its own, as the explorer asks for it.
    i = fast.index[fast['tags'].map(len) > 1][0]
    assert tag_evidence(fast.loc[i].to_frame().T, rules) == [full.loc[i, 'tag_evidence']]


def test_reanalysis_drops_what_other_rules_left(raw, package_rules):
    from ticket_analysis.pipeline.run import analyze
    wide = _with_cleaning(package_rules, '[Work notes, Additional comments, Close notes]')
    head = raw.head(300)
    first, _ = analyze(head, wide, evidence=True)
    assert 'clean_close_notes' in first
    again, _ = analyze(first, package_rules)
    assert 'clean_close_notes' not in again and 'tag_evidence' not in again
    # Either way round, the frame equals a fresh analysis, column order included.
    for before, after, ev in ((wide, package_rules, False), (package_rules, wide, True), (wide, wide, True)):
        old, _ = analyze(head, before, evidence=not ev)
        got, _ = analyze(M.add_repeat_flags(old), after, evidence=ev)
        fresh, _ = analyze(head, after, evidence=ev)
        assert got.drop(columns='repeat_30d').equals(fresh)
        assert [c for c in got.columns if c != 'repeat_30d'] == list(fresh.columns)


def test_top_assets_lists_themes_for_the_assets_it_keeps(analyzed):
    df = M.add_repeat_flags(analyzed[0])
    got = M.top_assets(df, 10)
    d = df[df['asset_id'] != '']
    for r in got.itertuples():
        counts = d.loc[d['asset_id'] == r.asset_id, 'theme'].value_counts()
        assert r.themes == '; '.join(f'{k} ({v})' for k, v in counts.items())
        assert r.tickets == counts.sum()
    assert list(got.columns) == ['asset_id', 'model', 'tickets', 'themes', 'first', 'last']
    assert got['tickets'].is_monotonic_decreasing
