"""Unit behaviour of cleaning, tagging, platform detection, metrics and releases."""
import datetime as dt

import pandas as pd
import pytest

from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.classify import PlatformClassifier
from ticket_analysis.pipeline.clean import Cleaner, find_template_lines
from ticket_analysis.pipeline.releases import breakdown, business_days, phase_days, release_impact, windows_for
from ticket_analysis.pipeline.tags import Tagger, knowledge_articles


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
    assert not pairing['tag_evidence'].map(lambda e: 'Repair the problem' in e['smartcard_pairing']).any()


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


def test_tag_evidence_snippet(analyzed):
    out, _ = analyzed
    row = out[out['tags'].map(lambda t: 'filevault_recovery' in t)].iloc[0]
    assert 'filevault_recovery' in row['tag_evidence']
    assert len(row['tag_evidence']['filevault_recovery']) < 200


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


def test_contact_email_line_is_not_outlook(package_rules):
    from ticket_analysis.pipeline.subthemes import SubthemeClassifier
    s = SubthemeClassifier(package_rules.subthemes)
    m365 = 'Microsoft 365 apps on Mac'
    assert s.subtheme(m365, 'Word crashes on open', 'Office app fails.\nEmail: a@example.com') == 'Office apps'
    assert s.subtheme(m365, 'Cannot send email', '') == 'Outlook'


def test_contact_email_line_does_not_pick_theme(package_rules):
    from ticket_analysis.pipeline.classify import ThemeClassifier, mobile_classifier
    from ticket_analysis.pipeline.subthemes import SubthemeClassifier
    contact = 'Fans are loud and apps hang.\nCallback: (555) 012-3456  Email: user001@example.com'
    theme, _ = ThemeClassifier.from_rules(package_rules.themes)('Other', 'Laptop running slow', contact)
    assert theme != 'Microsoft 365 apps on Mac'
    mob, _ = mobile_classifier(package_rules.mobile)('Mobile MDM', 'Device not working', contact)
    assert mob != 'Mail & chat apps'
    s = SubthemeClassifier(package_rules.subthemes)
    assert s.subtheme('Microsoft 365 apps on Mac', 'Emails stuck in outbox', 'Mail is not going out.') == 'Outlook'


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


@pytest.mark.parametrize('text', ['Email : a@x.com', 'E-mail address: a@x.com', 'Email - a@x.com',
                                  'Email: "A B" <a@x.com>', 'Email: N/A', 'Email: \nPhone: 555-0100', 'Voicemail full'])
def test_contact_label_forms_are_not_outlook(package_rules, text):
    from ticket_analysis.pipeline.subthemes import SubthemeClassifier
    s = SubthemeClassifier(package_rules.subthemes)
    assert s.subtheme('Microsoft 365 apps on Mac', 'Word crashes', text) == 'Office apps'


@pytest.mark.parametrize('short', ['Emails stuck in outbox', 'email: bounce errors', 'e-mail not syncing'])
def test_email_subjects_are_outlook(package_rules, short):
    from ticket_analysis.pipeline.subthemes import SubthemeClassifier
    assert SubthemeClassifier(package_rules.subthemes).subtheme('Microsoft 365 apps on Mac', short, '') == 'Outlook'
