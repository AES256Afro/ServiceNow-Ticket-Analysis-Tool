"""Rule coverage: where the rules give no specific answer, the phrases those tickets share, and rules added from
them to the draft."""
import pandas as pd
import pytest
import yaml

from ticket_analysis import DEFAULT_RULES_DIR
from ticket_analysis.pipeline import coverage as C
from ticket_analysis.pipeline.rules import insert_subtheme, load_rules, replace_list

from .conftest import APP_TIMEOUT, app_screen

HARDWARE = 'Hardware, peripherals & refresh'
KEYCHAIN = 'Keychain, SSO & certificates'


def test_the_catch_all_is_the_first_rule_that_takes_any_text():
    subs = {'subthemes': {'A': [{'name': 'Foo', 'pattern': '(?i)foo'}, {'name': 'Rest', 'pattern': '.*'},
                                {'name': 'Never reached', 'pattern': 'x?'}],
                          'B': [{'name': 'Bar', 'pattern': 'bar'}], 'C': []}}
    assert C.catch_all(subs) == {'A': 'Rest', 'B': 'Unspecified', 'C': 'Unspecified'}


def test_phrases_are_counted_by_the_pattern_offered_for_them():
    texts = pd.Series(['Keyboard not working after update'] * 6 + ['Dock not detecting monitors'] * 5
                      + ['Mouse lag'] * 3 + ['Wi-Fi: keeps dropping'] * 5,
                      index=[f'r{i}' for i in range(19)])
    found = {p['phrase']: p for p in C.phrases(texts)}
    # Three-word pieces of one repeated sentence come back as that sentence, and its single words are left out.
    assert found['keyboard not working after update']['rows'] == [f'r{i}' for i in range(6)]
    assert len(found['dock not detecting monitors']['rows']) == 5
    assert not {'keyboard', 'update', 'not working', 'mouse lag'} & set(found)
    # A phrase does not run across punctuation, which its pattern would not match.
    assert 'wi-fi keeps dropping' not in found and {'wi-fi', 'keeps dropping'} <= set(found)
    assert found['wi-fi']['pattern'] == r'(?i)\bwi-fi\b'


def test_phrases_leave_out_personal_data_and_function_words():
    texts = pd.Series([f'Email jane.doe{i}@corp.example about the VPN, call 555-201-{1000 + i}' for i in range(6)])
    found = [p['phrase'] for p in C.phrases(texts)]
    assert 'vpn' in found
    assert not [p for p in found if 'jane' in p or 'corp' in p or '555' in p or p.split()[0] in C.STOP]


def test_a_phrase_pattern_matches_whole_words_only():
    import re
    assert re.search(C.phrase_pattern('notepad++'), 'Notepad++ crashes')
    assert not re.search(C.phrase_pattern('macos 14.2'), 'macOS 1452 build')
    assert re.search(C.phrase_pattern('macos 14.2'), 'stuck on macOS 14.2 today')
    assert not re.search(C.phrase_pattern('dock'), 'docking station')


def test_the_table_counts_mac_tickets_per_theme_and_their_catch_all():
    df = pd.DataFrame({'platform': ['macOS'] * 6 + ['mobile'],
                       'theme': ['A', 'A', 'A', 'B', 'Other', 'Other', 'A'],
                       'theme_basis': ['category', 'keyword-short', 'keyword-long', 'category', 'none', 'none',
                                       'platform'],
                       'subtheme': ['Rest', 'Foo', 'Rest', 'Unspecified', 'Unspecified', 'Unspecified', 'Rest']})
    t = C.table(df, 'Other', {'A': 'Rest'})
    assert t.to_dict('records') == [
        {'theme': 'A', 'tickets': 3, 'by_category': 1, 'by_keyword': 2, 'catch_all': 'Rest', 'in_catch_all': 2},
        {'theme': 'B', 'tickets': 1, 'by_category': 1, 'by_keyword': 0, 'catch_all': 'Unspecified',
         'in_catch_all': 1}]
    assert list(C.gap(df, 'A', 'Other', {'A': 'Rest'})) == [0, 2]
    assert list(C.gap(df, 'Other', 'Other', {'A': 'Rest'})) == [4, 5]


def test_a_sub_theme_goes_before_the_catch_all_and_every_other_line_stays():
    text = load_rules(DEFAULT_RULES_DIR).texts['subthemes']
    item = {'name': 'Keyboard not working', 'pattern': r'(?i)\bkeyboard not working\b'}
    out = insert_subtheme(text, HARDWARE, item)
    names = [s['name'] for s in yaml.safe_load(out)['subthemes'][HARDWARE]]
    assert names[-2:] == ['Keyboard not working', 'Docks / monitors / peripherals']
    added = [line for line in out.splitlines() if line not in text.splitlines()]
    assert len(out.splitlines()) == len(text.splitlines()) + 1 and len(added) == 1 and 'keyboard' in added[0]
    # A list written on one line becomes one rule a line; a theme without rules gets an entry of its own.
    one = insert_subtheme(text, 'Backup', {'name': 'Restore', 'pattern': '(?i)restore'})
    assert "  Backup:\n    - {name: Restore, pattern: '(?i)restore'}\n    - {name: Backup, pattern: .*}\n" in one
    new = insert_subtheme(text, 'New theme: one', {'name': 'X', 'pattern': 'x'})
    assert new.endswith("  'New theme: one':\n    - {name: X, pattern: x}\n")
    assert yaml.safe_load(new)['subthemes']['New theme: one'] == [{'name': 'X', 'pattern': 'x'}]
    assert insert_subtheme('subthemes: {}\n', 'A', item) is None


