"""Repeat assets per theme and sub-theme (onsite 3.7) and expected evidence per theme (onsite 3.8)."""
import io

import openpyxl
import pandas as pd
import pytest

from ticket_analysis.export.common import ExportContext
from ticket_analysis.export.findings import findings_report
from ticket_analysis.export.methodology import methodology_note
from ticket_analysis.export.static_html import build_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline import focus as F
from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.rules import RulesError, rules_from_texts

from .conftest import APP_TIMEOUT, app_screen

LOCKOUT = 'Account lockout & password reset'


def _rows(theme, sub, assets, tags=()):
    """One ticket per asset listed, so an asset named twice has two tickets."""
    return pd.DataFrame({'Number': [f'INC{theme[:2]}{sub}{i}' for i in range(len(assets))], 'theme': theme,
                         'subtheme': sub, 'asset_id': list(assets), 'tags': [list(tags)] * len(assets),
                         'low_info': False, 'platform': 'macOS'})


# Ground truth: in Kit, X has 3 tickets in a1 and 1 in a2, Y 2 in a1, W 2 in a2, Z 1; two tickets have no asset.
KNOWN = pd.concat([_rows('Kit', 'a1', ['X', 'X', 'X', 'Y', 'Y', 'Z', '']), _rows('Kit', 'a2', ['X', 'W', 'W', '']),
                   _rows('Other', 'b1', ['X', 'V'])], ignore_index=True)


def test_repeat_assets_count_known_repeats_per_theme_and_subtheme():
    got = M.repeat_assets(KNOWN)
    assert got.to_dict('records') == [
        # X has 4 Kit tickets, Y and W 2 each, Z 1: 4 assets, 3 with 2 or more (8 tickets), 1 with 3 or more.
        {'theme': 'Kit', 'subtheme': M.WHOLE_THEME, 'assets': 4, 'assets_2plus': 3, 'assets_3plus': 1,
         'repeat_tickets': 8},
        {'theme': 'Kit', 'subtheme': 'a1', 'assets': 3, 'assets_2plus': 2, 'assets_3plus': 1, 'repeat_tickets': 5},
        {'theme': 'Kit', 'subtheme': 'a2', 'assets': 2, 'assets_2plus': 1, 'assets_3plus': 0, 'repeat_tickets': 2},
        # X's ticket in Other is its only one there: a repeat is the same fault coming back, not the same device.
        {'theme': 'Other', 'subtheme': M.WHOLE_THEME, 'assets': 2, 'assets_2plus': 0, 'assets_3plus': 0,
         'repeat_tickets': 0},
        {'theme': 'Other', 'subtheme': 'b1', 'assets': 2, 'assets_2plus': 0, 'assets_3plus': 0,
         'repeat_tickets': 0}]
    assert M.repeat_assets(KNOWN[KNOWN['asset_id'] == '']).empty


def test_repeat_and_lacks_drills_narrow_to_the_counted_tickets():
    from ticket_analysis.app.screens.explorer import apply_drill, drill_text
    got = apply_drill(KNOWN, {'theme': 'Kit', 'repeat': 2})
    assert sorted(got['asset_id']) == ['W', 'W', 'X', 'X', 'X', 'X', 'Y', 'Y']
    # Counted after the sub-theme narrows: X has one a2 ticket, so only W's two are left.
    assert sorted(apply_drill(KNOWN, {'theme': 'Kit', 'subtheme': 'a2', 'repeat': 2})['asset_id']) == ['W', 'W']
    tagged = pd.concat([_rows('T', 's', ['A', 'B'], ['account_unlock']), _rows('T', 's', ['C'])], ignore_index=True)
    assert list(apply_drill(tagged, {'lacks': 'account_unlock'})['asset_id']) == ['C']
    assert drill_text({'theme': 'Kit', 'repeat': 2}) == ('Theme: Kit; Repeat assets: assets with 2 or more of these '
                                                          'tickets')
    assert drill_text({'lacks': 'account_unlock'}) == 'Lacks tag: account unlock'


