"""themes.yaml theme_groups: sets of themes counted together on Overview, Focus and in the exports."""
import io

import openpyxl
import pytest

from ticket_analysis.export.common import ExportContext
from ticket_analysis.export.findings import findings_report
from ticket_analysis.export.static_html import build_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline import focus as F
from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.rules import RulesError, rules_from_texts

from .conftest import APP_TIMEOUT, app_screen

IDENTITY = 'Identity and sign-in'


def _with_groups(rules, block: str):
    text = rules.texts['themes']
    start = text.index('theme_groups:')
    end = text.index('\n\n', start)
    return rules_from_texts(dict(rules.texts, themes=text[:start] + block + text[end:]))


def test_the_shipped_rules_group_the_sign_in_themes(package_rules):
    assert package_rules.theme_groups == {IDENTITY: [
        'FileVault recovery & password sync', 'Smart card login & exemptions', 'Keychain, SSO & certificates',
        'Account lockout & password reset']}


@pytest.mark.parametrize('block, message', [
    ('theme_groups: [Backup]', 'themes.yaml theme_groups: expected a mapping, got list'),
    ('theme_groups:\n  Backup: [Backup]', "theme_groups.Backup: 'Backup' is also a theme"),
    ('theme_groups:\n  Kit: [Back up]', "theme_groups.Kit: 'Back up' is not a theme in the rules; did you mean "
                                         "'Backup'?"),
    ('theme_groups:\n  A: [Backup]\n  B: [Backup]', "theme_groups.B: 'Backup' is already in group 'A'"),
    ('theme_groups:\n  Kit: []', 'theme_groups.Kit: list at least one theme'),
    ('theme_groups:\n  2031: [Backup]', 'group name 2031 must be non-empty text'),
    ('theme_groups:\n  Kit for jane.doe@example.com: [Backup]', 'would stop the findings report and the snapshot'),
])
def test_a_group_that_would_miscount_or_break_an_export_is_refused(package_rules, block, message):
    with pytest.raises(RulesError) as e:
        _with_groups(package_rules, block)
    assert message in str(e.value)


def test_a_group_table_adds_up_its_themes_and_lists_an_empty_group(analyzed, package_rules):
    mac = M.add_repeat_flags(analyzed[0])
    mac = mac[mac['platform'] == 'macOS']
    groups = {**package_rules.theme_groups, 'Quiet': ['Backup']}
    got = M.group_table(mac[mac['theme'] != 'Backup'], groups).set_index('group')
    themes = M.theme_table(mac).set_index('theme')
    members = package_rules.theme_groups[IDENTITY]
    row = got.loc[IDENTITY]
    assert row['tickets'] == themes.loc[members, 'tickets'].sum()
    assert row['share'] == round(row['tickets'] / (mac['theme'] != 'Backup').sum(), 3)
    assert row['themes'].split('; ')[0] == f'{themes.loc[members, "tickets"].idxmax()} ' \
                                           f'({themes.loc[members, "tickets"].max()})'
    assert got.loc['Quiet', 'tickets'] == 0 and got.loc['Quiet', 'themes'] == 'Backup (0)'
    assert list(got.index) == [IDENTITY, 'Quiet']


def test_focus_says_what_each_group_holds_and_where_its_items_rank(analyzed, package_rules):
    out = M.add_repeat_flags(analyzed[0])
    mac = out[out['platform'] == 'macOS']
    listed = F.focus(out, out, package_rules, end=out['Created'].max().date(), top=10)
    members = package_rules.theme_groups[IDENTITY]
    ranks = listed.loc[listed['theme'].isin(members), 'rank'].tolist()
    assert len(ranks) >= 2
    n = mac['theme'].isin(members).sum()
    line, = F.group_lines(listed, mac, package_rules.theme_groups)
    assert line == (f'{IDENTITY}: {n:,} tickets ({n / len(mac):.0%} of Mac tickets) across 4 themes; its items in '
                    f'this list rank {", ".join(map(str, ranks[:-1]))} and {ranks[-1]}.')
    line, = F.group_lines(listed.head(0), mac, package_rules.theme_groups)
    assert line.endswith('none of its items is in this list.')


def test_every_export_carries_the_groups_and_none_without_them(analyzed, package_rules):
    out, info = analyzed
    ctx = ExportContext.build(M.add_repeat_flags(out), info, package_rules)
    line, = F.group_lines(ctx.focus(), ctx.mac, package_rules.theme_groups)
    assert f'Theme groups:\n\n- {line}' in findings_report(ctx)
    html = build_snapshot(ctx)
    assert '<summary>Theme groups</summary>' in html and line.replace('&', '&amp;') in html
    wb = openpyxl.load_workbook(io.BytesIO(build_workbook(ctx)))
    assert wb['Theme groups']['A2'].value == IDENTITY

    bare = _with_groups(package_rules, '')
    ctx = ExportContext.build(M.add_repeat_flags(out), info, bare)
    assert bare.theme_groups == {}
    assert 'Theme groups' not in findings_report(ctx) + build_snapshot(ctx)
    assert 'Theme groups' not in openpyxl.load_workbook(io.BytesIO(build_workbook(ctx))).sheetnames


def test_overview_and_focus_show_the_groups():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any('**Theme groups**' in m.value for m in at.markdown)
    assert any(IDENTITY in set(d.value.iloc[:, 0]) for d in at.dataframe)
    at.session_state['_screen'] = 'focus'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    from ticket_analysis.app.state import md
    assert any(c.value.startswith('**Theme groups**') and md(f'{IDENTITY}: ') in c.value for c in at.caption)


def test_a_group_drill_opens_the_tickets_of_its_themes(analyzed, package_rules):
    import streamlit as st

    from ticket_analysis.app.screens.explorer import apply_drill
    df = analyzed[0]
    st.session_state['rules'] = package_rules
    try:
        got = apply_drill(df, {'group': IDENTITY})
        assert set(got['theme']) == set(package_rules.theme_groups[IDENTITY])
        assert len(got) == df['theme'].isin(package_rules.theme_groups[IDENTITY]).sum()
        assert apply_drill(df, {'group': 'No such group'}).empty
    finally:
        st.session_state.pop('rules', None)
