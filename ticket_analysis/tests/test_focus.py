"""Focus ranking, playbook plays and their validation."""
import datetime as dt
import io

import pandas as pd
import pytest
import yaml

from ticket_analysis.export.common import ExportContext
from ticket_analysis.export.static_html import build_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline import focus as F
from ticket_analysis.pipeline.rules import RulesError, rules_from_texts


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
    p = F.problems(df, df)
    assert list(p['subtheme']) == ['Backup', 'Printing']
    # 20 tickets, all escalated, no repeats, no growth figure (too few earlier tickets): 20 × 2 × 1 × 1.
    assert p.loc[0, 'score'] == 40.0 and p.loc[0, 'growth'] is None
    assert p.loc[1, 'score'] == 30.0
    assert list(p['rank']) == [1, 2]


def test_growth_compares_recent_days_with_the_period_before():
    # 42 tickets spread over the 84 earlier days (0.5 a day) and 28 in the last 28 days (1 a day): +100%.
    old = _tickets(42, start='2031-01-01', every_days=2)
    new = _tickets(28, start='2031-03-26', asset_prefix='B')
    df = pd.concat([old, new], ignore_index=True)
    p = F.problems(df, df, end=dt.date(2031, 4, 22))
    assert p.loc[0, 'growth'] == 1.0
    # The factor is capped, so the score is 70 × 1.5.
    assert p.loc[0, 'score'] == 105.0
    assert 'up 100% in the last 28 days' in p.loc[0, 'why']


def test_model_lift_ignores_the_fleet_majority_model():
    df = pd.concat([_tickets(40, 'Backup', 'Backup', model='Standard Laptop'),
                    _tickets(10, 'Printing (Mac side)', 'Printing', model='Mini Desktop', asset_prefix='P')],
                   ignore_index=True)
    p = F.problems(df, df).set_index('subtheme')
    assert p.loc['Backup', 'model_share'] == 1.0 and p.loc['Backup', 'model_lift'] == 1.25
    assert p.loc['Printing', 'model_lift'] == 5.0


def _problem(**kw):
    base = {'theme': 'Backup', 'subtheme': 'Backup', 'tickets': 50, 'escalation_rate': 0.4, 'repeat_share': 0.1,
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
        {'name': 'e', 'suggest': 'any {tickets}'},
        {'name': 'f', 'suggest': 'cut: only three are shown'},
    ]}
    assert F.suggestions(_problem(), book) == ['vpn_reinstall on 60%', '40% escalated', 'any 50']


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
    ({'name': 'x', 'suggest': 'see {ticket}'}, 'unknown placeholder {ticket}'),
    ({'name': 'x', 'suggest': ''}, 'suggest must be non-empty text'),
])
def test_playbook_problems_are_named(package_rules, play, message):
    text = yaml.safe_dump({'version': package_rules.version, 'plays': [play]})
    with pytest.raises(RulesError, match=message.replace('{', r'\{').replace('}', r'\}')):
        _with_playbook(package_rules, text)


def test_playbook_must_share_the_rules_version(package_rules):
    with pytest.raises(RulesError, match='disagree on version'):
        _with_playbook(package_rules, "version: 'other'\nplays: []\n")


def test_shipped_playbook_loads_and_fires(package_rules, analyzed):
    assert len(package_rules.playbook['plays']) >= 10
    out, _ = analyzed
    f = F.focus(out, out, package_rules)
    assert len(f) == F.TOP
    assert all(f['suggestions'].map(len) <= F.MAX_PLAYS)
    # Most of the top problems have a fix the desk keeps repeating, so most get a suggestion.
    assert (f['suggestions'].map(len) > 0).sum() >= F.TOP - 2


def test_focus_without_a_playbook_ranks_without_suggestions(package_rules, analyzed):
    texts = {k: v for k, v in package_rules.texts.items() if k != 'playbook'}
    rules = rules_from_texts(texts)
    assert rules.playbook is None
    out, _ = analyzed
    f = F.focus(out, out, rules)
    assert len(f) == F.TOP and f['suggestions'].map(len).sum() == 0


def test_exports_carry_the_focus_list(analyzed, package_rules):
    out, info = analyzed
    ctx = ExportContext.build(out, info, package_rules, start='2031-07-05', end='2031-12-31')
    html = build_snapshot(ctx)
    assert 'id="focus"' in html and '<ol class="focus">' in html
    sheet = pd.read_excel(io.BytesIO(build_workbook(ctx)), sheet_name='Focus')
    assert list(sheet['rank'][:3]) == [1, 2, 3]
    assert sheet['suggestions'].notna().sum() >= 5