def test_a_known_share_lacking_an_expected_tag_is_reported_as_missing():
    # 3 of 8 tickets carry the tag: 5 (62.5%) lack it; one more has no usable close note and the tag.
    df = pd.concat([_rows(LOCKOUT, 's', 'ABC', ['account_unlock']), _rows(LOCKOUT, 's', 'DEFGH'),
                    _rows('Backup', 'b', 'IJ')], ignore_index=True)
    df.loc[0, 'low_info'] = True
    exp = {LOCKOUT: ['account_unlock']}
    assert M.expected_gaps(df, exp).to_dict('records') == [
        {'theme': LOCKOUT, 'tag': 'account_unlock', 'tickets': 8, 'missing': 5, 'missing_share': 0.625}]
    gaps = M.documentation_gaps(df, exp).set_index('theme')
    assert gaps.loc[LOCKOUT, 'lacking_expected'] == 0.625 and gaps.loc[LOCKOUT, 'documentation_gap'] == 0.75
    assert gaps.loc[LOCKOUT, 'most_missed'] == 'account_unlock' and gaps.loc[LOCKOUT, 'most_missed_share'] == 0.625
    # A theme that expects nothing is ranked on its close notes alone.
    assert pd.isna(gaps.loc['Backup', 'lacking_expected']) and gaps.loc['Backup', 'documentation_gap'] == 0
    assert list(gaps.index) == [LOCKOUT, 'Backup']


def test_the_synthetic_lockout_gap_is_one_minus_its_tag_rate(analyzed, package_rules):
    out = analyzed[0]
    assert package_rules.expected_tags == {LOCKOUT: ['account_unlock']}
    rate = M.tag_rates(out[out['theme'] == LOCKOUT]).set_index('tag').loc['account_unlock', 'rate']
    got = M.expected_gaps(out, package_rules.expected_tags).iloc[0]
    assert got['missing_share'] == pytest.approx(1 - rate, abs=0.001)


def _with_expected(rules, block: str):
    text = rules.texts['tags']
    start = text.index('expected_tags:')
    end = text.index('\n\n', start)
    return rules_from_texts(dict(rules.texts, tags=text[:start] + block + text[end:]))


@pytest.mark.parametrize('block, message', [
    ('expected_tags: [account_unlock]', 'tags.yaml expected_tags: expected a mapping, got list'),
    ('expected_tags:\n  Back up: [account_unlock]', "expected_tags.Back up: 'Back up' is not a theme in the rules; "
                                                    "did you mean 'Backup'?"),
    ('expected_tags:\n  Backup: [acount_unlock]', "expected_tags.Backup: 'acount_unlock' is not a tag in tags.yaml; "
                                                  "did you mean 'account_unlock'?"),
    ('expected_tags:\n  Backup: []', 'expected_tags.Backup: list at least one tag'),
    ('expected_tags:\n  Backup: account_unlock', 'expected_tags.Backup: list at least one tag'),
    ('expected_tags:\n  Backup: [reimage, reimage]', 'expected_tags.Backup: a tag is listed more than once'),
])
def test_an_expected_tag_that_could_not_be_measured_is_refused(package_rules, block, message):
    with pytest.raises(RulesError) as e:
        _with_expected(package_rules, block)
    assert message in str(e.value)


def test_expected_tags_may_name_a_platform_theme_or_be_left_out(package_rules):
    mobile = package_rules.themes['platform_theme']['mobile']
    assert _with_expected(package_rules, f"expected_tags:\n  '{mobile}': [no_response]").expected_tags == \
        {mobile: ['no_response']}
    assert _with_expected(package_rules, '').expected_tags == {}


