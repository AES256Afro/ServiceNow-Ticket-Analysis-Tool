"""Focus ranking, playbook plays, their validation and the findings report."""
import datetime as dt
import io

import pandas as pd
import pytest
import yaml

from ticket_analysis.__main__ import main
from ticket_analysis.export.common import ExportContext
from ticket_analysis.export.findings import findings_report
from ticket_analysis.export.methodology import methodology_note
from ticket_analysis.export.static_html import SnapshotPrivacyError, build_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline import focus as F
from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.rules import RulesError, rules_from_texts
from ticket_analysis.pipeline.run import analyze

from .conftest import APP_TIMEOUT, app_screen


def _tickets(n, theme='Backup', sub='Backup', start='2031-06-01', every_days=1, tags=(), escalated=False,
             model='Standard Laptop', asset_prefix='A'):
    t0 = pd.Timestamp(start)
    return pd.DataFrame({
        'Number': [f'{asset_prefix}{theme[:3]}{sub[:3]}{i}' for i in range(n)],
        'Created': [t0 + pd.Timedelta(days=i * every_days, hours=9) for i in range(n)],
        'platform': 'macOS', 'theme': theme, 'subtheme': sub,
        'asset_id': [f'{asset_prefix}{i}' for i in range(n)],
        'model': model, 'escalated': escalated, 'reopens': 0, 'low_info': False,
        'tags': [list(tags)] * n, 'kb_articles': [[]] * n,
    })


def test_score_weights_escalation_and_skips_small_problems():
    df = pd.concat([_tickets(20, 'Backup', 'Backup', escalated=True),
                    _tickets(30, 'Printing (Mac side)', 'Printing', asset_prefix='P'),
                    _tickets(F.MIN_TICKETS - 1, 'Other applications', 'Apps', asset_prefix='O')], ignore_index=True)
    p = F.problems(df, df, by='subtheme')
    assert list(p['subtheme']) == ['Backup', 'Printing']
    # 20 tickets, all escalated, no repeats, no growth figure (too few earlier tickets): 20 × 2 × 1 × 1.
    assert p.loc[0, 'score'] == 40.0 and p.loc[0, 'growth'] is None
    assert p.loc[1, 'score'] == 30.0
    assert p.loc[0, 'share'] == 0.37 and '(37% of Mac tickets)' in p.loc[0, 'why']
    assert list(p['rank']) == [1, 2]


def test_growth_compares_recent_days_with_the_period_before():
    # 42 tickets spread over the 84 earlier days (0.5 a day) and 28 in the last 28 days (1 a day): +100%.
    old = _tickets(42, start='2031-01-01', every_days=2)
    new = _tickets(28, start='2031-03-26', asset_prefix='B')
    df = pd.concat([old, new], ignore_index=True)
    p = F.problems(df, df, end=dt.date(2031, 4, 22), by='subtheme')
    assert p.loc[0, 'growth'] == 1.0
    # The factor is capped, so the score is 70 × 1.5.
    assert p.loc[0, 'score'] == 105.0
    assert 'up 100% in the last 28 days' in p.loc[0, 'why']


def test_model_lift_ignores_the_fleet_majority_model():
    df = pd.concat([_tickets(40, 'Backup', 'Backup', model='Standard Laptop'),
                    _tickets(10, 'Printing (Mac side)', 'Printing', model='Mini Desktop', asset_prefix='P')],
                   ignore_index=True)
    p = F.problems(df, df, by='subtheme').set_index('subtheme')
    assert p.loc['Backup', 'model_share'] == 1.0 and p.loc['Backup', 'model_lift'] == 1.25
    assert p.loc['Printing', 'model_lift'] == 5.0


def test_model_shares_count_tickets_with_no_model_on_both_sides():
    backup = _tickets(40, 'Backup', 'Backup', model='Standard Laptop')
    backup.loc[20:, 'model'] = ''
    df = pd.concat([backup, _tickets(10, 'Printing (Mac side)', 'Printing', model='Mini Desktop', asset_prefix='P')],
                   ignore_index=True)
    p = F.problems(df, df, by='subtheme').set_index('subtheme')
    # "of all Mac tickets": 10 of 50, not 10 of the 30 with a model.
    assert p.loc['Printing', 'model_fleet_share'] == 0.2 and p.loc['Printing', 'model_lift'] == 5.0
    assert p.loc['Backup', 'model_share'] == 0.5 and p.loc['Backup', 'model_fleet_share'] == 0.4
    assert p.loc['Backup', 'model_lift'] == 1.25


def _problem(**kw):
    base = {'theme': 'Backup', 'subtheme': 'Backup', 'tickets': 50, 'share': 0.1, 'escalation_rate': 0.4,
            'repeat_share': 0.1,
            'reopen_rate': 0.0, 'low_info_share': 0.0, 'growth': None, 'release': '', 'release_excess': 0,
            'top_tag': 'vpn_reinstall', 'model': 'Standard Laptop', 'model_share': 0.8, 'model_fleet_share': 0.7,
            'model_lift': 1.14, 'kb': '', 'tag_rates': {'vpn_reinstall': 0.6, 'reimage': 0.25}}
    base.update(kw)
    return base


def test_plays_match_on_tags_themes_and_measures():
    book = {'plays': [
        {'name': 'a', 'when': {'tag': ['reimage', 'vpn_reinstall'], 'min_tag_rate': 0.5}, 'suggest': '{tag} on {tag_rate}'},
        {'name': 'b', 'when': {'theme': 'Printing (Mac side)'}, 'suggest': 'never'},
        {'name': 'c', 'when': {'min_growth': 0.3}, 'suggest': 'never: no growth figure'},
        {'name': 'd', 'when': {'min_escalation_rate': 0.4}, 'suggest': '{escalation_rate} escalated'},
        {'name': 'e', 'suggest': 'any {tickets}', 'keeps': 'encryption on {item}', 'guidance': ['Doc A', 'Doc B']},
        {'name': 'f', 'suggest': 'cut: only three actions are shown'},
        {'name': 'g', 'kind': 'check', 'suggest': 'check one', 'guidance': 'Doc C'},
        {'name': 'h', 'kind': 'check', 'when': {'min_tickets': 500}, 'suggest': 'never: too few tickets'},
        {'name': 'i', 'kind': 'check', 'suggest': 'check two'},
        {'name': 'j', 'kind': 'check', 'suggest': 'cut: only two checks are shown'},
    ]}
    got = F.suggestions(_problem(), book)
    actions, checks = F.split(got)
    assert [s['text'] for s in actions] == ['vpn_reinstall on 60%', '40% escalated', 'any 50']
    assert [s['text'] for s in checks] == ['check one', 'check two']
    assert actions[2]['keeps'] == 'encryption on Backup' and actions[2]['guidance'] == ['Doc A', 'Doc B']
    assert checks[0]['guidance'] == ['Doc C'] and actions[0]['keeps'] == '' and actions[0]['guidance'] == []
    assert F.as_text(actions[2]) == 'any 50 Must keep: encryption on Backup Reference: Doc A; Doc B'