def _cover(state=None):
    st_testing = pytest.importorskip('streamlit.testing.v1')
    at = st_testing.AppTest.from_function(app_screen, args=('rule_tuning', state or {}), kwargs={'sidebar': False},
                                          default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_coverage_finds_a_sub_theme_in_a_catch_all_and_adds_it_to_the_draft():
    at = _cover()
    df = at.session_state['data']
    mac = df[df['platform'] == 'macOS']
    metrics = {m.label: m.value for m in at.metric}
    assert metrics['Loaded Mac tickets'] == f'{len(mac):,}'
    assert metrics['Placed by Category 3'] == f'{(mac["theme_basis"] == "category").sum():,}'
    assert at.selectbox(key='cov_gap').options[0] == ('Other applications: 432 tickets in its catch-all, '
                                                      'Other apps')
    at.selectbox(key='cov_gap').set_value(HARDWARE).run()
    pick = at.selectbox(key='cov_phrase')
    assert pick.options[0] == 'keyboard not working (165 tickets)'
    # Its tickets open in the explorer, all loaded ones, as counted here.
    at.button(key='cov_open').click().run()
    shown = mac[(mac['theme'] == HARDWARE) & (mac['subtheme'] == 'Docks / monitors / peripherals')
                & mac['Short description'].str.contains('keyboard not working', case=False, regex=False)]
    assert at.session_state['drill'] == {'numbers': shown['Number'].tolist(), 'all_loaded': True}
    at = _cover({'cov_gap_value': HARDWARE})
    slot = f'{HARDWARE}_0'
    assert at.text_input(key=f'cov_sub_name_{slot}').value == 'Keyboard not working'
    at.button(key='FormSubmitter:cov_sub_form-Add to the draft as a sub-theme').click().run()
    assert not at.exception and not at.error
    subs = yaml.safe_load(at.session_state['draft_texts']['subthemes'])['subthemes'][HARDWARE]
    assert subs[-2] == {'name': 'Keyboard not working', 'pattern': r'(?i)\bkeyboard not working\b'}
    assert at.session_state['rt_tab_value'] == 'Preview impact and save'
    metrics = {m.label: m.value for m in at.metric}
    assert metrics['Sub-theme changes only'] == '165'
    # Coverage now reads the draft: those tickets left the catch-all.
    assert (f'{HARDWARE}: 153 tickets in its catch-all, Docks / monitors / peripherals'
            in at.selectbox(key='cov_gap').options)
    # The same name again is refused, as is a pattern that takes every ticket.
    at.button(key='FormSubmitter:cov_sub_form-Add to the draft as a sub-theme').click().run()
    assert any('already has a sub-theme' in e.value for e in at.error)
    slot = f'{HARDWARE}_0'
    at.text_input(key=f'cov_sub_name_{slot}').input('Anything')
    at.text_input(key=f'cov_sub_pattern_{slot}').input('.*')
    at.button(key='FormSubmitter:cov_sub_form-Add to the draft as a sub-theme').click().run()
    assert any('matches any text' in e.value for e in at.error)


def test_coverage_offers_a_keyword_rule_for_tickets_no_rule_matched():
    rules = load_rules(DEFAULT_RULES_DIR)
    kept = [r for r in rules.themes['keyword_rules'] if r['theme'] != KEYCHAIN]
    draft = dict(rules.texts, themes=replace_list(rules.texts['themes'], 'keyword_rules', kept))
    at = _cover({'draft_texts': draft})
    from ticket_analysis.app.screens.rule_tuning import classify
    new = classify(at.session_state['data'], draft)
    unclassified = rules.themes['unclassified_theme']
    # Some of the tickets those rules placed now fall to later rules of other themes; the rest match none.
    lost = int(((new['platform'] == 'macOS') & (new['theme'] == unclassified)).sum())
    metrics = {m.label: m.value for m in at.metric}
    assert metrics['No rule matched'] == f'{lost:,}' and lost
    gap = at.selectbox(key='cov_gap')
    assert gap.options[0] == f'No rule matched: {lost:,} tickets'
    assert gap.value == unclassified
    first = at.selectbox(key='cov_phrase').options[0].split(' (')[0]
    slot = f'{unclassified}_0'
    at.selectbox(key=f'cov_kw_theme_{slot}').set_value(KEYCHAIN)
    at.button(key='FormSubmitter:cov_kw_form-Add to the draft as a keyword rule').click().run()
    assert not at.exception and not at.error
    rules_now = yaml.safe_load(at.session_state['draft_texts']['themes'])['keyword_rules']
    assert rules_now[-1] == {'theme': KEYCHAIN, 'pattern': C.phrase_pattern(first)}
    assert len(rules_now) == len(kept) + 1
    # Text typed for themes.yaml and not applied is not overwritten.
    at = _cover({'draft_texts': draft, 'raw_texts': {'themes': draft['themes'] + '# typed, not applied\n'}})
    at.button(key='FormSubmitter:cov_kw_form-Add to the draft as a keyword rule').click().run()
    assert any('themes.yaml has text typed in Raw YAML' in e.value for e in at.error)
    assert at.session_state['draft_texts'] == draft