def test_focus_items_and_every_export_carry_the_repeat_and_gap_lines(analyzed, package_rules):
    out, info = analyzed
    ctx = ExportContext.build(M.add_repeat_flags(out), info, package_rules, focus_top=20)
    f = ctx.focus()
    lock = f[f['theme'] == LOCKOUT].iloc[0].to_dict()
    t = ctx.mac[ctx.mac['theme'] == LOCKOUT]
    w = M.repeat_assets(t).iloc[0]
    share = M.expected_gaps(t, package_rules.expected_tags).iloc[0]['missing_share']
    assert lock['evidence'] == [
        f'Repeat assets: {w["assets_2plus"]:,} assets had 2 or more of its tickets ({w["repeat_tickets"]:,} tickets), '
        f'{w["assets_3plus"]:,} had 3 or more',
        f'Notes lack an expected tag: account unlock in {share:.0%} of its tickets']
    # Only the lockout theme expects a tag.
    assert all(not any(x.startswith('Notes lack') for x in ev) for th, ev in zip(f['theme'], f['evidence'])
               if th != LOCKOUT)
    report = findings_report(ctx)
    # A list under the main evidence line in the report and the snapshot.
    assert f'- {lock["evidence"][0]}.\n- {lock["evidence"][1]}.' in report
    assert f'<ul class="evidence"><li>{lock["evidence"][0]}.</li><li>{lock["evidence"][1]}.</li>' \
        in build_snapshot(ctx)
    wb = openpyxl.load_workbook(io.BytesIO(build_workbook(ctx)))
    assert {'Repeat assets', 'Documentation gaps', 'Expected tags'} <= set(wb.sheetnames)
    assert [c.value for c in wb['Expected tags'][2]] == [LOCKOUT, 'account unlock', len(t), int(
        round(share * len(t))), share]
    gaps = [[c.value for c in row] for row in wb['Documentation gaps'].iter_rows(min_row=2)]
    assert any(row[0] == LOCKOUT and 'account unlock' in row for row in gaps)
    head = [c.value for c in wb['Focus'][1]]
    cell = wb['Focus'].cell(row=lock['rank'] + 1, column=head.index('more_evidence') + 1)
    assert lock['evidence'][1] in cell.value
    # Several lines wrap, and the column is as wide as the longest line, not the whole cell.
    assert '\n' in cell.value and cell.alignment.wrap_text
    col = wb['Focus'].column_dimensions[cell.column_letter].width
    assert col <= max(len(x) for x in cell.value.split('\n')) + 2 or col == 60
    note = methodology_note(ctx)
    assert 'Repeat assets: assets with two or more tickets in the same theme' in note
    assert f'Expected tags: {LOCKOUT}: account unlock.' in note
    assert '8. More evidence for each item, inside the analysis window. Repeat assets:' in note


def test_no_expected_tags_leaves_the_sheet_and_lines_out(analyzed, package_rules):
    out, info = analyzed
    bare = _with_expected(package_rules, '')
    ctx = ExportContext.build(M.add_repeat_flags(out), info, bare)
    assert not any(x.startswith('Notes lack') for ev in ctx.focus()['evidence'] for x in ev)
    wb = openpyxl.load_workbook(io.BytesIO(build_workbook(ctx)))
    assert 'Expected tags' not in wb.sheetnames and 'Documentation gaps' in wb.sheetnames
    assert 'Expected tags: none.' in methodology_note(ctx)


def _in_window(at, theme):
    df, (start, end) = at.session_state['data'], at.session_state['window']
    day = df['Created'].dt.date
    return df[(df['theme'] == theme) & (day >= start) & (day <= end)]


def _explorer_count(at):
    text = next(m.value for m in at.markdown if 'Select a row to read' in m.value)
    return int(text.split('**')[1].replace(',', ''))