def test_a_missing_growth_figure_never_meets_a_growth_condition():
    # Mixed with real figures the column would hold NaN, which is not None and fails no comparison loudly.
    old = _tickets(42, start='2031-01-01', every_days=2)
    new = _tickets(28, start='2031-03-26', asset_prefix='B')
    few = _tickets(6, 'Printing (Mac side)', 'Printing', start='2031-04-10', asset_prefix='P')
    df = pd.concat([old, new, few], ignore_index=True)
    p = F.problems(df, df, end=dt.date(2031, 4, 22), by='subtheme').set_index('subtheme')
    assert p.loc['Backup', 'growth'] == 1.0 and p.loc['Printing', 'growth'] is None
    rising = {'plays': [{'name': 'r', 'when': {'min_growth': 0.3}, 'suggest': 'rising'}]}
    rows = {r['subtheme']: r for r in F.problems(df, df, end=dt.date(2031, 4, 22), by='subtheme').to_dict('records')}
    assert [s['text'] for s in F.suggestions(rows['Backup'], rising)] == ['rising']
    assert F.suggestions(rows['Printing'], rising) == []


def test_ranking_by_theme_pools_suggestions_from_its_largest_subthemes():
    df = pd.concat([_tickets(30, 'Backup', 'Restore', tags=('reimage',)),
                    _tickets(20, 'Backup', 'Schedule', asset_prefix='S'),
                    _tickets(12, 'Printing (Mac side)', 'Printing', asset_prefix='P')], ignore_index=True)
    book = {'plays': [
        {'name': 'tag', 'when': {'tag': 'reimage', 'min_tag_rate': 0.9}, 'suggest': '{tag_rate} of {item} reimaged'},
        {'name': 'sub', 'kind': 'check', 'when': {'subtheme': 'Schedule'}, 'suggest': 'check {item}'},
        {'name': 'theme', 'when': {'theme': 'Backup'}, 'suggest': '{tickets} in {item}'},
    ]}
    rules = type('R', (), {'release_list': [], 'playbook': book, 'expected_tags': {}})()
    f = F.focus(df, df, rules, by='theme')
    assert list(f['theme']) == ['Backup', 'Printing (Mac side)'] and list(f['subtheme']) == ['', '']
    backup = f.iloc[0]
    assert backup['tickets'] == 50 and backup['share'] == 0.806
    assert backup['drivers'] == [{'subtheme': 'Restore', 'tickets': 30, 'share': 0.6},
                                 {'subtheme': 'Schedule', 'tickets': 20, 'share': 0.4}]
    # 60% of the theme carries the tag, under the play's 90%, but all of its largest sub-theme does.
    assert [(s['source'], s['text']) for s in backup['suggestions']] == [
        ('Restore', '100% of Restore reimaged'), ('Schedule', 'check Schedule'), ('', '50 in Backup')]
    assert F.lead(backup['suggestions'][0]) == 'Restore (30 tickets). 100% of Restore reimaged'
    by_sub = F.focus(df, df, rules, by='subtheme')
    assert list(by_sub['subtheme']) == ['Restore', 'Schedule', 'Printing'] and by_sub.iloc[0]['drivers'] == []
    with pytest.raises(ValueError, match='by must be one of'):
        F.problems(df, df, by='asset')


def test_fill_only_replaces_known_names():
    out = F.fill('{tickets} {tickets.__class__} {unknown}', _problem(), '')
    assert out == '50 {tickets.__class__} {unknown}'


def _with_playbook(rules, text):
    return rules_from_texts(dict(rules.texts, playbook=text))


@pytest.mark.parametrize('play, message', [
    ({'name': 'x', 'when': {'theme': 'No such theme'}, 'suggest': 's'}, "'No such theme' is not a theme"),
    ({'name': 'x', 'when': {'subtheme': 'Nope'}, 'suggest': 's'}, "'Nope' is not a subtheme"),
    ({'name': 'x', 'when': {'tag': 'nope'}, 'suggest': 's'}, "'nope' is not a tag"),
    ({'name': 'x', 'when': {'min_escalation': 0.5}, 'suggest': 's'}, "unknown condition 'min_escalation'"),
    ({'name': 'x', 'when': {'min_tickets': 'ten'}, 'suggest': 's'}, 'must be a number'),
    ({'name': 'x', 'when': {'min_tag_rate': 0.5}, 'suggest': 's'}, 'min_tag_rate needs a tag'),
    ({'name': 'x', 'when': {'tag': 'reimage', 'min_tag_rate': 0}, 'suggest': 's'}, 'a share above 0 and at most 1'),
    ({'name': 'x', 'when': {'tag': 'reimage', 'min_tag_rate': 1.5}, 'suggest': 's'}, 'a share above 0 and at most 1'),
    ({'name': 'x', 'when': {'theme': []}, 'suggest': 's'}, 'name at least one theme'),
    ({'name': 'x', 'suggest': 'see {ticket}'}, 'unknown placeholder {ticket}'),
    ({'name': 'x', 'suggest': ''}, 'suggest must be non-empty text'),
    ({'name': 'x', 'suggest': 's', 'kind': 'idea'}, 'kind must be one of action, check'),
    ({'name': 'x', 'suggest': 's', 'keep': 'encryption'}, "unknown field 'keep'"),
    ({'name': 'x', 'suggest': 's', 'keeps': ''}, 'keeps must be non-empty text'),
    ({'name': 'x', 'suggest': 's', 'keeps': 'keep {encryption}'}, 'unknown placeholder {encryption} in keeps'),
    ({'name': 'x', 'suggest': 's', 'guidance': ['Doc', 7]}, 'guidance must be text or a list of texts'),
    # Policy wording the export privacy check would refuse the findings report and snapshot for.
    ({'name': 'x', 'suggest': 's', 'keeps': 'Password: never shared over chat or email.'},
     "\\('x'\\): keeps would stop the findings report and the snapshot: 'Password: never' reads as a disclosed "
     'password \\(leave out the colon, "is" or dash after the label\\)'),
    ({'name': 'x', 'suggest': 'Authorization: Kerberos only.'}, 'suggest would stop the findings report'),
    ({'name': 'x', 'suggest': 's', 'guidance': ['NIST SP 800-63B 5.1.1.2']},
     "guidance would stop .*'5.1.1.2' reads as an IP address \\(write a four-part version another way"),
    # The asset ID shape, and a label and value a line break kept apart until the export collapsed it.
    ({'name': 'x', 'suggest': 's', 'guidance': 'ISO-27001 A.8.32'},
     "guidance would stop .*'ISO-27001' reads as an asset ID \\(write the dash as a space"),
    ({'name': 'x', 'suggest': 's', 'keeps': 'The FileVault recovery key\nis FV2-escrowed in Jamf'},
     'keeps would stop the findings report'),
    # A near name is offered; a share written as a percentage says how to write it.
    ({'name': 'x', 'when': {'theme': 'Backups'}, 'suggest': 's'}, "'Backups' is not a theme in the rules; did you mean"),
    ({'name': 'x', 'when': {'tag': 'reimage', 'min_tag_rate': 50}, 'suggest': 's'}, r'\(0.5 means 50%\), got 50'),
])
def test_playbook_problems_are_named(package_rules, play, message):
    text = yaml.safe_dump({'version': package_rules.version, 'plays': [play]})
    with pytest.raises(RulesError, match=message.replace('{', r'\{').replace('}', r'\}')):
        _with_playbook(package_rules, text)


def test_asset_id_in_the_model_field_is_not_a_model(analyzed, package_rules):
    """An Asset cell with only the ID gives the ID as the model; Focus must not report it as hardware."""
    out, info = analyzed
    ids_only = out.assign(model=out['asset_id'].str.lower())
    f = F.focus(ids_only, ids_only, package_rules)
    assert (f['model'] == '').all()
    findings_report(ExportContext.build(ids_only, info, package_rules))   # no asset ID, so no privacy refusal


def test_focus_screen_reads_in_the_singular_for_one_ranked_theme(analyzed):
    """A tag filter can leave one theme with enough tickets to rank."""
    out, _ = analyzed
    counts = out[out['platform'] == 'macOS'].explode('tags').groupby('tags')['theme'].nunique()
    tag = counts[counts == 1].index[0]
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('focus', {'f_tag': [tag]}), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(c.value.startswith('The theme shown holds') for c in at.caption)
    assert any(e.label == 'The one ranked theme' for e in at.expander)


def test_findings_report_for_one_item_reads_in_the_singular(analyzed, package_rules):
    out, info = analyzed
    doc = findings_report(ExportContext.build(out, info, package_rules, focus_top=1))
    assert doc.startswith('# Mac helpdesk tickets: the top theme to address')
    assert '\nThe theme below holds ' in doc


def test_snapshot_follow_up_table_shows_theme_names_as_written(analyzed, package_rules):
    """A theme called like a column label (share) is a theme there: no "Share" header, no counts as percentages."""
    out, info = analyzed
    mac = out[out['platform'] == 'macOS']
    renamed = out.assign(theme=out['theme'].replace(mac['theme'].value_counts().index[0], 'share'))
    html = build_snapshot(ExportContext.build(renamed, info, package_rules))
    follow = html.split('Which theme follows which within 30 days', 1)[1].split('</table>', 1)[0]
    assert '<th scope="col" class="num">share</th>' in follow and '%' not in follow


def test_playbook_messages_name_the_play(package_rules):
    text = yaml.safe_dump({'version': package_rules.version, 'plays': [{'name': 'VPN reinstalls', 'suggest': ''}]})
    with pytest.raises(RulesError, match=r"plays\[0\] \('VPN reinstalls'\): suggest must be non-empty text"):
        _with_playbook(package_rules, text)


def test_exports_say_once_that_there_is_no_playbook(analyzed, package_rules):
    """Without playbook.yaml nothing was matched; "no play matches" on every item would say it was."""
    from ticket_analysis.export.methodology import methodology_note
    texts = {k: v for k, v in package_rules.texts.items() if k != 'playbook'}
    out, info = analyzed
    ctx = ExportContext.build(out, info, rules_from_texts(texts))
    for doc in (build_snapshot(ctx), findings_report(ctx), methodology_note(ctx)):
        assert doc.count(F.NO_PLAYBOOK) == 1 and F.NO_PLAY not in doc and 'plays in playbook.yaml' not in doc
        assert F.REFERENCE_NOTE not in doc