def test_theme_detail_counts_repeat_assets_and_opens_them():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('theme_detail', {'td_theme_value': LOCKOUT}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    ra = M.repeat_assets(_in_window(at, LOCKOUT))
    w = ra.iloc[0]
    assert any(m.value.startswith(f'**{w["assets_2plus"]:,}** of {w["assets"]:,} assets had 2 or more tickets here')
               for m in at.markdown)
    subs = next(d.value for d in at.dataframe if 'assets_2plus' in d.value.columns)
    assert list(subs['subtheme']) == list(ra.loc[(ra.index > 0) & (ra['assets_2plus'] > 0), 'subtheme'])
    at.button(key='td_repeat_open').click().run()
    assert at.session_state['drill'] == {'theme': LOCKOUT, 'repeat': 2}
    at.session_state['_screen'] = 'explorer'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert _explorer_count(at) == w['repeat_tickets']


def test_theme_detail_shows_expected_evidence_and_overview_ranks_the_gaps():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('theme_detail', {'td_theme_value': LOCKOUT}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert 'Expected tags' in [s.value for s in at.subheader]
    gaps = next(d.value for d in at.dataframe if 'missing_share' in d.value.columns)
    want = M.expected_gaps(_in_window(at, LOCKOUT), {LOCKOUT: ['account_unlock']}).iloc[0]
    assert gaps.iloc[0]['tag'] == 'account unlock' and gaps.iloc[0]['missing'] == want['missing']
    at.session_state['td_expected_tbl'] = {'selection': {'rows': [0], 'columns': [], 'cells': []}}
    at.run()
    assert at.session_state['drill'] == {'lacks': 'account_unlock', 'theme': LOCKOUT}
    at.session_state['_screen'] = 'explorer'
    at.run()
    assert _explorer_count(at) == want['missing']

    at.session_state['_screen'] = 'overview'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert 'Documentation gaps' in [s.value for s in at.subheader]
    table = next(d.value for d in at.dataframe if 'documentation_gap' in d.value.columns)
    assert table['documentation_gap'].is_monotonic_decreasing
    row = table.set_index('theme').loc[LOCKOUT]
    # One decimal, as the gap beside it.
    assert row['most_missed'] == f'account unlock ({gaps_share(at, LOCKOUT):.1%})'
    assert list(table.columns[:3]) == ['theme', 'tickets', 'documentation_gap']
    # A theme that expects no tag shows a blank, not "None".
    assert (table.set_index('theme').drop(index=LOCKOUT)['lacking_expected'] == '').all()
    first = table.iloc[0]['theme']
    at.session_state['ov_gap_tbl'] = {'selection': {'rows': [0], 'columns': [], 'cells': []}}
    at.run()
    assert at.session_state['td_theme_value'] == first


def test_a_theme_without_expected_tags_says_where_they_are_set():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('theme_detail', {'td_theme_value': 'Backup'}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert 'Expected tags' not in [s.value for s in at.subheader]
    assert any('tags.yaml expected_tags names the tags' in c.value for c in at.caption)


def test_focus_cards_show_the_repeat_line():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(m.value.startswith('Repeat assets: ') for m in at.markdown)


def test_evidence_lines_say_nothing_when_there_is_nothing_to_say():
    r = {'theme': 'Kit', 'subtheme': 'a2'}
    ra = M.repeat_assets(KNOWN)
    other = KNOWN[KNOWN['theme'] == 'Other']
    assert F.evidence({'theme': 'Other', 'subtheme': ''}, other, ra, {}, {}) == []
    a2 = KNOWN[KNOWN['subtheme'] == 'a2']
    assert F.evidence(r, a2, ra, {}, {}) == ['Repeat assets: 1 asset had 2 or more of its tickets (2 tickets), 0 had '
                                             '3 or more']
    tagged = other.assign(tags=[['reimage']] * len(other))
    assert F.evidence({'theme': 'Other', 'subtheme': ''}, tagged, M.repeat_assets(tagged), {'Other': ['reimage']},
                      {}) == []


def _sited(n, site, group, theme='Kit', sub='a1'):
    return _rows(theme, sub, [f'{site}{group}{i}' for i in range(n)]).assign(**{'Location': site,
                                                                                 'Assignment Group': group})


def test_a_site_holding_most_of_an_item_is_named_and_the_fleet_majority_is_not():
    # Kit: 12 of its 20 tickets at Site C, which has 12 of the 100 Mac tickets (12%): 60% is 5 times that.
    mac = pd.concat([_sited(12, 'Site C', 'Desk'), _sited(8, 'Site A', 'Desk'),
                     _sited(80, 'Site A', 'Desk', theme='Other', sub='b1')], ignore_index=True)
    kit = mac[mac['theme'] == 'Kit']
    assert F.concentration(kit, F.shares(mac)) == [
        'Concentrated at one site: Site C has 12 of its tickets (60%), against 12% of all Mac tickets']
    assert F.concentration(kit, F.shares(mac), 'all tickets')[0].endswith('against 12% of all tickets')
    # The service desk takes every ticket: a group that is the whole fleet says nothing about the item.
    assert not any('assignment group' in x for x in F.concentration(kit, F.shares(mac)))
    # Under the ticket floor nothing is said, however lopsided.
    small = pd.concat([_sited(9, 'Site C', 'Desk'), _sited(91, 'Site A', 'Desk', theme='Other', sub='b1')],
                      ignore_index=True)
    assert F.concentration(small[small['theme'] == 'Kit'], F.shares(small)) == []
    r = {'theme': 'Kit', 'subtheme': ''}
    assert F.evidence(r, kit, M.repeat_assets(mac), {}, F.shares(mac))[-1].startswith(
        'Concentrated at one site: Site C')


def gaps_share(at, theme):
    s, e = at.session_state['window']
    d = at.session_state['data']
    mac = d[(d['platform'] == 'macOS') & (d['Created'] >= pd.Timestamp(s))
            & (d['Created'] < pd.Timestamp(e) + pd.Timedelta(days=1))]
    exp = at.session_state['rules'].expected_tags if 'rules' in at.session_state else None
    from ticket_analysis.app import state
    g = M.documentation_gaps(mac, exp or state.current_rules().expected_tags).set_index('theme')
    return g.loc[theme, 'most_missed_share']


def test_each_focus_evidence_line_opens_the_tickets_it_counts(analyzed, package_rules):
    import re
    from ticket_analysis.app.screens.explorer import apply_drill
    out = M.add_repeat_flags(analyzed[0])
    seen = set()
    for by in ('theme', 'subtheme'):
        ctx = ExportContext.build(out, analyzed[1], package_rules, focus_by=by, focus_top=40)
        window = ctx.df
        for r in ctx.focus().to_dict('records'):
            assert len(r['evidence']) == len(r['evidence_open'])
            for text, extra in zip(r['evidence'], r['evidence_open']):
                got = apply_drill(window, {'theme': r['theme'], 'subtheme': r['subtheme'] or None,
                                           'platform': 'macOS', **extra})
                if text.startswith('Repeat assets'):
                    # "(N tickets)" is the tickets on assets with 2 or more.
                    assert len(got) == int(re.search(r'\(([\d,]+) tickets?\)', text)[1].replace(',', ''))
                    seen.add('repeat')
                elif text.startswith('Concentrated'):
                    assert len(got) == int(re.search(r' has ([\d,]+) of its', text)[1].replace(',', ''))
                    seen.add(next(iter(extra)))
                elif text.startswith('Notes lack'):
                    assert extra['lacks'].replace('_', ' ') in text and len(got) > 0
                    seen.add('lacks')
    assert {'repeat', 'lacks'} <= seen
    # A site and a group are told apart in the drill.
    mac = pd.concat([_sited(12, 'Site C', 'Desk'), _sited(8, 'Site A', 'Desk'),
                     _sited(80, 'Site A', 'Desk', theme='Other', sub='b1')], ignore_index=True)
    assert F.concentration_items(mac[mac['theme'] == 'Kit'], F.shares(mac))[0][1] == {'site': 'Site C'}


def test_the_focus_card_opens_an_evidence_line():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    ev = [b for b in at.button if b.key and b.key.startswith('fo_ev_')]
    assert ev
    ev[0].click().run()
    drill = at.session_state['drill']
    assert drill['platform'] == 'macOS' and set(drill) & {'repeat', 'lacks', 'site', 'agroup'}


def test_spot_check_marks_count_only_tickets_that_kept_their_theme(analyzed):
    out = analyzed[0]
    kw = out[out['theme_basis'].str.startswith('keyword')].head(4)
    keys = [(r['Number'], r['Short description'], r['theme'], r['subtheme']) for _, r in kw.iterrows()]
    theme = keys[0][2]
    marks = {keys[0]: 'right', keys[1]: 'wrong', keys[2]: 'unmarked',
             # Judged under a theme the ticket no longer has: other rules were judged.
             (keys[3][0], keys[3][1], 'Moved away', keys[3][3]): 'right',
             # Not loaded now.
             ('INC_NOT_LOADED', 'x', theme, ''): 'right'}
    got = F.spot_results(out, marks)
    want: dict = {}
    for k, m in ((keys[0], 'right'), (keys[1], 'wrong')):
        right, n = want.get(k[2], (0, 0))
        want[k[2]] = (right + (m == 'right'), n + 1)
    assert got == want
    # Other files put the same tickets at other row labels, as next month's export added to this one does.
    assert F.spot_results(out.iloc[::-1].reset_index(drop=True), marks) == want
    if keys[1][2] == theme:
        assert F.spot_line(theme, got) == 'Spot-check of its theme: 1 of 2 tickets marked right (50%)'
    assert F.spot_line('Nothing marked', got) == ''


def test_the_findings_report_carries_a_spot_check_and_the_focus_card_opens_one(analyzed, package_rules):
    out, info = analyzed
    first = ExportContext.build(M.add_repeat_flags(out), info, package_rules).focus().iloc[0]['theme']
    ctx = ExportContext.build(M.add_repeat_flags(out), info, package_rules, spot={first: (9, 10)})
    assert 'Spot-check of its theme: 9 of 10 tickets marked right (90%).' in findings_report(ctx)
    assert 'Spot-check of its theme: 9 of 10 tickets marked right (90%).' in build_snapshot(ctx)
    assert 'No spot-check marks' not in methodology_note(ctx)
    # Built in the app with no marks, against the command line, which reads none.
    assert 'No spot-check marks for these files.' in methodology_note(ExportContext.build(
        M.add_repeat_flags(out), info, package_rules, spot={}))
    assert 'Spot-check results are not included: the command line does not read the marks.' in methodology_note(
        ExportContext.build(M.add_repeat_flags(out), info, package_rules))

    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    spot = [b for b in at.button if b.key and b.key.startswith('fo_spot_')]
    assert spot
    rank = int(spot[0].key.rsplit('_', 1)[1])
    spot[0].click().run()
    from ticket_analysis.app.screens.rule_tuning import TABS
    assert at.session_state['rt_tab_value'] == TABS[3]
    theme = at.session_state['spot_theme_value']
    at.session_state['_screen'] = 'rule_tuning'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.selectbox(key='spot_theme').value == theme
    assert rank >= 1
    # The figure the card will show is on the screen it opened.
    next(b for b in at.button if b.label == 'Mark the unmarked ones right').click().run()
    right, n = F.spot_results(at.session_state['data'], at.session_state['spot_marks'])[theme]
    m = {x.label: x for x in at.metric}['This theme, every sample']
    assert (m.value, m.delta) == (f'{right / n:.0%}', f'{right} right of {n} marked') and n > 0