def test_focus_screen_without_a_playbook_does_not_describe_plays(package_rules):
    from streamlit.testing.v1 import AppTest
    texts = {k: v for k, v in package_rules.texts.items() if k != 'playbook'}
    at = AppTest.from_function(app_screen, args=('focus', {'rules': rules_from_texts(texts)}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert sum(F.NO_PLAYBOOK in i.value for i in at.info) == 1
    shown = ' '.join([m.value for m in at.markdown] + [c.value for c in at.caption])
    assert F.NO_PLAY not in shown and 'Each problem shows' not in shown and F.REFERENCE_NOTE not in shown
    assert 'How themes are ranked' in [e.label for e in at.expander]


def test_suggestions_note_counts_plays():
    assert F.suggestions_note({'plays': [{'name': 'a'}]}).startswith('Suggestions come from the 1 play (suggestion '
                                                                     'rules) in ')
    assert F.suggestions_note({'plays': []}).startswith('Suggestions come from the 0 plays (suggestion rules) in ')
    assert F.suggestions_note(None) == F.NO_PLAYBOOK


def test_snapshot_says_when_no_play_matches(analyzed, package_rules):
    out, info = analyzed
    html = build_snapshot(ExportContext.build(out, info, _with_playbook(
        package_rules, f"version: '{package_rules.version}'\nplays: []\n")))
    assert html.count(F.NO_PLAY) == F.TOP and 'the 0 plays (suggestion rules) in playbook.yaml' in html


def test_playbook_must_share_the_rules_version(package_rules):
    with pytest.raises(RulesError, match='disagree on version'):
        _with_playbook(package_rules, "version: 'other'\nplays: []\n")


def test_shipped_playbook_loads_and_fires(package_rules, analyzed):
    plays = package_rules.playbook['plays']
    assert len(plays) >= 10
    # Every action that touches a security control says what it must keep, and names where that comes from.
    assert sum(1 for p in plays if p.get('keeps')) >= 15 and all(p.get('guidance') for p in plays if p.get('keeps')
                                                                  if p.get('kind') != 'check')
    assert sum(1 for p in plays if p.get('kind') == 'check') >= 10
    out, _ = analyzed
    for by in F.LEVELS:
        f = F.focus(out, out, package_rules, by=by)
        assert len(f) == F.TOP
        kinds = [[s['kind'] for s in ss] for ss in f['suggestions']]
        assert all(k.count('action') <= F.MAX_ACTIONS and k.count('check') <= F.MAX_CHECKS for k in kinds)
        # Most of the top problems have a fix the desk keeps repeating, so most get a suggestion.
        assert sum(1 for k in kinds if k) >= F.TOP - 2
        assert sum(1 for k in kinds if 'check' in k) >= F.TOP // 2
    themes = F.focus(out, out, package_rules, by='theme')
    assert themes['share'].sum() > F.focus(out, out, package_rules, by='subtheme')['share'].sum()


def test_shipped_playbook_text_passes_the_export_privacy_check(package_rules, analyzed):
    """Every play, filled for every ranked group and led by every sub-theme name, must get through the check the
    snapshot and findings report run: a sub-theme such as "Forgot password" next to a figure can read as a
    disclosed password."""
    from ticket_analysis.pipeline.privacy import pii_in_text
    out, _ = analyzed
    rows = [r for by in F.LEVELS for r in F.problems(out, out, package_rules.release_list, by=by).to_dict('records')]
    names = sorted({F.item(r) for r in rows})
    def text(play, r, source):
        tag = F.play_matches(play, r) or ''
        refs = F._as_list(play.get('guidance'))
        return F.as_text({'source': source, 'tickets': r['tickets'], 'text': F.fill(play['suggest'], r, tag),
                          'keeps': F.fill(play.get('keeps', ''), r, tag), 'guidance': refs})
    for play in package_rules.playbook['plays']:
        # Each group's own figures, then each name in front of one group's text: the two ways text varies.
        for t in [text(play, r, '') for r in rows] + [text(play, rows[0], n) for n in names]:
            assert not pii_in_text(t), (play['name'], t, pii_in_text(t))
    for r in rows:
        assert not pii_in_text(r['why']), r['why']


def test_focus_without_a_playbook_ranks_without_suggestions(package_rules, analyzed):
    texts = {k: v for k, v in package_rules.texts.items() if k != 'playbook'}
    rules = rules_from_texts(texts)
    assert rules.playbook is None
    out, _ = analyzed
    for by in F.LEVELS:
        f = F.focus(out, out, rules, by=by)
        assert len(f) == F.TOP and f['suggestions'].map(len).sum() == 0


def test_exports_carry_the_focus_list(analyzed, package_rules):
    out, info = analyzed
    ctx = ExportContext.build(out, info, package_rules, start='2031-07-05', end='2031-12-31')
    html = build_snapshot(ctx)
    assert 'id="focus"' in html and '<ol class="focus">' in html
    assert 'What to work on first: top 10 themes' in html
    assert '<b>Must keep:</b>' in html and '<b>Reference:</b>' in html and 'Our own setup to check' in html
    sheet = pd.read_excel(io.BytesIO(build_workbook(ctx)), sheet_name='Focus')
    assert list(sheet['rank'][:3]) == [1, 2, 3]
    # A theme with a single sub-theme has no list: it would only repeat the theme.
    assert 'subtheme' not in sheet and sheet['largest_subthemes'].notna().sum() >= 7
    assert sheet['actions'].notna().sum() >= 8 and sheet['checks'].notna().sum() >= 5
    assert sheet['actions'].str.contains('Must keep: ').sum() >= 5
    by_sub = ExportContext.build(out, info, package_rules, start='2031-07-05', end='2031-12-31',
                                 focus_by='subtheme', focus_top=5)
    sheet = pd.read_excel(io.BytesIO(build_workbook(by_sub)), sheet_name='Focus')
    assert len(sheet) == 5 and 'subtheme' in sheet and 'largest_subthemes' not in sheet
    assert 'What to work on first: top 5 sub-themes' in build_snapshot(by_sub)
    with pytest.raises(ValueError, match='focus_by'):
        ExportContext.build(out, info, package_rules, focus_by='asset')


def test_findings_report_lists_evidence_actions_and_checks(analyzed, package_rules, raw):
    out, info = analyzed
    ctx = ExportContext.build(out, info, package_rules, start='2031-07-05', end='2031-12-31', focus_top=5)
    doc = findings_report(ctx)
    assert doc.startswith('# Mac helpdesk tickets: the top 5 themes to address')
    assert '2031-07-05 to 2031-12-31 (180 days)' in doc and f'Rules version: {package_rules.version}' in doc
    assert doc.count('\n## ') == 5 + 3   # five items, Summary, How this list was built, Before acting
    assert '- Suggestions come from the' in doc
    assert '### Suggested actions' in doc and '### Our own setup to check' in doc
    assert '    - Must keep: ' in doc and '    - Reference: ' in doc
    assert 'Largest sub-themes (share of this theme): ' in doc
    # Parentheses stay as written in the raw file: escaped, they showed as \( in mail and plain-text viewers.
    assert '% of Mac tickets)' in doc and '\\(' not in doc
    assert 'mobile and Windows tickets in the same window are out of scope)' in doc
    # Aggregates only: no incident number or asset ID from the export.
    assert not any(n in doc for n in raw['Number'].head(200))
    assert not any(a in doc for a in out['asset_id'].unique()[:200] if a)


def test_findings_report_refuses_personal_data_from_playbook_text(analyzed, package_rules):
    import dataclasses
    out, info = analyzed
    leaky = dict(package_rules.playbook, plays=[{'name': 'x', 'suggest': 'ask the owner of MAC-000001'}])
    ctx = ExportContext.build(out, info, dataclasses.replace(package_rules, playbook=leaky),
                              asset_ids={'MAC-000001'})
    with pytest.raises(SnapshotPrivacyError, match='^findings report blocked'):
        findings_report(ctx)


def test_counts_after_a_name_ending_in_digits_do_not_read_as_a_phone_number():
    from ticket_analysis.export.static_html import check_snapshot
    from ticket_analysis.pipeline.privacy import pii_in_text
    text = F.drivers_text([{'subtheme': 'Microsoft 365', 'tickets': 1296, 'share': 0.05},
                           {'subtheme': 'Office 2019', 'tickets': 12345, 'share': 0.5}])
    assert text == 'Microsoft 365 1,296 (5%), Office 2019 12,345 (50%)'
    assert not pii_in_text(text)
    check_snapshot(f'<p>{text}</p>')
    assert F.why(_problem(tickets=1296, top_tag_rate=0.6)).startswith('1,296 tickets')
    assert F.fill('{item} {tickets}', _problem(tickets=1296, subtheme='Microsoft 365'), '') == 'Microsoft 365 1,296'


def test_findings_report_with_nothing_to_rank(analyzed, package_rules):
    out, info = analyzed
    mobile = out[out['platform'] == 'mobile']
    doc = findings_report(ExportContext.build(mobile, info, package_rules))
    assert 'nothing is ranked' in doc and '## Summary' not in doc
    assert doc.startswith('# Mac helpdesk tickets: no themes ranked\n')
    one_day = findings_report(ExportContext.build(out, info, package_rules, start='2031-03-10', end='2031-03-10',
                                                  focus_by='subtheme'))
    assert '(1 day)' in one_day


def test_findings_report_with_a_password_word_in_a_lead(analyzed, package_rules):
    """The sub-theme "Keychain password prompts" leads a suggestion in this window. In bold, "prompts.**" read
    to the privacy check as a disclosed password and the whole report was refused."""
    out, info = analyzed
    doc = findings_report(ExportContext.build(out, info, package_rules, start='2031-12-18', end='2031-12-31',
                                              focus_top=30))
    assert 'Keychain password prompts (5 tickets). ' in doc and '**Keychain' not in doc


def test_cli_findings_and_last_days(tmp_path, capsys):
    export = 'synthetic_data/synthetic_export.xlsx'
    target = tmp_path / 'findings.md'
    assert main(['findings', '--export', export, '--out', str(target), '--last-days', '180', '--top', '5',
                 '--focus-by', 'subtheme']) == 0
    doc = target.read_text(encoding='utf-8')
    assert doc.startswith('# Mac helpdesk tickets: the top 5 sub-themes to address')
    assert '2031-07-05 to 2031-12-31 (180 days)' in doc
    assert main(['findings', '--export', export, '--out', str(target), '--last-days', '30',
                 '--end', '2031-06-30']) == 0
    assert '2031-06-01 to 2031-06-30 (30 days)' in target.read_text(encoding='utf-8')
    assert main(['findings', '--export', export, '--out', str(target), '--last-days', '30',
                 '--start', '2031-06-01']) == 2
    assert 'not both' in capsys.readouterr().err


st_testing = pytest.importorskip('streamlit.testing.v1')


def _markdown(at) -> str:
    return '\n'.join(m.value for m in at.markdown)


def test_focus_screen_ranks_themes_first_and_switches_to_subthemes():
    at = st_testing.AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    text = _markdown(at)
    assert '#### 1. Microsoft 365 apps on Mac' in text
    assert '**Suggested actions**' in text and '**Our own setup to check**' in text
    assert '**Must keep:**' in text and '**Reference:**' in text
    assert any('Largest sub-themes (share of this theme): ' in c.value for c in at.caption)
    assert any(c.value.startswith('The 10 shown hold 86% of Mac tickets') for c in at.caption)
    at.session_state['focus_by'] = 'subtheme'
    at.session_state['focus_top'] = 4
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    text = _markdown(at)
    assert '#### 1. Other apps' in text and '#### 4.' in text and '#### 5.' not in text
    assert not any('Largest sub-themes' in c.value for c in at.caption)


def test_focus_screen_uses_the_release_impact_baseline(package_rules):
    from ticket_analysis.app.state import md
    at = st_testing.AppTest.from_function(app_screen, args=('focus', {'ri_base_value': 5}), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    from ticket_analysis.export.common import window
    df = at.session_state['data']
    start, end = at.session_state['window']
    win = window(df, start, end)
    cov = at.session_state['report'].coverage

    def reasons(baseline):
        return list(F.focus(win, df, package_rules, end=end, ranges=cov, baseline_days=baseline)['why'])
    # The Export screen builds its Focus list with this baseline, so the screen must show the same reasons.
    assert reasons(5) != reasons(20)
    text = _markdown(at)
    assert all(md(w[:1].upper() + w[1:]) + '.' in text for w in reasons(5))


def _drill_after(at):
    # The test harness has no pages to switch to, so the drill ends in an error after the state is set.
    return at.session_state['drill'] if 'drill' in at.session_state else None


def test_a_subtheme_row_opens_that_theme_only():
    at = st_testing.AppTest.from_function(app_screen, args=('focus', {'focus_by': 'subtheme'}), default_timeout=APP_TIMEOUT)
    at.run()
    table = next(d.value for d in at.dataframe if {'rank', 'subtheme'} <= set(d.value.columns))
    at.session_state['fo_all_tbl'] = {'selection': {'rows': [2], 'columns': [], 'cells': []}}
    at.run()
    row = table.iloc[2]
    assert _drill_after(at) == {'theme': row['theme'], 'subtheme': row['subtheme']}


def test_theme_detail_button_leaves_no_drill_for_the_explorer():
    at = st_testing.AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    assert 'td_theme_value' not in at.session_state
    next(b for b in at.button if b.label == 'Theme detail').click()
    at.run()
    assert _drill_after(at) is None
    assert at.session_state['td_theme_value'] == 'Microsoft 365 apps on Mac'


def test_export_screen_builds_the_findings_report_at_the_focus_level():
    at = st_testing.AppTest.from_function(app_screen, args=('export', {'focus_by': 'subtheme', 'focus_top': 5}),
                                          default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    # The loaded year reaches last month's window, so the list is compared with it without being asked.
    assert ('ranks up to 5 sub-themes and is compared with the list 30 days earlier, as set on the Focus screen'
            in _markdown(at))
    next(b for b in at.button if b.label == 'Build findings report').click()
    at.run()
    assert at.session_state['findings'].startswith('# Mac helpdesk tickets: the top 5 sub-themes to address')
    assert any(b.label == 'Download findings report' for b in at.get('download_button'))
    # A different level is a different report: the built one must not stay behind the download button.
    at.session_state['focus_by'] = 'theme'
    at.run()
    assert not any(b.label == 'Download findings report' for b in at.get('download_button'))


def test_focus_compares_with_last_month_unless_another_choice_was_made():
    at = st_testing.AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    assert at.selectbox(key='w_focus_cmp').value == 30 and 'focus_cmp' not in at.session_state
    at.selectbox(key='w_focus_cmp').select(0).run()
    assert at.session_state['focus_cmp'] == 0 and at.selectbox(key='w_focus_cmp').value == 0
    # A window at the start of the files, with no kept list: last month's list cannot be had.
    from ticket_analysis.app.screens import focus as screen
    short = st_testing.AppTest.from_function(app_screen, args=('focus', None, False), default_timeout=APP_TIMEOUT)
    short.run()
    short.session_state['window'] = (dt.date(2031, 1, 6), dt.date(2031, 3, 31))
    short.run()
    assert short.selectbox(key='w_focus_cmp').value == 0
    assert screen.DEFAULT_COMPARE == 30


def test_change_words_follow_the_comparison_lines(analyzed, package_rules):
    out = analyzed[0]
    listed = F.focus(out, out, package_rules, end=dt.date(2031, 12, 31))
    before = listed.copy()
    before['rank'] = before['rank'].iloc[::-1].values
    lines, _ = F.compare(listed, listed, before, 30)
    words = {F.change_word(x) for x in lines.values()}
    # "rank" beside each number: next to a ticket count, "up from 7" read as 7 tickets.
    assert words <= ({'same rank'} | {f'up from rank {n}' for n in range(1, 50)}
                     | {f'down from rank {n}' for n in range(1, 50)}
                     | {f'new to the list, rank {n} before' for n in range(1, 50)})
    assert '' not in words
    assert F.change_word('New: fewer than 5 tickets then, so not ranked in the list 30 days earlier.') == \
        'new, too few tickets before'
    kept, _ = F.compare(listed.head(1), listed, before.iloc[0:0], 30, kept=True)
    assert {F.change_word(x) for x in kept.values()} == {'not in the kept list'}
    assert F.change_word(None) == ''


def test_focus_lists_the_items_at_the_top_and_goes_back_to_the_card_a_drill_left():
    at = st_testing.AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    glance = next(e for e in at.expander if e.label == 'The list at a glance')
    text = ' '.join(m.value for m in glance.markdown)
    assert '1. [' in text and '](#fo-card-1) · ' in text and ' tickets · ' in text
    assert '(#fo-card-10)' in text
    at.button(key='fo_open_3').click().run()
    assert at.session_state['fo_return'] == 3
    at.session_state['_screen'] = 'focus'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert 'fo_return' not in at.session_state


def test_evidence_line_reads_tags_trend_and_releases_in_plain_words():
    r = _problem(growth=0.4, escalation_rate=0.6, repeat_share=0.3, release='Release Bravo', release_excess=4,
                 top_tag='vpn_reinstall', top_tag_rate=0.6)
    why = F.why(r)
    assert 'daily rate up 40% in the last 28 days against the 84 before' in why
    assert '30% on a Mac that had another ticket in the 30 days before' in why
    # A tag records a cause, a fix or a status, so "resolved with" was wrong for most of them.
    assert '60% tagged vpn reinstall' in why and 'resolved with' not in why and 'vpn_reinstall' not in why
    # "+4 during Release Bravo" on a large item read as blaming the release.
    assert 'Release Bravo' not in why
    assert '12 more tickets than expected during the Release Bravo rollout' in F.why({**r, 'release_excess': 12})


def test_subtheme_leads_carry_their_ticket_count_and_a_lone_subtheme_is_not_listed():
    df = pd.concat([_tickets(30, 'Backup', 'Restore', tags=('reimage',)),
                    _tickets(20, 'Backup', 'Schedule', asset_prefix='S'),
                    _tickets(12, 'Printing (Mac side)', 'Printing', asset_prefix='P')], ignore_index=True)
    book = {'plays': [{'name': 'tag', 'when': {'tag': 'reimage', 'min_tag_rate': 0.9}, 'suggest': '{tag_rate} reimaged'}]}
    rules = type('R', (), {'release_list': [], 'playbook': book, 'expected_tags': {}})()
    f = F.focus(df, df, rules, by='theme').set_index('theme')
    # "100% reimaged" is 30 tickets, not the theme's 50.
    assert F.lead(f.loc['Backup', 'suggestions'][0]) == 'Restore (30 tickets). 100% reimaged'
    # Printing has one sub-theme holding all its tickets: "Printing 12 (100%)" would only repeat the theme.
    assert f.loc['Printing (Mac side)', 'drivers'] == [] and len(f.loc['Backup', 'drivers']) == 2


def test_score_example_works_out_the_score_shown():
    old = _tickets(42, start='2031-01-01', every_days=2, escalated=True)
    new = _tickets(28, start='2031-03-26', asset_prefix='B')
    df = pd.concat([old, new], ignore_index=True)
    r = F.problems(df, df, end=dt.date(2031, 4, 22), by='theme').to_dict('records')[0]
    # 70 tickets, 42 escalated (0.6), no repeats, growth capped at 1.5.
    assert F.score_example(r) == 'Item 1: 70 × 1.600 × 1.000 × 1.500 = 168.'
    assert F.trend_factor(None) == 1.0 and F.trend_factor(-0.9) == F.GROWTH_CLIP[0]
    assert F.SCORE_NOTE.startswith('The score is a weighted ticket count')


def test_shipped_playbook_order_and_conditions(package_rules, analyzed):
    plays = package_rules.playbook['plays']
    names = [p['name'] for p in plays]
    # The theme and sub-theme plays come right after the release play, before any tag play can crowd them out.
    first_tag = next(i for i, p in enumerate(plays) if 'tag' in (p.get('when') or {}))
    assert names[0] == 'Rise during a release'
    assert all('tag' not in (p.get('when') or {}) and ('theme' in p['when'] or 'subtheme' in p['when'])
               for p in plays[1:first_tag])
    # One play per idea: the rise and the change calendar were two plays on one condition.
    assert 'Rising' not in names and 'How users get the privilege group' not in names
    forced = plays[names.index('Forced password changes')]
    assert forced['when']['tag'] == ['password_out_of_sync', 'filevault_recovery']
    hardware = plays[names.index('Hardware replacements')]
    assert hardware['when']['theme'] == 'Hardware, peripherals & refresh'
    out, _ = analyzed
    shown = {s['text'] for ss in F.focus(out, out, package_rules, by='theme')['suggestions'] for s in ss}
    assert any('collects the tickets no more specific rule matched' in t for t in shown)


def test_findings_report_and_snapshot_show_the_score_and_how_it_was_built(analyzed, package_rules):
    out, info = analyzed
    ctx = ExportContext.build(out, info, package_rules, start='2031-07-05', end='2031-12-31', focus_top=5)
    first = ctx.focus().iloc[0]
    doc = findings_report(ctx)
    assert '| # | Item | Score | Tickets |' in doc and f'| {first["score"]:,.0f} |' in doc
    assert '- Worked example: Item 1: ' in doc and doc.count('Worked example') == 1
    assert 'described in the methodology note sent with this report' in doc
    html = build_snapshot(ctx)
    assert '<h2 id="focus">What to work on first: top 5 themes</h2>' in html
    assert f'score {first["score"]:,.0f}</p>' in html and '<h3>How this list was built</h3>' in html
    assert '<th scope="col" class="num">Share of Mac tickets</th>' in html and 'Worked example: Item 1: ' in html
    assert 'Category 3 value: a specific value listed in themes.yaml' in html


def test_an_export_context_works_out_its_mac_tickets_and_focus_list_once(analyzed, package_rules):
    out, info = analyzed
    ctx = ExportContext.build(M.add_repeat_flags(out), info, package_rules)
    assert ctx.mac is ctx.mac and ctx.mac_all is ctx.mac_all
    assert ctx.focus() is ctx.focus()


WINDOW = (dt.date(2031, 7, 5), dt.date(2031, 12, 31))


@pytest.fixture(scope='module')
def ranked_now(analyzed, package_rules):
    out = M.add_repeat_flags(analyzed[0])
    s, e = WINDOW
    win = out[(out['Created'] >= pd.Timestamp(s)) & (out['Created'] < pd.Timestamp(e) + pd.Timedelta(days=1))]
    return out, F.focus(win, out, package_rules, end=e, top=None)


def test_the_earlier_list_is_the_one_a_run_on_its_last_day_would_have_given(ranked_now, package_rules):
    out, _ = ranked_now
    before, when = F.earlier(out, package_rules, *WINDOW, 30)
    assert when == '2031-06-05 to 2031-12-01'
    cut = out[out['Created'] < pd.Timestamp('2031-12-02')]
    alone, _ = analyze(cut.drop(columns=['repeat_30d']), package_rules)
    alone = M.add_repeat_flags(alone)
    win = alone[alone['Created'] >= pd.Timestamp('2031-06-05')]
    expect = F.problems(win, alone, package_rules.release_list, dt.date(2031, 12, 1))
    cols = ['rank', 'theme', 'tickets', 'score', 'growth', 'repeat_share']
    assert before[cols].equals(expect[cols])


def test_an_earlier_window_the_files_do_not_cover_is_not_compared(ranked_now, package_rules):
    out, _ = ranked_now
    before, why = F.earlier(out, package_rules, *WINDOW, 200)
    assert before is None
    assert why == ('The list 200 days earlier ranks 2030-12-17 to 2031-06-14, but the loaded files do not cover 20 '
                   'of those days. Load an export that reaches back to 2030-12-17 along with this one to compare.')


def test_each_item_says_where_it_stood_and_the_items_that_left_are_named(ranked_now, package_rules):
    out, p = ranked_now
    before, _ = F.earlier(out, package_rules, *WINDOW, 30)
    lines, left = F.compare(p.head(10), p, before, 30)
    by_theme = {k[0]: v for k, v in lines.items()}
    assert by_theme['FileVault recovery & password sync'].startswith(
        'Down from rank 2 in the list 30 days earlier (score 803, 280 tickets then)')
    assert by_theme['macOS updates & compliance'].startswith('Up from rank 7 in the list 30 days earlier')
    assert by_theme['Microsoft 365 apps on Mac'].startswith('Same rank in the list 30 days earlier')
    assert by_theme['Printing (Mac side)'].startswith('New on the list: rank 11 in the list 30 days earlier')
    assert left == ['Account lockout & password reset, rank 8 in the list 30 days earlier, rank 11 now.']
    # An item too small to rank then, and one too small to rank now.
    small = before[before['theme'] == 'Printing (Mac side)'].index
    lines, left = F.compare(p.head(10), p.head(9), before.drop(index=small), 30)
    assert by_theme.keys() == {k[0] for k in lines}
    assert lines[('Printing (Mac side)', '')] == 'New: fewer than 5 tickets then, so not ranked in the list 30 days earlier.'
    assert left == ['Account lockout & password reset, rank 8 in the list 30 days earlier, fewer than 5 tickets '
                    'now, so not ranked.']


def test_every_export_carries_the_comparison(analyzed, package_rules):
    out, info = analyzed
    ctx = ExportContext.build(out, info, package_rules, *WINDOW, compare_days=30)
    doc = findings_report(ctx)
    assert ('Compared with the list 30 days earlier (2031-06-05 to 2031-12-01):\n\n'
            '- 1. Microsoft 365 apps on Mac · Same rank in the list 30 days earlier') in doc
    assert ('- No longer on the list: Account lockout & password reset, rank 8 in the list 30 days earlier, '
            'rank 11 now.\n') in doc
    html = build_snapshot(ctx)
    assert '<p><b>Compared with the list 30 days earlier (2031-06-05 to 2031-12-01)</b></p>' in html
    sheet = pd.read_excel(io.BytesIO(build_workbook(ctx)), sheet_name='Focus')
    assert sheet['Since 30 days earlier'].str.len().gt(0).all()
    far = ExportContext.build(out, info, package_rules, *WINDOW, compare_days=200)
    assert 'Not compared with the list 200 days earlier:\n\n- The list 200 days earlier ranks' in findings_report(far)
    plain = ExportContext.build(out, info, package_rules, *WINDOW)
    assert 'Compared with' not in findings_report(plain) + build_snapshot(plain)
    assert 'Since 30 days earlier' not in pd.read_excel(io.BytesIO(build_workbook(plain)), sheet_name='Focus')


def test_a_sub_theme_report_compared_with_last_month_passes_the_export_check(analyzed, package_rules):
    # "Forgot password: New on the list" read as a disclosed password, so every sub-theme findings report and
    # snapshot was refused once the comparison was on by default.
    out, info = analyzed
    ctx = ExportContext.build(out, info, package_rules, *WINDOW, focus_by='subtheme', compare_days=30)
    doc = findings_report(ctx)
    assert 'Forgot password · New on the list' in doc
    assert 'Forgot password · New on the list' in build_snapshot(ctx)


def test_cli_compares_with_an_earlier_list(tmp_path):
    target = tmp_path / 'findings.md'
    assert main(['findings', '--export', 'synthetic_data/synthetic_export.xlsx', '--out', str(target),
                 '--last-days', '180', '--compare-days', '30']) == 0
    assert 'Compared with the list 30 days earlier (2031-06-05 to 2031-12-01):' in target.read_text(encoding='utf-8')


def test_cli_compares_with_last_months_list_unless_nothing_was_chosen(tmp_path, monkeypatch, capsys):
    from ticket_analysis import settings
    target = tmp_path / 'findings.md'
    # Never chosen on Focus: the month before, as Focus compares by default.
    assert main(['findings', '--export', 'synthetic_data/synthetic_export.xlsx', '--out', str(target),
                 '--start', '2031-11-01', '--end', '2031-11-30']) == 0
    assert 'Compared with the list for the month before (2031-10-01 to 2031-10-31):' in target.read_text(
        encoding='utf-8')
    assert 'note: compared with the list for the month before, as Focus does' in capsys.readouterr().err
    # Files that do not reach back: no comparison, and no note.
    assert main(['findings', '--export', 'synthetic_data/synthetic_export.xlsx', '--out', str(target),
                 '--start', '2031-01-06', '--end', '2031-01-31']) == 0
    assert 'ompared with' not in target.read_text(encoding='utf-8')
    assert 'note: compared' not in capsys.readouterr().err
    # "Nothing" chosen on Focus is kept as 0 and wins.
    settings.update(view={'focus_cmp': 0})
    assert main(['findings', '--export', 'synthetic_data/synthetic_export.xlsx', '--out', str(target),
                 '--start', '2031-11-01', '--end', '2031-11-30']) == 0
    assert 'ompared with' not in target.read_text(encoding='utf-8')


def test_focus_screen_compares_with_the_chosen_earlier_list():
    from streamlit.testing.v1 import AppTest

    from ticket_analysis.app.state import md
    at = AppTest.from_function(app_screen, args=('focus', {'focus_cmp': 30}), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.selectbox(key='w_focus_cmp').value == 30
    assert any(c.value.startswith('Compared with the list 30 days earlier, ranked on 2031-06-05 to 2031-12-01')
               for c in at.caption)
    shown = [m.value for m in at.markdown]
    assert any(m.startswith(':material/history: Down from rank 2 in the list 30 days earlier') for m in shown)
    assert any(m.startswith('**No longer on the list** (on the list 30 days earlier)') and
               md('Account lockout & password reset') in m for m in shown)
    at.selectbox(key='w_focus_cmp').set_value(91).run()
    assert at.session_state['focus_cmp'] == 91
    at.selectbox(key='w_focus_cmp').set_value(0).run()
    assert not any(m.startswith(':material/history:') for m in [m.value for m in at.markdown])


def test_the_release_play_and_the_evidence_line_use_one_wording(package_rules):
    play = next(p for p in package_rules.playbook['plays'] if p['name'] == 'Rise during a release')
    assert 'more tickets than expected during the {release} rollout' in play['suggest']
    r = _problem(release='Release Bravo', release_excess=12, top_tag='', top_tag_rate=0.0)
    assert '12 more tickets than expected during the Release Bravo rollout' in F.why(r)
    note = F.release_note(20)
    assert note == ('Release: an item is linked to a release when its tickets during the rollout exceed, by '
                    f'{F.MIN_RELEASE_EXCESS} or more, what the rate of the 20 business days before predicts (excess '
                    f'tickets, methodology step 6). The evidence line names the release from '
                    f'{F.EVIDENCE_RELEASE_EXCESS} excess tickets.')


def test_findings_define_escalated_and_the_release_link(analyzed, package_rules):
    ctx = ExportContext.build(*analyzed, package_rules)
    doc = ' '.join(findings_report(ctx).split())
    assert M.ESCALATION_DEFINITION + '.' in doc
    assert F.release_note(ctx.baseline_days) in doc
    assert '- Analysis window: ' in findings_report(ctx) and 'Data window' not in doc
    assert 'On the Focus screen, open each item\'s tickets (Open N tickets on its card)' in doc


def test_the_shipped_plays_name_the_step_to_take(package_rules):
    plays = {p['name']: p['suggest'] for p in package_rules.playbook['plays']}
    assert any('{escalation_rate} of {item} tickets were escalated' in s and 'desk runbook' in s
               for s in plays.values())
    assert any('Repeat assets line on the Focus screen, click Open' in s for s in plays.values())
    assert any('search this item\'s tickets for PRB' in s for s in plays.values())
    assert any(s.startswith('Trend, last 28 days: {growth}') for s in plays.values())
    assert any('push notification service (APNs)' in s and s.startswith('{tag_rate}') for s in plays.values())


def test_a_report_keeps_its_list_so_a_month_without_the_earlier_export_can_still_compare(analyzed, package_rules):
    out, info = analyzed
    nov = ExportContext.build(out, info, package_rules, '2031-11-01', '2031-11-30')
    entry = nov.kept_entry()
    assert entry['start'] == '2031-11-01' and entry['rules'] == package_rules.version and entry['filters'] == []
    assert [r['theme'] for r in entry['rows']] == nov.ranked['theme'].head(len(entry['rows'])).tolist()
    # December alone: the loaded files do not reach back to November.
    dec = out[out['Created'] >= pd.Timestamp('2031-12-01')]
    ctx = ExportContext.build(dec, info, package_rules, '2031-12-01', '2031-12-31', compare_days=30)
    # A whole month is compared with the month before, and says so.
    assert ctx.changes[0].startswith('The list for the month before ranks 2031-11-01 to 2031-11-30, but')
    ctx = ExportContext.build(dec, info, package_rules, '2031-12-01', '2031-12-31', compare_days=30,
                              kept_lists=F.keep_list([], entry))
    when, lines, _ = ctx.changes
    assert when.startswith('kept from the findings report built on ') and when.endswith(
        ': window 2031-11-01 to 2031-11-30')
    doc = findings_report(ctx)
    assert len(lines) == len(ctx.focus()) and 'Compared with the list for the month before' in doc
    assert 'in the list for the month before' in doc and '30 days earlier' not in doc
    assert 'Since the month before' in pd.read_excel(io.BytesIO(build_workbook(ctx)), sheet_name='Focus')
    assert 'Compared with the list for the month before: ' in methodology_note(ctx)
    # Another level, other filters or a window more than a week off find nothing.
    for by, filters, days in (('subtheme', [], 30), ('theme', ['Site: Site A'], 30), ('theme', [], 7)):
        assert F.from_kept([entry], by, dt.date(2031, 12, 1), dt.date(2031, 12, 31), days, filters, 'x')[0] is None
    # Other rules are named, as their counts differ.
    assert F.from_kept([entry], 'theme', dt.date(2031, 12, 1), dt.date(2031, 12, 31), 30, [], 'mine')[1].endswith(
        f', counted with rules {package_rules.version}, not mine')


def test_a_calendar_month_is_compared_with_the_month_before():
    d = dt.date
    assert F.earlier_window(d(2031, 12, 1), d(2031, 12, 31), 30) == (d(2031, 11, 1), d(2031, 11, 30))
    assert F.earlier_window(d(2032, 3, 1), d(2032, 3, 31), 30) == (d(2032, 2, 1), d(2032, 2, 29))
    assert F.earlier_window(d(2032, 1, 1), d(2032, 1, 31), 30) == (d(2031, 12, 1), d(2031, 12, 31))
    assert F.earlier_window(d(2032, 2, 1), d(2032, 2, 29), 91) == (d(2031, 11, 1), d(2031, 11, 30))
    # Other windows move back by the days, and so does a calendar month compared 7 days back.
    assert F.earlier_window(d(2031, 12, 1), d(2031, 12, 31), 7) == (d(2031, 11, 24), d(2031, 12, 24))
    assert F.earlier_window(d(2031, 7, 5), d(2031, 12, 31), 30) == (d(2031, 6, 5), d(2031, 12, 1))


def test_a_short_comparison_never_finds_this_windows_own_kept_list(analyzed, package_rules):
    out, info = analyzed
    entry = ExportContext.build(out, info, package_rules, '2031-11-01', '2031-11-30').kept_entry()
    nov_s, nov_e = dt.date(2031, 11, 1), dt.date(2031, 11, 30)
    # The list of this very window, 7 days off the one asked for, is not the list 7 days earlier.
    assert F.from_kept([entry], 'theme', nov_s, nov_e, 7, [], package_rules.version)[0] is None
    assert F.from_kept([entry], 'theme', nov_s + dt.timedelta(days=7), nov_e + dt.timedelta(days=7), 7, [],
                       package_rules.version)[0] is not None
    assert F.kept_slack(7) == 3 and F.kept_slack(30) == F.KEPT_SLACK
    # An item missing from a kept list is not called new: the list stops at KEPT_ROWS and may use other rules.
    before = pd.DataFrame(entry['rows']).iloc[1:]
    listed = pd.DataFrame(entry['rows']).head(3)
    lines, _ = F.compare(listed, listed, before, 30, kept=True)
    first = (listed.iloc[0]['theme'], listed.iloc[0]['subtheme'])
    assert lines[first].startswith('Not in the list 30 days earlier as a findings report kept it, which holds the '
                                   'first 100')
    assert F.compare(listed, listed, before, 30)[0][first].startswith('New: fewer than')


def test_kept_lists_replace_a_rebuilt_one_and_stay_few(analyzed, package_rules):
    entry = ExportContext.build(*analyzed, package_rules, '2031-11-01', '2031-11-30').kept_entry()
    lists = F.keep_list(F.keep_list([], entry), {**entry, 'built': 'later'})
    assert len(lists) == 1 and lists[0]['built'] == 'later'
    for i in range(F.KEPT_LISTS + 3):
        lists = F.keep_list(lists, {**entry, 'start': f'2030-01-{i + 1:02d}'})
    assert len(lists) == F.KEPT_LISTS and lists[-1]['start'] == f'2030-01-{F.KEPT_LISTS + 3:02d}'
    assert ExportContext.build(*analyzed, package_rules, '2031-11-01', '2031-11-30',
                               example_rules=True).kept_entry() is None


def test_the_cli_and_focus_use_the_list_kept_by_an_earlier_report(tmp_path, capsys):
    from streamlit.testing.v1 import AppTest

    from ticket_analysis import settings
    from ticket_analysis.example_notice import BUNDLED_EXPORT
    assert main(['findings', '--export', str(BUNDLED_EXPORT), '--out', str(tmp_path / 'nov.md'),
                 '--start', '2030-12-08', '--end', '2031-01-31']) == 0
    kept = settings.read()['kept_lists']
    assert len(kept) == 1 and kept[0]['end'] == '2031-01-31'
    # Focus on January with a 30-day comparison: the loaded files start 2031-01-06, so only the kept list serves.
    window = (dt.date(2031, 1, 6), dt.date(2031, 3, 2))
    at = AppTest.from_function(app_screen, args=('focus', {'window': window, 'focus_cmp': 30}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(c.value.startswith('Compared with the list 30 days earlier. The loaded files do not reach back that '
                                  'far, so this is the list kept from the findings report built on ') and
               ': window 2030' in c.value for c in at.caption)


def test_focus_keeps_its_ranking_until_the_window_filters_or_level_change():
    from ticket_analysis import DEFAULT_RULES_DIR
    from ticket_analysis.app import state as app_state
    from ticket_analysis.pipeline.rules import load_rules
    at = st_testing.AppTest.from_function(app_screen, args=('focus', {'focus_by': 'theme'}),
                                          default_timeout=APP_TIMEOUT)
    at.run()
    first, before = at.session_state['fo_ranked'], at.session_state['fo_earlier']
    # A click that changes none of them (a rerun here) ranks nothing again.
    at.run()
    assert at.session_state['fo_ranked'] is first and at.session_state['fo_earlier'] is before
    df = at.session_state['data']
    site = df.loc[df['platform'] == 'macOS', 'Location'].value_counts().index[0]
    at.session_state['f_Location'] = [site]
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    s, e = at.session_state['window']
    mine = df[df['Location'] == site]
    win = mine[(mine['Created'] >= pd.Timestamp(s)) & (mine['Created'] < pd.Timestamp(e) + pd.Timedelta(days=1))]
    fresh = F.focus(win, mine, load_rules(DEFAULT_RULES_DIR), end=e, ranges=at.session_state['report'].coverage,
                    top=None, by='theme')
    cols = ['theme', 'tickets', 'score']
    assert at.session_state['fo_ranked'][1][cols].reset_index(drop=True).equals(fresh[cols].reset_index(drop=True))
    assert at.session_state['fo_ranked'][1]['tickets'].sum() < first[1]['tickets'].sum()
    at.segmented_control(key='w_focus_by').set_value('subtheme').run()
    assert at.session_state['fo_ranked'][0][4] == 'subtheme'
    assert at.session_state['fo_ranked'][1]['subtheme'].notna().all()
    # Other data, or the same files classified again after a rules save, drops them.
    assert {'fo_ranked', 'fo_earlier', 'rt_draft_rules'} <= set(app_state.DERIVED_KEYS)
