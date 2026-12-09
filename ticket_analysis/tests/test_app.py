"""Headless render of every screen with the synthetic export loaded."""
import datetime

import pytest

from .conftest import APP_TIMEOUT, app_screen

st_testing = pytest.importorskip('streamlit.testing.v1')
AppTest = st_testing.AppTest

SCREENS = ['load_data', 'focus', 'overview', 'theme_detail', 'release_impact', 'repeat_devices', 'explorer', 'rule_tuning',
           'export']


@pytest.mark.parametrize('name', SCREENS)
def test_screen_renders(name):
    at = AppTest.from_function(app_screen, args=(name,), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_release_screen_reproduces_reference_alpha():
    at = AppTest.from_function(app_screen, args=('release_impact', {'ri_pick_value': 'Release Alpha'}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    vals = {m.label: m.value for m in at.metric}
    assert vals['Change vs baseline'] == '+26.4%'
    assert vals['Excess tickets during rollout'] == '+47'


def test_release_impact_opens_on_the_latest_release_inside_the_loaded_files():
    import datetime as dt
    from ticket_analysis.app.screens.release_impact import latest_inside
    rels = [{'name': 'A', 'start': dt.date(2031, 2, 11)}, {'name': 'C', 'start': dt.date(2031, 11, 4)},
            {'name': 'B', 'start': dt.date(2031, 5, 13)}]
    assert latest_inside(rels, [(dt.date(2031, 1, 6), dt.date(2031, 12, 31))]) == 'C'
    assert latest_inside(rels, [(dt.date(2031, 3, 1), dt.date(2031, 6, 30))]) == 'B'
    assert latest_inside(rels, [(dt.date(2032, 1, 1), dt.date(2032, 1, 31))]) is None
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    assert at.selectbox(key='ri_pick').value == 'Configuration Change Charlie'


def test_the_page_address_carries_the_theme_ticket_and_release():
    # A refresh, or a link sent to a colleague, opens the same choice once the files are loaded.
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.query_params['theme'] = 'Backup'
    at.run()
    assert at.selectbox(key='td_theme').value == 'Backup'
    other = next(o for o in at.selectbox(key='td_theme').options if o != 'Backup')
    at.selectbox(key='td_theme').select(other).run()
    assert at.query_params['theme'] == other
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.query_params['release'] = 'Release Bravo'
    at.run()
    assert at.selectbox(key='ri_pick').value == 'Release Bravo'
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    number = at.session_state['data']['Number'].iloc[5]
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.query_params['ticket'] = number
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state['data'].at[at.session_state['ex_table_value'], 'Number'] == number
    assert at.query_params['ticket'] == number


def test_rule_preview_shows_moves():
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    rules = at.session_state['rules']
    at.session_state['draft_texts'] = dict(rules.texts, themes=rules.texts['themes'].replace(
        "pattern: '(?i)file ?vault|recovery key'", "pattern: 'NEVER-MATCHES'"))
    assert at.session_state['draft_texts']['themes'] != rules.texts['themes']
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    vals = {m.label: m.value for m in at.metric}
    assert int(vals['Tickets that change theme'].replace(',', '')) > 0
    # The moved tickets open in the explorer, to read the ones a draft would move.
    at.button(key='rt_open_moved').click().run()
    drill = at.session_state['drill']
    assert drill['all_loaded'] and 0 < len(drill['numbers']) <= 25


def test_a_keyword_rule_opens_the_tickets_it_decides_and_the_explorer_filters_and_searches_by_pattern():
    import pandas as pd

    from ticket_analysis.app.state import md
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    pick = at.selectbox(key='kw_open_pick')
    df = at.session_state['data']
    # Only rules that decide a ticket are offered, by their number in the saved rules.
    first = int(pick.options[0].split()[1])
    assert pick.options[0] == (f'rule {first} (saved rules): {df.loc[df["theme_rule"] == first, "theme"].iloc[0]}, '
                               f'{(df["theme_rule"] == first).sum():,} tickets')
    assert len(pick.options) == df.loc[df['theme_rule'] > 0, 'theme_rule'].nunique()
    at.button(key='kw_open').click().run()
    assert at.session_state['drill'] == {'rule': first, 'all_loaded': True}
    at.session_state['_screen'] = 'explorer'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert f'**{(df["theme_rule"] == first).sum():,}** tickets' in ' '.join(m.value for m in at.markdown)
    # Named with its theme: a number alone read as a row of the Rule tuning table, which a draft renumbers.
    shown = ' '.join(str(x.value) for x in [*at.markdown, *at.caption, *at.info, *at.success])
    theme = df.loc[df['theme_rule'] == first, 'theme'].iloc[0]
    assert f'Keyword rule: rule {first} {md("(" + theme + ")")}' in shown, shown[-300:]
    # The same tickets from the explorer's own filter, and a rule's pattern tried before it is applied.
    at.button(key='ex_clear_drill').click().run()
    win = df[df['Created'] >= pd.Timestamp(at.session_state['window'][0])]
    at.multiselect(key='ex_rule').set_value([first]).run()
    assert f'**{(win["theme_rule"] == first).sum():,}** tickets' in ' '.join(m.value for m in at.markdown)
    at.multiselect(key='ex_rule').set_value([]).run()
    at.text_input(key='ex_q').input(r'file ?vault').run()
    plain = next(m.value for m in at.markdown if ' tickets' in m.value and m.value.startswith('**'))
    at.checkbox(key='ex_regex').check().run()
    hits = next(m.value for m in at.markdown if ' tickets' in m.value and m.value.startswith('**'))
    assert plain.startswith('**0**') and not hits.startswith('**0**')
    at.text_input(key='ex_q').input('(unclosed').run()
    assert any(e.value.startswith('The search is not a valid pattern') for e in at.error)
    at.text_input(key='ex_q').input(r'(\w+\s*)+$').run()
    assert any(e.value.startswith('The search pattern is not run') for e in at.error)
    # A rule written with a lookbehind, as the shipped ones are, works here as it does in the rules.
    at.text_input(key='ex_q').input(r'(?<![\w.])file ?vault').run()
    assert not at.error and not next(m.value for m in at.markdown if m.value.startswith('**')).startswith('**0**')


@pytest.mark.parametrize('name', SCREENS)
def test_screen_renders_with_mobile_only_filter(name):
    """Screens that chart Mac tickets must not crash when the filters leave none."""
    at = AppTest.from_function(app_screen, args=(name, {'f_platform': ['mobile']}), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]


NOTHING_LEFT = {'f_Location': ['Site D'], 'f_Assignment Group': ['Field Support - Site G'], 'f_tag': ['account_unlock']}


@pytest.mark.parametrize('name', SCREENS)
def test_screen_renders_when_a_tag_filter_meets_no_tickets(name):
    """A tag filter over a selection other filters already emptied."""
    at = AppTest.from_function(app_screen, args=(name, NOTHING_LEFT), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert '0 of 6,000 loaded tickets' in at.sidebar.caption[0].value


def test_tag_masks_keep_the_columns_of_an_empty_frame():
    import pandas as pd

    from ticket_analysis.app.screens.explorer import apply_drill
    from ticket_analysis.export import common as C
    empty = pd.DataFrame({'theme': pd.Series(dtype=str), 'tags': pd.Series(dtype=object)})
    assert list(empty[C.carries(empty, ["a"])].columns) == ['theme', 'tags']
    assert list(apply_drill(empty, {'tag': 'a', 'theme': 'x'}).columns) == ['theme', 'tags']


def test_reset_filters_clears_selection():
    at = AppTest.from_function(app_screen, args=('overview', {'f_platform': ['mobile']}), default_timeout=APP_TIMEOUT)
    at.run()
    assert 'match the window and filters' in ' '.join(c.value for c in at.sidebar.caption)
    reset = next(b for b in at.sidebar.button if b.label == 'Reset filters')
    assert not reset.disabled
    reset.click()
    at.run()
    assert not at.session_state['f_platform']


def test_export_drops_build_after_filter_change():
    at = AppTest.from_function(app_screen, args=('export',), default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Build workbook').click()
    at.run()
    assert any(b.label == 'Download workbook' for b in at.get('download_button'))
    at.session_state['f_platform'] = ['macOS']
    at.run()
    assert not any(b.label == 'Download workbook' for b in at.get('download_button'))


def test_discard_draft_resets_raw_editor():
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_area[0].input(at.text_area[0].value + '\n# draft edit\n')
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    next(b for b in at.button if b.label == 'Yes, discard the draft').click()
    at.run()
    assert '# draft edit' not in at.text_area[0].value


def _load_screen():
    import streamlit as st

    from ticket_analysis.app.screens import load_data
    st.session_state['pages'] = {}
    load_data.render()


@pytest.mark.parametrize('same_bytes', [False, True])
def test_filters_reset_only_when_the_file_content_changes(same_bytes):
    """ServiceNow calls every incident export incident.xlsx: the name does not say it is the same data."""
    from ticket_analysis import example_notice as EX
    from ticket_analysis.app.screens.load_data import SAMPLE
    before = SAMPLE.read_bytes() if same_bytes else b'last month'
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.session_state['files'] = [(SAMPLE.name, before)]
    at.session_state['file_hashes'] = [EX.sha256(before)]
    at.session_state['f_Location'] = ['Site H']
    picked = (datetime.date(2031, 9, 1), datetime.date(2031, 9, 30))
    at.session_state['window'] = picked
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    kept = at.session_state['f_Location'] if 'f_Location' in at.session_state else None
    assert kept == (['Site H'] if same_bytes else None)
    # Reset filters treats the window as a filter, so a reload that keeps the filters keeps it too.
    assert (at.session_state['window'] == picked) is same_bytes


def test_load_sample_hides_first_run_guide():
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    assert any(e.label == 'How this works' for e in at.expander)
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not any(e.label == 'How this works' for e in at.expander)
    assert at.metric[0].value == '6,000'


def test_drill_clears_explorer_filters():
    import streamlit as st

    from ticket_analysis.app import state
    st.session_state['pages'] = {'explorer': None}
    st.session_state['ex_theme'] = ['Backup']
    st.session_state['ex_q'] = 'old search'
    st.session_state['ex_q_value'] = 'old search'
    try:
        state.drill(theme='Printing (Mac side)')
    except Exception:  # noqa: BLE001 - switch_page needs a running app; only the state change matters here
        pass
    assert 'ex_theme' not in st.session_state and 'ex_q' not in st.session_state
    assert 'ex_q_value' not in st.session_state
    assert st.session_state['drill'] == {'theme': 'Printing (Mac side)'}


def test_release_drill_matches_window_count(analyzed, package_rules):
    """Drilling a theme from the release screen must show exactly the window tickets it counted."""
    from ticket_analysis.app.screens.explorer import apply_drill
    from ticket_analysis.pipeline.releases import breakdown, phase_days, windows_for
    df = analyzed[0]
    mac = df[df['platform'] == 'macOS']
    rels = package_rules.releases['releases']
    rel = rels[0]
    ph = phase_days(rel, windows_for(rels), 20)
    bt = breakdown(mac, rel, rels, 'theme', 20).set_index('theme')
    theme = bt.index[0]
    got = apply_drill(mac, {'theme': theme, 'start': str(ph['window'][0]), 'end': str(ph['window'][-1]),
                            'business_days': True})
    assert len(got) == bt.loc[theme, 'window_tickets']


def test_release_switch_uses_each_release_window(reference):
    """Switching release must load that release's own rollout length, not keep the previous one."""
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    want = {r['name']: r for r in reference['releases']}
    for name in ('Release Bravo', 'Configuration Change Charlie', 'Release Alpha'):
        at.selectbox[0].select(name)
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        win = next(n for n in at.number_input if n.label == 'Rollout business days')
        assert win.value == want[name]['business_days']
        vals = {m.label: m.value for m in at.metric}
        assert vals['Excess tickets during rollout'] == f"{want[name]['excess_tickets']:+,}"


def test_clear_cache_forgets_data_in_one_click(tmp_path, monkeypatch):
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path / '.cache')
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    next(b for b in at.button if b.label == 'Yes, clear cached data').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert 'data' not in at.session_state
    assert any('Cached data cleared' in s.value for s in at.success)
    assert not at.metric


def test_no_match_lists_filters_and_offers_reset():
    at = AppTest.from_function(app_screen, args=('overview', {'f_platform': ['mobile']}), default_timeout=APP_TIMEOUT)
    at.run()
    assert any('Platform: Mobile' in w.value.replace('\\', '') for w in at.warning)  # md() escapes
    assert any('Window:' in w.value for w in at.warning)
    assert any(b.label == 'Reset filters' for b in at.button)


def test_release_impact_no_match_leaves_out_the_window():
    """The window does not apply on Release impact, so it is not one of the filters to blame."""
    at = AppTest.from_function(app_screen, args=('release_impact', {'f_platform': ['mobile']}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    warning = next(w.value for w in at.warning if 'match the current filters' in w.value)
    assert 'Platform: Mobile' in warning.replace('\\', '') and 'Window:' not in warning


def test_reopen_last_files_after_refresh(tmp_path, monkeypatch):
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path / '.cache')
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    assert not any(b.label.startswith('Reopen last files') for b in at.button)
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    fresh = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)  # a new browser session
    fresh.run()
    reopen = next(b for b in fresh.button if b.label == 'Reopen last files')
    # Captions are markdown, so the file name arrives escaped and renders as written.
    assert any(c.value.startswith('Last files: ' + state.md('synthetic_export.xlsx')) for c in fresh.caption)
    reopen.click()
    fresh.run()
    assert not fresh.exception, [e.value for e in fresh.exception]
    assert fresh.metric[0].value == '6,000'


def test_cache_keeps_only_recent_runs(tmp_path, monkeypatch):
    import os

    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path)
    for i in range(6):
        f = tmp_path / f'run{i}.pkl'
        f.write_bytes(b'x')
        os.utime(f, (1000 + i, 1000 + i))
    (tmp_path / state.LAST_FILES).write_bytes(b'x')
    os.utime(tmp_path / state.LAST_FILES, (1, 1))
    state.prune_cache(keep=3)
    assert sorted(p.name for p in tmp_path.iterdir()) == ['last_files.pkl', 'run3.pkl', 'run4.pkl', 'run5.pkl']


def test_damaged_cache_entry_is_computed_again(tmp_path, monkeypatch):
    from ticket_analysis import DEFAULT_RULES_DIR, PROJECT_DIR
    from ticket_analysis.app import state
    from ticket_analysis.pipeline.rules import load_rules
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path)
    p = PROJECT_DIR / 'synthetic_data' / 'synthetic_export.xlsx'
    files, rules = [(p.name, p.read_bytes())], load_rules(DEFAULT_RULES_DIR)
    state.load_and_analyze(files, rules)
    pkl = next(tmp_path.glob('*.pkl'))
    data = pkl.read_bytes()
    pkl.write_bytes(data[:len(data) // 2])
    out, _, _ = state.load_and_analyze(files, rules)
    assert len(out) == 6000
    assert oct(pkl.stat().st_mode & 0o777) == '0o600'
    assert not list(tmp_path.glob('.*.tmp'))


def test_remember_files_makes_an_old_file_private(tmp_path, monkeypatch):
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path)
    old = tmp_path / state.LAST_FILES
    old.write_bytes(b'x')
    old.chmod(0o644)
    state.remember_files([('a.xlsx', b'1')])
    assert oct(old.stat().st_mode & 0o777) == '0o600'
    assert state.last_files() == [('a.xlsx', b'1')]


def test_rules_folder_switch_back_takes_the_first_edit(tmp_path):
    import shutil

    from ticket_analysis import DEFAULT_RULES_DIR
    alt = tmp_path / 'alt'
    shutil.copytree(DEFAULT_RULES_DIR, alt)
    at = AppTest.from_function(app_screen, args=('load_data', None, False), default_timeout=APP_TIMEOUT)
    at.run()
    box = next(t for t in at.text_input if t.label == 'Rules folder')
    box.input(str(alt))
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert at.session_state['rules_dir'] == str(alt)
    next(t for t in at.text_input if t.label == 'Rules folder').input(str(DEFAULT_RULES_DIR))
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state['rules_dir'] == str(DEFAULT_RULES_DIR)
    assert any('classified again' in s.value for s in at.success)


def test_concurrent_cache_writes_of_one_key(tmp_path, monkeypatch):
    import threading

    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path)
    errors = []

    def write():
        try:
            state._write_private(tmp_path / 'k.pkl', b'x' * 5_000_000)
        except Exception as e:  # noqa: BLE001 - collected for the assert
            errors.append(e)
    threads = [threading.Thread(target=write) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert [p.name for p in tmp_path.iterdir()] == ['k.pkl']


def test_prune_removes_stale_temp_files_only(tmp_path, monkeypatch):
    import os

    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path)
    stale, live = tmp_path / '.k.pkl.a.tmp', tmp_path / '.k.pkl.b.tmp'
    stale.write_bytes(b'x')
    live.write_bytes(b'x')
    os.utime(stale, (1000, 1000))
    state.prune_cache()
    assert not stale.exists() and live.exists()


def test_followup_pairs_open_from_the_picker():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    pick = next(s for s in at.selectbox if s.label == 'Show the pairs for')
    assert pick.value is None and len(pick.options) > 1
    pick.select_index(1).run()
    assert not at.exception, [e.value for e in at.exception]
    frm, _ = at.selectbox(key='rd_pair').value
    assert any(set(t.value.columns) >= {'from', 'to'} and (t.value['from'] == frm).all() and len(t.value)
               for t in at.dataframe)


def test_new_data_drops_built_exports(analyzed):
    import streamlit as st

    from ticket_analysis.app import state
    out, info = analyzed
    st.session_state['xlsx'], st.session_state['html'] = b'old', '<old>'
    state.set_data(out, info, None, [('a.xlsx', b'')])
    assert 'xlsx' not in st.session_state and 'html' not in st.session_state


def test_an_all_loaded_drill_skips_the_window_and_sidebar_filters():
    import datetime as dt
    drill = {'theme': 'Printing (Mac side)', 'platform': 'macOS', 'all_loaded': True}
    at = AppTest.from_function(app_screen, args=('explorer', {'f_Location': ['Site A'], 'drill': drill,
                                                         'window': (dt.date(2031, 12, 1), dt.date(2031, 12, 1))}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    df = at.session_state['data']
    want = int(((df['theme'] == drill['theme']) & (df['platform'] == 'macOS')).sum())
    assert any(m.value.startswith(f'**{want:,}** tickets') for m in at.markdown)
    assert any('the window and sidebar filters are not applied' in i.value for i in at.info)


def test_sidebar_filter_survives_lost_widget_state():
    """A drill's first run has no widget values; the filter must come back from its kept copy."""
    at = AppTest.from_function(app_screen, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    site = next(m for m in at.sidebar.multiselect if m.label == 'Site')
    site.select(site.options[1]).run()
    picked = at.session_state['f_Location']
    assert picked
    caption = ' '.join(c.value for c in at.sidebar.caption)
    at.session_state['w_Location'] = []
    at.run()
    assert at.session_state['f_Location'] == picked
    assert next(m for m in at.sidebar.multiselect if m.label == 'Site').value == picked
    assert ' '.join(c.value for c in at.sidebar.caption) == caption


def test_theme_choice_kept_when_filter_reorders_themes():
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    box = next(s for s in at.selectbox if s.label == 'Theme')
    pick = box.options[2]
    box.select(pick).run()
    site = next(m for m in at.sidebar.multiselect if m.label == 'Site')
    for opt in site.options:
        site = next(m for m in at.sidebar.multiselect if m.label == 'Site')
        site.set_value([opt]).run()
        box = next(s for s in at.selectbox if s.label == 'Theme')
        if pick in box.options:
            assert box.value == pick


def test_same_theme_drilled_twice_is_preselected_again():
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    box = next(s for s in at.selectbox if s.label == 'Theme')
    first, other = box.options[0], box.options[1]
    at.session_state['drill'] = {'theme': first}
    at.session_state['drill_seq'] = 1
    at.run()
    next(s for s in at.selectbox if s.label == 'Theme').select(other).run()
    assert next(s for s in at.selectbox if s.label == 'Theme').value == other
    at.session_state['drill'] = {'theme': first}
    at.session_state['drill_seq'] = 2
    at.run()
    assert next(s for s in at.selectbox if s.label == 'Theme').value == first


def _rules_copy(tmp_path, drop=()):
    import shutil

    from ticket_analysis import DEFAULT_RULES_DIR
    rules = tmp_path / 'rules'
    shutil.copytree(DEFAULT_RULES_DIR, rules)
    for name in drop:
        (rules / f'{name}.yaml').unlink()
    return rules


def _save(at, note):
    next(t for t in at.text_input if t.label == 'What changed and why').input(note)
    next(b for b in at.button if b.label == 'Save rules').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def _dropped_tags_note_screen():
    import pandas as pd
    import streamlit as st

    from ticket_analysis.app.screens import rule_tuning
    st.session_state['data'] = pd.DataFrame({'tags': [['vpn'], []]})
    st.session_state['f_tag'] = ['vpn', 'retired_tag', 'old_tag']
    st.write('flash:' + rule_tuning._dropped_tags_note())


def test_dropped_tags_note_names_each_filtered_tag_no_ticket_carries():
    at = AppTest.from_function(_dropped_tags_note_screen, default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    flash = next(m.value for m in at.markdown if m.value.startswith('flash:'))
    assert flash.replace('\\', '') == ('flash: No ticket carries retired_tag, old_tag now, so the tag filter no '
                                        'longer includes them.')


def _spot_marks(at):
    return [r.value for r in at.radio if r.label.startswith('Mark for ')][:3]


def test_spot_check_marks_survive_a_seed_change_and_another_screen():
    """Streamlit drops a radio's state on a run that does not draw it."""
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    radios = [r for r in at.radio if r.label.startswith('Mark for ')]
    # Each mark's screen-reader name is its own ticket's; "Mark" alone was the same for all of them.
    assert len({r.label for r in radios}) == len(radios) > 1
    for r, mark in zip(radios, ('right', 'right', 'wrong')):
        r.set_value(mark)
    at.run()
    assert _spot_marks(at) == ['right', 'right', 'wrong']
    seed = next(n for n in at.number_input if n.label == 'Sample number')
    seed.set_value(2).run()
    assert _spot_marks(at) == ['unmarked'] * 3
    next(n for n in at.number_input if n.label == 'Sample number').set_value(1).run()
    assert _spot_marks(at) == ['right', 'right', 'wrong']
    at.session_state['_screen'] = 'overview'
    at.run()
    at.session_state['_screen'] = 'rule_tuning'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert next(n for n in at.number_input if n.label == 'Sample number').value == 1
    assert _spot_marks(at) == ['right', 'right', 'wrong']
    assert any(m.label == 'This sample' and m.value == '67%' for m in at.metric)


def test_spot_check_marks_are_kept_when_other_files_are_loaded():
    # Next month's export added to this one is another set of files; the marks judged tickets it still holds.
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    radios = [r for r in at.radio if r.label.startswith('Mark for ')]
    radios[0].set_value('wrong')
    radios[1].set_value('right')
    at.run()
    # A new session (the radios keep their own state within one) on files that hash otherwise.
    nxt = AppTest.from_function(app_screen, args=('rule_tuning', {'file_hashes': ['another set of files']}),
                                default_timeout=APP_TIMEOUT)
    nxt.run()
    assert not nxt.exception, [e.value for e in nxt.exception]
    assert nxt.session_state['file_hashes'] == ['another set of files']
    assert _spot_marks(nxt)[:2] == ['wrong', 'right']


def test_save_note_starts_empty_after_a_save(tmp_path):
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(_rules_copy(tmp_path))
    at.run()
    at.text_area[0].input(at.text_area[0].value + '\n# draft edit\n')
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    _save(at, 'first change')
    assert next(t for t in at.text_input if t.label == 'What changed and why').value == ''


def test_an_older_version_the_playbook_does_not_fit_can_be_discarded(tmp_path):
    """The kept playbook names a tag the older version lacks: the draft is invalid, but the way out stays."""
    import re
    rules = _rules_copy(tmp_path)
    tags = rules / 'history' / 'example-13' / 'tags.yaml'
    tags.write_text(re.sub(r'(?m)^  vpn_reinstall:.*\n', '', tags.read_text()))
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(rules)
    at.run()
    next(s for s in at.selectbox if s.label == 'Earlier version').select('example-13').run()
    next(b for b in at.button if b.label == 'Load this version into the draft').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("'vpn_reinstall' is not a tag" in e.value.replace('\\', '') for e in at.error)
    assert next(b for b in at.button if b.label == 'Save rules').disabled
    assert any(s.label == 'Earlier version' for s in at.selectbox)
    assert any(r.label.startswith('Mark for ') for r in at.radio)   # the Spot-check tab is still drawn
    next(b for b in at.button if b.label == 'Yes, discard the draft').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error and at.session_state['draft_texts'] == at.session_state['rules'].texts


def test_raw_yaml_file_choice_survives_applying_a_new_file(tmp_path):
    rules = _rules_copy(tmp_path, drop=('playbook',))
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(rules)
    at.run()
    next(s for s in at.selectbox if s.label == 'File').select('playbook').run()
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    assert next(s for s in at.selectbox if s.label == 'File').value == 'playbook'


def test_a_missing_playbook_can_be_added_in_raw_yaml(tmp_path):
    rules = _rules_copy(tmp_path, drop=('playbook',))
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(rules)
    at.run()
    next(s for s in at.selectbox if s.label == 'File').select('playbook').run()
    from ticket_analysis.pipeline.rules import load_rules
    text = at.text_area[0].value
    assert text.startswith(f"version: '{load_rules(rules).version}'\n") and 'plays: []' in text
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    _save(at, 'add a playbook')
    assert (rules / 'playbook.yaml').exists() and at.session_state['rules'].playbook['plays'] == []


def test_an_older_version_loaded_into_the_draft_keeps_the_playbook(tmp_path):
    rules = _rules_copy(tmp_path)
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(rules)
    at.run()
    next(s for s in at.selectbox if s.label == 'Earlier version').select('example-13').run()
    next(b for b in at.button if b.label == 'Load this version into the draft').click()
    at.run()
    assert any('It has no playbook.yaml, so the current one is kept.' in s.value for s in at.success)
    assert "version: 'example-13'" in at.session_state['draft_texts']['playbook']
    _save(at, 'roll back to example-13')
    assert (rules / 'playbook.yaml').exists() and at.session_state['rules'].playbook['plays']


def test_release_phase_rate_matches_the_ranking():
    """Same release, same baseline: the phase table and the ranking must show the same per-day rate."""
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    phases, rank = at.dataframe[0].value, at.dataframe[-1].value
    pick = next(s for s in at.selectbox if s.label == 'Release').value
    base = phases.loc[phases['phase'] == 'Before (baseline)', 'tickets_per_business_day'].iloc[0]
    assert base == rank.loc[rank['name'] == pick, 'baseline_per_day'].iloc[0]


@pytest.mark.parametrize('start, missing', [('2032-03-02', 'rollout'), ('2030-06-03', 'rollout'),
                                            ('2031-01-06', 'baseline')])
def test_release_outside_the_data_shows_no_change_by_theme(package_rules, start, missing):
    """A release listed before its date, or one dated before the data, has no window day to measure; one on the
    first data day has no baseline."""
    from ticket_analysis.pipeline.rules import rules_from_texts
    texts = dict(package_rules.texts)
    texts['releases'] = texts['releases'].replace(
        'releases:\n', f'releases:\n  - {{name: Release Outside, start: {start}, rollout_business_days: 8}}\n', 1)
    at = AppTest.from_function(app_screen, args=('release_impact', {'ri_pick_value': 'Release Outside'}),
                               default_timeout=APP_TIMEOUT)
    at.session_state['rules'] = rules_from_texts(texts)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.selectbox(key='ri_pick').value == 'Release Outside'
    assert any(i.value.startswith(f"No day of this release's {missing}") for i in at.info)
    assert not at.get('plotly_chart') or all('Excess tickets by theme' not in c.proto.spec
                                             for c in at.get('plotly_chart'))
    assert not any(c.value.startswith('Excess tickets by theme') for c in at.caption)


def test_release_chart_marks_other_release_in_its_span():
    import datetime as dt
    import json
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    next(s for s in at.selectbox if s.label == 'Release').select('Custom date…').run()
    next(d for d in at.date_input if d.label == 'Release or change date').set_value(dt.date(2031, 5, 28)).run()
    assert not at.exception, [e.value for e in at.exception]
    figs = [json.loads(c.proto.spec) for c in at.get('plotly_chart')]
    notes = [a.get('text', '') for f in figs for a in f.get('layout', {}).get('annotations', [])]
    assert any('Bravo' in n for n in notes)


def test_keyword_editor_with_no_rules():
    import yaml
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    rules = at.session_state['rules']
    th = yaml.safe_load(rules.texts['themes'])
    th['keyword_rules'] = []
    at.session_state['draft_texts'] = dict(rules.texts, themes=yaml.safe_dump(th, sort_keys=False))
    at.run()
    next(b for b in at.button if b.label == 'Apply keyword rules to draft').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_export_with_no_tickets_offers_nothing_to_build():
    import datetime as dt
    day = dt.date(2031, 1, 11)  # a Saturday with no tickets in the synthetic export
    at = AppTest.from_function(app_screen, args=('export', {'window_input': (day, day)}), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not [b for b in at.button if b.label.startswith('Build')]


class _Plant:
    def __reduce__(self):
        import os
        return (os.system, ('touch "$PLANT_MARK"',))


@pytest.mark.parametrize('how', ['open_folder', 'open_file', 'link'])
def test_cache_pickles_are_read_only_when_private(tmp_path, monkeypatch, how):
    import pickle
    from ticket_analysis.app import state
    cache, mark = tmp_path / 'cache', tmp_path / 'PWNED'
    cache.mkdir(mode=0o700)
    monkeypatch.setattr(state, 'CACHE_DIR', cache)
    monkeypatch.setenv('PLANT_MARK', str(mark))
    target = cache / state.LAST_FILES
    if how == 'link':
        real = tmp_path / 'elsewhere.pkl'
        real.write_bytes(pickle.dumps(_Plant()))
        real.chmod(0o600)
        target.symlink_to(real)
    else:
        target.write_bytes(pickle.dumps(_Plant()))
        target.chmod(0o666 if how == 'open_file' else 0o600)
        if how == 'open_folder':
            cache.chmod(0o777)
    assert state.last_files() is None
    assert not mark.exists()
    cache.chmod(0o700)


def test_a_foreign_analysis_cache_entry_is_ignored_and_rebuilt(tmp_path, monkeypatch):
    # Milestone M4: the folder is made 0700, a file others can write is never unpickled, and the load computes
    # the analysis again and writes its own private entry in its place.
    import os
    import pickle
    from ticket_analysis.app import state
    cache, mark = tmp_path / 'cache', tmp_path / 'PWNED'
    monkeypatch.setattr(state, 'CACHE_DIR', cache)
    monkeypatch.setenv('PLANT_MARK', str(mark))
    from ticket_analysis.example_notice import BUNDLED_EXPORT as export
    files = [(export.name, export.read_bytes())]
    rules = state.current_rules()
    df, _, _ = state.load_and_analyze(files, rules)
    assert oct(cache.stat().st_mode & 0o777) == '0o700'
    entry = cache / f'{state._cache_key(files, rules)}.pkl'
    entry.write_bytes(pickle.dumps(_Plant()))
    entry.chmod(0o666)
    again, _, _ = state.load_and_analyze(files, rules)
    assert not mark.exists() and len(again) == len(df) == 6000
    assert oct(entry.stat().st_mode & 0o777) == '0o600' and os.stat(entry).st_uid == os.geteuid()
    assert state._read_private(entry) is not None


def test_private_cache_pickle_still_reads(tmp_path, monkeypatch):
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path / 'cache')
    state.remember_files([('a.xlsx', b'x')])
    assert state.last_files() == [('a.xlsx', b'x')]


def test_cache_folder_can_be_moved_by_environment(tmp_path):
    import subprocess
    import sys
    out = subprocess.run([sys.executable, '-c', 'import ticket_analysis as t; print(t.CACHE_DIR)'],
                         env={'TICKET_ANALYSIS_CACHE': str(tmp_path), 'PYTHONPATH': '.'},
                         capture_output=True, text=True, check=True)
    assert out.stdout.strip() == str(tmp_path)


def test_repeat_devices_says_no_mac_tickets_when_others_match():
    at = AppTest.from_function(app_screen, args=('repeat_devices', {'f_platform': ['mobile']}), default_timeout=APP_TIMEOUT)
    at.run()
    assert any('No Mac tickets match' in w.value for w in at.warning)


def test_old_version_in_draft_lists_only_files_that_differ():
    from ticket_analysis.app.state import current_rules
    from ticket_analysis.pipeline.rules import set_version
    texts = {n: set_version(t, 'older-1') for n, t in current_rules().texts.items()}
    texts['themes'] += '\n# changed\n'
    at = AppTest.from_function(app_screen, args=('rule_tuning', {'draft_texts': texts}), default_timeout=APP_TIMEOUT)
    at.run()
    line = next(m.value for m in at.markdown if 'Draft changes in' in m.value)
    assert 'Draft changes in: **themes**.' in line


def test_hand_written_version_line_is_not_a_draft_change():
    import dataclasses

    from ticket_analysis.app.screens.rule_tuning import _changed
    from ticket_analysis.app.state import current_rules
    live = current_rules()
    edited = live.texts['tags'].replace(f"version: '{live.version}'", f'version: {live.version}  # hand edit')
    rules = dataclasses.replace(live, texts={**live.texts, 'tags': edited})
    assert _changed(dict(live.texts), rules) == []


def _window_box(at):
    return next(n for n in at.number_input if n.label == 'Rollout business days')


def test_release_and_repeat_choices_survive_a_visit_to_another_screen():
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    second = at.selectbox(key='ri_pick').options[1]
    at.selectbox(key='ri_pick').select(second).run()
    _window_box(at).set_value(4).run()

    def visit(name):
        at.session_state['_screen'] = name
        at.run()
        assert not at.exception, [e.value for e in at.exception]

    visit('explorer')
    visit('release_impact')
    assert at.selectbox(key='ri_pick').value == second
    assert _window_box(at).value == 4
    visit('repeat_devices')
    at.radio(key='rd_plat').set_value('All').run()
    second_asset = at.selectbox(key='rd_asset').options[1]
    at.selectbox(key='rd_asset').select(second_asset).run()
    at.selectbox(key='rd_pair').select_index(2).run()
    pair = at.selectbox(key='rd_pair').value
    at.text_input(key='rd_typed').input('mac-00001').run()
    visit('explorer')
    visit('repeat_devices')
    assert at.radio(key='rd_plat').value == 'All'
    assert at.selectbox(key='rd_asset').value == second_asset
    assert at.selectbox(key='rd_pair').value == pair
    assert at.text_input(key='rd_typed').value == 'mac-00001'
    visit('theme_detail')
    at.radio(key='td_freq').set_value('month').run()
    visit('explorer')
    visit('theme_detail')
    assert at.radio(key='td_freq').value == 'month'


def test_sidebar_describes_the_data_loaded_in_this_run():
    from ticket_analysis.pipeline.run import RunInfo
    at = AppTest.from_file('../app/streamlit_app.py', default_timeout=APP_TIMEOUT)
    at.session_state['info'] = RunInfo(rules_version='old-1', rows=1000, template_lines=0, template_lines_removed=0,
                                       seconds=0.0)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    line = next(c.value for c in at.sidebar.caption if 'tickets loaded' in c.value)
    assert '6,000 tickets loaded' in line and 'old-1' not in line


def test_each_asset_pick_sticks():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    opts = at.selectbox(key='rd_asset').options
    for i in (5, 7, 2, 9):
        at.selectbox(key='rd_asset').select(opts[i]).run()
        assert at.selectbox(key='rd_asset').value == opts[i]


def _select_row(at, key, row):
    # AppTest has no dataframe selection API; the widget state is what a click in the browser sends. The explorer's
    # table key follows its filters.
    key = at.session_state['_ex_key'] if key == 'ex_table' else key
    at.session_state[key] = {'selection': {'rows': [row], 'columns': [], 'cells': []}}
    at.run()


def test_a_newly_selected_row_moves_the_asset_box_once():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    opts = at.selectbox(key='rd_asset').options
    _select_row(at, 'rd_top', 3)
    assert at.selectbox(key='rd_asset').value == opts[3]
    at.selectbox(key='rd_asset').select(opts[7]).run()
    assert at.selectbox(key='rd_asset').value == opts[7]  # the row still selected does not undo the pick
    _select_row(at, 'rd_top', 1)
    assert at.selectbox(key='rd_asset').value == opts[1]


def test_rules_save_changes_the_release_window_shown():
    from ticket_analysis.pipeline.rules import rules_from_texts
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    first = at.selectbox(key='ri_pick').value
    configured = _window_box(at).value
    texts = dict(at.session_state['rules'].texts)
    texts['releases'] = texts['releases'].replace(f'rollout_business_days: {configured}}}',
                                                  f'rollout_business_days: {configured + 4}}}', 1)
    at.session_state['rules'] = rules_from_texts(texts)
    at.session_state['_screen'] = 'explorer'
    at.run()
    at.session_state['_screen'] = 'release_impact'
    at.run()
    assert at.selectbox(key='ri_pick').value == first
    assert _window_box(at).value == configured + 4


def test_saved_custom_date_outside_the_data_is_not_used():
    import datetime as dt
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.session_state['ri_pick_value'] = 'Custom date…'
    at.session_state['ri_date_value'] = dt.date(2000, 1, 3)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    hi = at.session_state['report'].coverage[-1][1]
    assert at.date_input(key='ri_date').value == hi - dt.timedelta(days=60)


def test_default_custom_date_is_inside_a_file_with_room_for_a_baseline():
    import datetime as dt

    from ticket_analysis.app.screens.release_impact import _default_date
    d = dt.date
    assert _default_date([(d(2031, 1, 6), d(2031, 12, 31))]) == d(2031, 11, 1)
    # The last file covers six weeks: counted back from its end, the date would fall in the gap.
    assert _default_date([(d(2031, 1, 6), d(2031, 4, 30)), (d(2031, 11, 20), d(2031, 12, 31))]) == d(2031, 3, 1)
    assert _default_date([(d(2031, 11, 20), d(2031, 12, 31))]) == d(2031, 11, 20)
    # No file long enough: still inside the last one, never in the gap before it.
    assert _default_date([(d(2031, 1, 6), d(2031, 3, 20)), (d(2031, 5, 1), d(2031, 6, 10))]) == d(2031, 5, 1)


def test_custom_label_matching_a_configured_release_keeps_both():
    import datetime as dt
    import json
    at = AppTest.from_function(app_screen, args=('release_impact', {
        'ri_pick_value': 'Custom date…', 'ri_date_value': dt.date(2031, 5, 28), 'ri_label_value': 'Release Bravo'}),
        default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    figs = [json.loads(c.proto.spec) for c in at.get('plotly_chart')]
    notes = {a.get('text', '') for f in figs for a in f.get('layout', {}).get('annotations', [])}
    # A label right of the middle reads "name ▼" so it runs leftwards; either way both releases are named.
    names = {t.replace('▼', '').strip() for t in notes}
    assert {'Release Bravo (custom)', 'Release Bravo'} <= names


def test_filter_does_not_move_the_saved_custom_date():
    """Site F's last Mac ticket is the day before the data ends; the date limits come from the loaded files."""
    import datetime as dt
    last = dt.date(2031, 12, 31)
    at = AppTest.from_function(app_screen, args=('release_impact', {
        'ri_pick_value': 'Custom date…', 'ri_date_value': last, 'f_Location': ['Site F']}),
        default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.date_input(key='ri_date').value == last
    assert at.session_state['ri_date_value'] == last


def test_typed_asset_with_a_trimmed_model_suffix_is_found():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    asset = at.selectbox(key='rd_asset').options[0]
    at.text_input(key='rd_typed').input(f'{asset.lower()} -').run()
    assert not at.exception, [e.value for e in at.exception]
    assert not any(i.value.startswith('No loaded ticket') for i in at.info) and not at.warning


def test_forgetting_data_forgets_screen_choices():
    import streamlit as st

    from ticket_analysis.app import state
    for k in state.VIEW_KEYS:
        st.session_state[k] = 'x'
    st.session_state['ri_base_value'] = 30
    state.forget_data()
    assert not any(k in st.session_state for k in state.VIEW_KEYS)
    assert st.session_state['ri_base_value'] == 30


# Usability sweep 1 (Stage 3).

def _rt(at, tab=None):
    """Rule tuning in at, opened on tab when given."""
    if tab:
        at.session_state['rt_tab_value'] = tab
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_unapplied_raw_yaml_survives_a_look_at_another_file():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    at.text_area[0].input(at.text_area[0].value + '\n# typed, not applied\n').run()
    assert any(c.value.startswith('Not applied yet') for c in at.caption)
    next(s for s in at.selectbox if s.label == 'File').select('tags').run()
    next(s for s in at.selectbox if s.label == 'File').select('themes').run()
    assert '# typed, not applied' in at.text_area[0].value


def test_playbook_draft_preview_says_where_a_new_play_shows():
    import yaml
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    rules = at.session_state['rules']
    pb = yaml.safe_load(rules.texts['playbook'])
    pb['plays'].insert(0, {'name': 'First check', 'kind': 'check', 'suggest': 'Look at {item} first.'})
    pb['plays'].append({'name': 'Last action', 'suggest': 'Do something about {item}.'})
    at.session_state['draft_texts'] = dict(rules.texts, playbook=yaml.safe_dump(pb, sort_keys=False))
    _rt(at)
    rows = next(d.value for d in at.dataframe if 'fits_but_not_shown' in d.value.columns).set_index('play')
    assert rows.loc['First check', 'fits_but_not_shown'] == '' and rows.loc['First check', 'shown_on'] != 'none'
    # Earlier plays fill card 1's three actions, so a play added at the end does not reach it.
    assert rows.loc['Last action', 'fits_but_not_shown']
    assert any(c.value.startswith('Fits but not shown') for c in at.caption)
    assert any(e.label.startswith('Suggestions that change on') for e in at.expander)


def test_several_rule_problems_are_listed_one_per_line():
    import yaml
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    rules = at.session_state['rules']
    pb = yaml.safe_load(rules.texts['playbook'])
    pb['plays'][0]['when'] = {'tag': ['no_such_tag', 'another_missing_tag']}
    at.session_state['draft_texts'] = dict(rules.texts, playbook=yaml.safe_dump(pb, sort_keys=False))
    _rt(at)
    err = next(e.value for e in at.error if 'found these problems' in e.value)
    assert err.count('\n- ') == 2


def test_new_files_say_the_filters_were_reset_and_can_apply_them_again():
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    # As if last month's files were loaded with a site filter set.
    at.session_state['file_hashes'] = ['last month']
    at.session_state['f_Location'] = ['Site D', 'Site Gone']
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    assert 'f_Location' not in at.session_state
    assert any('went back to the defaults' in i.value and 'Site D' in i.value for i in at.info)
    next(b for b in at.button if b.label == 'Apply the same filters to these files').click()
    at.run()
    assert at.session_state['f_Location'] == ['Site D']
    assert any('left out: Site Gone' in s.value for s in at.success)


def test_focus_names_the_window_and_filters_it_ranks_on():
    at = AppTest.from_function(app_screen, args=('focus', {'f_Location': ['Site D']}), default_timeout=APP_TIMEOUT)
    at.run()
    s, e = at.session_state['window']
    assert any(c.value == f'Ranked on {s} to {e}. Filters: Site: Site D.' for c in at.caption)
    # The score is a caption under the heading, not a metric column that a narrow pane cuts.
    assert not any(m.label == 'Score' for m in at.metric)
    assert any(c.value.startswith('Score ') for c in at.caption)
    ranking = next(e for e in at.expander if e.label.startswith('How themes are ranked'))
    assert any('business days before predicts' in m.value and m.value.endswith('The baseline length is set on Release impact.')
               for m in ranking.markdown)


def test_explorer_names_the_screen_a_drill_came_from_and_a_later_visit():
    at = AppTest.from_file('../app/streamlit_app.py', default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    next(b for b in at.button if b.label == 'Go to Focus').click()
    at.run()
    next(b for b in at.button if b.key == 'fo_open_1').click()
    at.run()
    assert at.info[0].value.startswith('Opened from Focus. Showing Theme: ')
    assert [p.proto.label for p in at.get('page_link')] == ['Back to Focus']
    at.session_state['page'] = 'overview'   # as if the user went to Overview and came back through the sidebar
    at.run()
    assert at.info[0].value.startswith('Still narrowed by an earlier click on Focus. Showing Theme: ')


def test_save_area_says_where_the_shipped_and_example_rules_lead():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    assert any(c.value.startswith('These are the shipped rules in the project folder') for c in at.caption)
    at.session_state['file_hashes'] = ['a real export']
    _rt(at)
    assert any(c.value.startswith('A version that starts with example- keeps') for c in at.caption)


def test_rule_tuning_opens_on_the_tab_last_used():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT), 'Spot-check')
    assert at.session_state['rt_tab'] == 'Spot-check'


def test_spot_check_counts_the_marks_on_every_sample():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    for r, mark in zip([r for r in at.radio if r.label.startswith('Mark for ')], ('right', 'right')):
        r.set_value(mark)
    at.run()
    next(n for n in at.number_input if n.label == 'Sample number').set_value(2).run()
    next(r for r in at.radio if r.label.startswith('Mark for ')).set_value('wrong').run()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics['This sample'] == '0%' and metrics['All samples'] == '67%'
    assert any(b.label == 'Download all marks as CSV' for b in at.get('download_button'))


def test_versions_list_newest_first_and_replacing_a_draft_says_so(tmp_path):
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(_rules_copy(tmp_path))
    _rt(at)
    from ticket_analysis.pipeline.rules import history_versions
    newest = history_versions(at.session_state['rules_dir'])[-1]
    box = next(s for s in at.selectbox if s.label == 'Earlier version')
    assert box.value == newest and box.options[0].startswith(f'{newest} · 20')
    at.text_area[0].input(at.text_area[0].value + '\n# draft edit\n')
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    # With a draft, loading a version asks first, as Discard does.
    assert not any(b.label == 'Load this version into the draft' for b in at.button)
    next(b for b in at.button if b.label == 'Yes, load it').click()
    at.run()
    assert any(s.value.endswith('Your draft changes to themes were replaced.') for s in at.success)
    next(b for b in at.button if b.label == 'Yes, discard the draft').click()
    at.run()
    assert any(s.value == 'Draft discarded.' for s in at.success)


def test_a_pick_in_the_asset_box_replaces_a_typed_id():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    opts = at.selectbox(key='rd_asset').options
    at.text_input(key='rd_typed').input(opts[5]).run()
    assert any(c.value.endswith('the typed ID. Clear the box to go back to the list.') for c in at.caption)
    at.selectbox(key='rd_asset').select(opts[2]).run()
    assert at.text_input(key='rd_typed').value == ''
    assert not any('the typed ID' in c.value for c in at.caption)
    df, (lo, hi) = at.session_state['data'], at.session_state['window']
    day = df['Created'].dt.date
    mine = df[(df['asset_id'] == opts[2]) & (df['platform'] == 'macOS') & (day >= lo) & (day <= hi)]
    timeline = next(d for d in at.dataframe if 'State' in d.value.columns)
    assert set(timeline.value['Number']) == set(mine['Number'])


def test_an_asset_without_tickets_in_view_says_why():
    import pandas as pd
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_input(key='rd_typed').input('MAC-999999').run()
    assert any(i.value == 'No loaded ticket has asset MAC\\-999999.' for i in at.info)
    df, start = at.session_state['data'], pd.Timestamp(at.session_state['window'][0])
    last = df[df['platform'] == 'macOS'].groupby('asset_id')['Created'].max()
    early = last[last < start].index[0]
    at.text_input(key='rd_typed').input(early).run()
    assert any('loaded ticket' in w.value and 'all outside the window or the filters' in w.value for w in at.warning)


def test_reopen_button_describes_the_files_and_an_old_cache_file_still_opens(tmp_path, monkeypatch):
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path / '.cache')
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    fresh = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    fresh.run()
    assert any(b.label == 'Reopen last files' for b in fresh.button)
    # The files in a caption: in the label the dates were cut at 800 px.
    label = next(c.value for c in fresh.caption if c.value.startswith('Last files: '))
    assert '6,000 tickets, 2031' in label and 'loaded 20' in label
    state._write_private(state.CACHE_DIR / state.LAST_FILES, [('a.xlsx', b'1')])
    assert state.last_load() == {'files': [('a.xlsx', b'1')]}


def test_export_file_names_carry_the_filters():
    from ticket_analysis.app.screens.export import filter_slug
    assert filter_slug({}) == ''
    assert filter_slug({'Location': ['Site H'], 'tag': ['vpn_reinstall']}) == 'Site-H-vpn-reinstall'
    assert len(filter_slug({'Location': [f'Site {c}' for c in 'ABCDEFGHIJKLMNOP']})) <= 40


def test_focus_labels_follow_the_ranking_level_and_show_a_worked_score():
    at = AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    assert [n.label for n in at.number_input] == ['Themes to show']
    ranking = next(e for e in at.expander if e.label.startswith('How themes are ranked'))
    assert any(m.value.startswith('For example, Item 1: ') for m in ranking.markdown)
    at.session_state['focus_by'] = 'subtheme'
    at.run()
    assert [n.label for n in at.number_input] == ['Sub-themes to show']
    assert any(e.label.startswith('How sub-themes are ranked') for e in at.expander)


def test_theme_detail_gives_a_mac_theme_share_of_mac_tickets():
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    labels = [m.label for m in at.metric]
    tickets = next(m for m in at.metric if m.label == 'Tickets')
    assert tickets.delta.endswith(' of Mac tickets') and 'Repeats (30 days before)' in labels
    assert 'No usable close note' in labels and 'Low-info tickets' not in labels


def test_explorer_and_release_impact_name_their_measures():
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    assert 'Matched by' in [m.label for m in at.multiselect]
    low = next(s for s in at.selectbox if s.label == 'No usable close note')
    assert low.options == ['any', 'only these', 'leave these out']
    low.select('only low-information').run()
    assert not at.exception, [e.value for e in at.exception]
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    after = next(m for m in at.metric if m.label == 'After phase vs baseline')
    assert after.value == 'n/a' or (after.value.startswith(('+', '-')) and after.delta == 'tickets per business day')


def test_explorer_search_and_filters_survive_another_screen():
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_input(key='ex_q').input('printer').run()
    theme = at.multiselect(key='ex_theme').options[0]
    at.multiselect(key='ex_theme').select(theme).run()
    at.session_state['_screen'] = 'overview'
    at.run()
    at.session_state['_screen'] = 'explorer'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.text_input(key='ex_q').value == 'printer'
    assert at.multiselect(key='ex_theme').value == [theme]


def test_rule_tuning_keeps_the_version_and_note_and_opens_the_preview_after_apply(tmp_path):
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(_rules_copy(tmp_path))
    _rt(at)
    at.text_area[0].input(at.text_area[0].value + '\n# draft edit\n')
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    assert at.session_state['rt_tab'] == 'Preview impact and save'
    assert any(s.value == 'Draft updated: themes.yaml. Its impact is below.' for s in at.success)
    next(t for t in at.text_input if t.label == 'New version').input('ours-1').run()
    next(t for t in at.text_input if t.label == 'What changed and why').input('printer rule').run()
    at.session_state['_screen'] = 'overview'
    at.run()
    at.session_state['_screen'] = 'rule_tuning'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert next(t for t in at.text_input if t.label == 'New version').value == 'ours-1'
    assert next(t for t in at.text_input if t.label == 'What changed and why').value == 'printer rule'


def test_keyword_edits_not_applied_yet_are_shown_again():
    import pandas as pd
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['kw_unapplied'] = (0, pd.DataFrame({'order': [1], 'theme': ['Printing (Mac side)'],
                                                         'pattern': ['plotter']}))
    _rt(at)
    assert any(c.value.startswith('Not applied yet. Click Apply keyword rules') for c in at.caption)


def test_release_impact_tables_open_their_tickets():
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert sum(c.value == 'Select a row to open its tickets.' for c in at.caption) >= 2


def _elements(node, out=None):
    """Every element under node, in page order."""
    out = [] if out is None else out
    for c in getattr(node, 'children', {}).values():
        out.append(c)
        _elements(c, out)
    return out


def test_the_explorer_names_the_keyword_rule_and_opens_a_ticket_above_the_table():
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    view = next(d for d in at.dataframe if 'theme_rule' in d.value.columns).value
    i = int(view['theme_rule'].notna().to_numpy().argmax())
    rule = int(view.iloc[i]['theme_rule'])
    assert view.iloc[i]['theme_basis'].startswith('Keyword in')
    _select_row(at, 'ex_table', i)
    assert not at.exception, [e.value for e in at.exception]
    assert any(f'({view.iloc[i]["theme_basis"]}, keyword rule {rule})' in m.value for m in at.markdown)
    els = _elements(at.main)
    head = next(k for k, e in enumerate(els) if type(e).__name__ == 'Subheader'
                and e.value.startswith(view.iloc[i]['Number']))
    table = next(k for k, e in enumerate(els) if type(e).__name__ == 'Dataframe' and 'theme_rule' in e.value.columns)
    assert head < table


def test_a_ticket_number_drill_opens_that_ticket(analyzed):
    from ticket_analysis.app.screens.explorer import apply_drill
    df = analyzed[0]
    num = df['Number'].iloc[10]
    assert apply_drill(df, {'number': num})['Number'].tolist() == [num]


def test_theme_detail_evidence_rows_open_their_tag_with_their_ticket_open():
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    theme = at.selectbox(key='td_theme').value
    ev = next(d for d in at.dataframe if 'snippet' in d.value.columns).value
    _select_row(at, 'td_ev_tbl', 1)
    drill = at.session_state['drill']
    assert drill['theme'] == theme and drill['open'] == ev.iloc[1]['open']
    from ticket_analysis.labels import tag_name
    assert tag_name(drill['tag']) == ev.iloc[1]['tag']
    # The explorer lists the tag's tickets, more than one, and opens the clicked one.
    at.session_state['_screen'] = 'explorer'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(_explorer_rows(at)) > 1 and _open(at)[0].startswith(drill['open'])


def test_theme_detail_documentation_gap_opens_those_tickets(analyzed, package_rules):
    import pandas as pd
    from ticket_analysis.app.screens.explorer import apply_drill
    from ticket_analysis.pipeline import metrics as M
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    exp = package_rules.expected_tags
    theme = next(t for t in at.selectbox(key='td_theme').options if exp.get(t))
    at.selectbox(key='td_theme').select(theme).run()
    line = next(m.value for m in at.markdown if m.value.startswith('Documentation gap: '))
    n = int(line.split(' of its ')[0].removeprefix('Documentation gap: ').replace(',', ''))
    at.button(key='td_docgap').click().run()
    assert at.session_state['drill'] == {'theme': theme, 'doc_gap': True}
    # The same tickets the Overview figure counts.
    win = at.session_state['data']
    s, e = at.session_state['window']
    win = win[(win['Created'] >= pd.Timestamp(s)) & (win['Created'] < pd.Timestamp(e) + pd.Timedelta(days=1))]
    assert len(apply_drill(win, {'theme': theme, 'doc_gap': True})) == n
    gaps = M.documentation_gaps(win[win['theme'] == theme], exp)
    assert round(n / (win['theme'] == theme).sum(), 3) == gaps.iloc[0]['documentation_gap']


def _theme_from_focus(subtheme):
    import streamlit as st

    from ticket_analysis.app import state as app_state
    from ticket_analysis.app.screens import theme_detail
    if 'data' not in st.session_state:
        from ticket_analysis import PROJECT_DIR
        p = PROJECT_DIR / 'synthetic_data' / 'synthetic_export.xlsx'
        files = [(p.name, p.read_bytes())]
        df, info, rep = app_state.load_and_analyze(files, app_state.current_rules())
        app_state.set_data(df, info, rep, files)
        st.session_state['page'] = 'focus'
        try:
            theme_detail.open_theme('Printing (Mac side)', subtheme)
        except Exception:  # noqa: BLE001 - the switch itself needs the running app; the state it leaves is what is tested
            pass
    pages = {'focus': st.Page(lambda: None, title='Focus', url_path='focus'),
             'theme': st.Page(theme_detail.render, title='Theme detail', url_path='theme')}
    st.session_state['pages'] = pages
    st.navigation(list(pages.values()), position='hidden')
    theme_detail.render()


def test_theme_detail_opened_from_focus_links_back_and_names_the_subtheme():
    at = AppTest.from_function(_theme_from_focus, args=('Mac print queue',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.selectbox(key='td_theme').value == 'Printing (Mac side)'
    df, (lo, hi) = at.session_state['data'], at.session_state['window']
    day = df['Created'].dt.date
    n = int(((df['theme'] == 'Printing (Mac side)') & (df['subtheme'] == 'Mac print queue')
             & (day >= lo) & (day <= hi)).sum())
    assert any(c.value.startswith('Opened from Focus for the sub-theme Mac print queue') and f'({n:,} tickets here)'
               in c.value for c in at.caption)
    # Another theme picked here is not what Focus opened, so the link back goes.
    at.selectbox(key='td_theme').select(next(o for o in at.selectbox(key='td_theme').options
                                             if o != 'Printing (Mac side)')).run()
    assert not any(c.value.startswith('Opened from Focus') for c in at.caption)


def test_the_asset_timeline_sits_right_under_top_assets():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    heads = [s.value for s in at.subheader]
    assert heads.index('Ticket timeline for one asset') == heads.index('Top assets') + 1


def test_a_release_ranking_row_shows_that_release():
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    rank = next(d for d in at.dataframe if 'rank' in d.value.columns).value
    row = next(i for i in range(len(rank)) if rank.iloc[i]['name'] != at.selectbox(key='ri_pick').value)
    want = rank.iloc[row]['name']
    _select_row(at, 'ri_rank_rows', row)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.selectbox(key='ri_pick').value == want
    # The row stays selected; a later pick in the box is not undone by it.
    other = next(o for o in at.selectbox(key='ri_pick').options if o not in (want, 'Custom date…'))
    at.selectbox(key='ri_pick').select(other).run()
    assert at.selectbox(key='ri_pick').value == other


def test_a_custom_release_date_goes_into_the_draft():
    import yaml
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    at.selectbox(key='ri_pick').select('Custom date…').run()
    at.text_input(key='ri_label').input('Office 2032 rollout').run()
    day = at.date_input(key='ri_date').value
    before = at.session_state['rules'].texts['releases']
    next(b for b in at.button if b.label == 'Add to releases.yaml in the draft').click()
    at.run()
    draft = at.session_state['draft_texts']['releases']
    assert yaml.safe_load(draft)['releases'][-1] == {'name': 'Office 2032 rollout', 'start': day,
                                                      'rollout_business_days': 5}
    # Only the new line is added: the comments and the aligned columns of the file stay.
    assert [ln for ln in draft.splitlines() if ln not in before.splitlines()] == [
        "  - {name: Office 2032 rollout, start: %s, rollout_business_days: 5}" % day]
    assert at.session_state['rt_tab_value'] == 'Preview impact and save'
    at.session_state['_screen'] = 'rule_tuning'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any('Office 2032 rollout added to releases.yaml' in s.value for s in at.success)


def test_text_not_applied_is_named_and_save_asks_before_dropping_it():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    at.text_area[0].input(at.text_area[0].value + '\n# applied\n')
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    at.selectbox(key='rt_raw_file').select('tags').run()
    at.text_area[0].input(at.text_area[0].value + '\n# typed, not applied\n').run()
    assert any(c.value.startswith(':material/edit_note: Typed and not applied to the draft yet: tags.yaml (Raw YAML)')
               for c in at.caption)
    assert not any(b.label == 'Save rules' for b in at.button)
    assert any(b.label == 'Save without it' for b in at.button)
    # Discard names it too.
    assert any('the text not applied in tags.yaml (Raw YAML)' in m.value for m in at.markdown)


def test_applying_the_keyword_table_keeps_the_comments_and_says_what_it_dropped():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    saved = at.session_state['rules'].texts['themes']
    at.text_area[0].input(at.text_area[0].value + '\n# typed in Raw YAML\n').run()
    next(b for b in at.button if b.label == 'Apply keyword rules to draft').click()
    at.run()
    draft = at.session_state['draft_texts']['themes']
    assert [ln for ln in saved.splitlines() if ln.lstrip().startswith('#')] == \
        [ln for ln in draft.splitlines() if ln.lstrip().startswith('#')]
    assert any(s.value.startswith('Draft updated: keyword rules.') and 'Raw YAML and not applied was dropped'
               in s.value for s in at.success)


def test_the_keyword_table_counts_the_tickets_each_rule_decides(analyzed, package_rules):
    import pandas as pd

    from ticket_analysis.app.screens.rule_tuning import rule_counts
    df = analyzed[0]
    rules = package_rules.themes['keyword_rules']
    want = df['theme_rule'].value_counts()
    kw = pd.DataFrame(rules, columns=['theme', 'pattern'])
    got = rule_counts(rules, df['theme_rule'], kw)
    assert got == [int(want.get(i, 0)) for i in range(1, len(rules) + 1)]
    assert sum(got) == int((df['theme_rule'] > 0).sum())
    # Matched by the rule, not its row: reordered, each keeps its count; a new rule has none.
    new = pd.DataFrame([{'theme': 'Backup', 'pattern': 'new'}] + rules[::-1], columns=['theme', 'pattern'])
    assert rule_counts(rules, df['theme_rule'], new) == [None] + got[::-1]
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    assert at.session_state['kw_visit'][2]['tickets'].tolist() == got


def test_loading_an_earlier_version_asks_first_only_with_a_draft(tmp_path):
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.session_state['rules_dir'] = str(_rules_copy(tmp_path))
    _rt(at)
    assert any(b.label == 'Load this version into the draft' for b in at.button)
    assert not any(b.label == 'Yes, load it' for b in at.button)


def test_a_move_between_themes_lists_all_its_tickets():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    rules = at.session_state['rules']
    at.session_state['draft_texts'] = dict(rules.texts, themes=rules.texts['themes'].replace(
        "pattern: '(?i)file ?vault|recovery key'", "pattern: 'NEVER-MATCHES'"))
    at.run()
    flows = next(d for d in at.dataframe if {'from', 'to', 'tickets'} <= set(d.value.columns)
                 and 'Number' not in d.value.columns).value
    moved = int(flows['tickets'].sum())
    assert any(c.value == f'{min(25, moved):,} of the {moved:,} moved tickets, picked at random.' for c in at.caption)
    k = int(flows['tickets'].to_numpy().argmax())
    _select_row(at, 'rt_flows', k)
    row = flows.iloc[k]
    shown = next(d for d in at.dataframe if 'Number' in d.value.columns and 'new_basis' in d.value.columns).value
    assert len(shown) == row['tickets'] and set(zip(shown['from'], shown['to'])) == {(row['from'], row['to'])}
    assert any(c.value == f'All {row["tickets"]:,} tickets of this move, of the {moved:,} moved tickets.'
               for c in at.caption)


def test_spot_check_samples_one_theme_and_names_the_rule():
    at = _rt(AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT))
    assert any('judges the saved rules, version' in c.value for c in at.caption)
    from ticket_analysis.app.state import md
    theme = at.selectbox(key='spot_theme').options[2]
    at.selectbox(key='spot_theme').select(theme).run()
    cards = [m.value for m in at.markdown if '→ **' in m.value]
    assert cards and all(f'→ **{md(theme)}** / ' in c and ', keyword rule ' in c for c in cards)


def test_a_failed_load_keeps_the_loaded_files():
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    # Past the example-rules refusal, so the file reaches validation.
    at.session_state['allow_example_rules'] = True
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    at.session_state['f_Location'] = ['Site H']
    at.file_uploader[0].set_value([('broken.xlsx', b'not a workbook',
                                    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')])
    at.run()
    next(b for b in at.button if b.label == 'Analyze uploaded files').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.session_state['data']) == 6000
    assert at.session_state['f_Location'] == ['Site H']
    assert any(i.value.startswith('The loaded files are unchanged: synthetic\\_export\\.xlsx') for i in at.info)


def test_build_all_puts_the_zip_beside_it():
    at = AppTest.from_function(app_screen, args=('export',), default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Build all').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    els = _elements(at.main)
    build = next(k for k, e in enumerate(els) if getattr(e, 'label', None) == 'Build all')
    zipped = next(k for k, e in enumerate(els) if type(e).__name__ != 'Block'
                  and 'Download all four, internal (.zip)' in str(getattr(e, 'proto', '')))
    first_card = next(k for k, e in enumerate(els) if type(e).__name__ == 'Markdown'
                      and e.value == '#### Findings report')
    assert build < zipped < first_card


def test_overview_names_the_key_figures_as_the_snapshot_does(analyzed, package_rules):
    from ticket_analysis.export.common import ExportContext
    at = AppTest.from_function(app_screen, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    shown = [m.label for m in at.metric][:5]
    assert shown == ['Tickets', 'Mac tickets', 'Unique Mac assets', 'Mobile tickets', 'Escalated (all platforms)']
    measures = set(ExportContext.build(*analyzed, package_rules).aggregate_tables()['Summary']['measure'])
    assert set(shown) <= measures and 'No usable close note (all platforms)' in measures


def test_tag_and_platform_filters_show_readable_names():
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    tag = next(m for m in at.sidebar.multiselect if m.label == 'Tag')
    assert tag.help and 'cause, a fix or a status' in tag.help
    assert all('_' not in o for o in tag.options) and any(' ' in o for o in tag.options)
    platform = next(m for m in at.sidebar.multiselect if m.label == 'Platform')
    assert set(platform.options) <= {'macOS', 'Mobile', 'Windows'} and 'Mobile' in platform.options
    # The stored values stay the filter's values: a saved filter keeps working.
    tag.select(tag.options[0]).run()
    from ticket_analysis.app.state import tags_in
    from ticket_analysis.labels import tag_name
    [kept] = at.session_state['f_tag']
    assert kept in tags_in(at.session_state['data']) and tag_name(kept) == tag.options[0]
    view = next(d for d in at.dataframe if 'theme_rule' in d.value.columns).value
    assert not view['tags'].str.contains('_').any() and not view['platform'].isin(['mobile', 'windows']).any()
    basis = next(m for m in at.multiselect if m.label == 'Matched by')
    assert 'Keyword in short description' in basis.options and 'keyword-short' not in basis.options


def test_the_drill_banner_reads_in_words():
    from ticket_analysis.app.screens.explorer import drill_text
    assert drill_text({'theme': 'Backup', 'subtheme': 'Time Machine', 'tag': 'self_service_fix'}) == \
        'Theme: Backup; Sub-theme: Time Machine; Tag: self service fix'
    assert drill_text({'start': '2031-02-11', 'end': '2031-02-20', 'platform': 'macOS', 'business_days': True,
                       'theme': 'VPN'}) == 'Platform: macOS; Theme: VPN; created 2031-02-11 to 2031-02-20, weekdays only'
    at = AppTest.from_function(app_screen, args=('explorer', {'drill': {'tag': 'self_service_fix'},
                                                              'drill_from': 'theme_detail'}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert at.info[0].value.startswith('Opened from another screen. Showing Tag: self service fix')


def test_release_impact_says_rollout_for_the_release_days():
    at = AppTest.from_function(app_screen, args=('release_impact',), default_timeout=APP_TIMEOUT)
    at.run()
    assert any(n.label == 'Rollout business days' for n in at.number_input)
    assert any(m.label == 'Excess tickets during rollout' for m in at.metric)
    assert not any('window' in m.label.lower() for m in at.metric)
    assert any(m.label == 'During rollout' for m in at.metric) or \
        any('During rollout' in str(d.value.to_dict()) for d in at.dataframe)


def test_theme_detail_shows_the_no_usable_note_share_and_tag_names():
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    low = next(m for m in at.metric if m.label == 'No usable close note')
    assert low.value.endswith('%') and ' of the ' in low.help
    basis = next(d for d in at.dataframe if 'basis' in d.value.columns).value
    assert not basis['basis'].isin(['category', 'keyword-short', 'keyword-long', 'none']).any()
    ev = next(d for d in at.dataframe if 'snippet' in d.value.columns).value
    assert not ev['tag'].str.contains('_').any()


def test_repeat_devices_names_the_repeat_measure_as_everywhere_else():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    assert any(m.label == 'Repeats (30 days before)' for m in at.metric)


def test_tag_table_evidence_and_filter_text_show_tag_names_and_drill_the_stored_one():
    from ticket_analysis.app.state import tags_in
    from ticket_analysis.labels import tag_name
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    tbl = next(d for d in at.dataframe if list(d.value.columns[:1]) == ['tag']).value
    assert not tbl['tag'].str.contains('_').any()
    _select_row(at, 'td_tag_tbl', 0)
    stored = at.session_state['drill']['tag']
    assert stored in tags_in(at.session_state['data']) and tag_name(stored) == tbl['tag'].iloc[0]

    snake = sorted(t for t in tags_in(at.session_state['data']) if '_' in t)[0]
    at = AppTest.from_function(app_screen, args=('focus', {'f_tag': [snake]}), default_timeout=APP_TIMEOUT)
    at.run()
    assert any(f'Filters: Tag: {tag_name(snake)}.' in c.value for c in at.caption)
    at = AppTest.from_function(_filters_text, args=(snake,), default_timeout=APP_TIMEOUT)
    at.run()
    assert at.text[0].value == f'Platform: Mobile | Tag: {tag_name(snake)}'

    at = AppTest.from_function(app_screen, args=('explorer', {'drill': {'tag': snake}}), default_timeout=APP_TIMEOUT)
    at.run()
    _select_row(at, 'ex_table', 0)
    assert any(f'**{tag_name(snake)}**: ' in m.value for m in at.markdown)
    assert not any(f'`{snake}`' in m.value for m in at.markdown)


def _filters_text(tag):
    import streamlit as st

    from ticket_analysis.app import state
    st.session_state['f_platform'] = ['mobile']
    st.session_state['f_tag'] = [tag]
    st.text(' | '.join(state.active_filters()))


def _column_of(at, test):
    """The column holding the first element that passes test, or None when it is outside any column."""
    for col in at.columns:
        if any(test(e) for e in _elements(col)):
            return col
    return None


def _is(kind, text):
    return lambda e: type(e).__name__ == kind and (getattr(e, 'value', None) == text or getattr(e, 'label', None) == text)


def test_charts_that_cut_their_names_in_half_columns_are_full_width():
    at = AppTest.from_function(app_screen, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    assert _column_of(at, _is('Subheader', 'Mac themes')) is None
    assert _column_of(at, _is('Subheader', 'Weekly trend (Mac)')) is None
    at = AppTest.from_function(app_screen, args=('theme_detail',), default_timeout=APP_TIMEOUT)
    at.run()
    assert _column_of(at, _is('Subheader', 'Sub-themes')) is None and _column_of(at, _is('Subheader', 'Tag rates')) is None
    # Metrics in two rows of two, so no label is cut on a laptop or at 800 px.
    for name in ('Tickets', 'Escalated', 'Repeats (30 days before)', 'No usable close note'):
        assert abs(_column_of(at, _is('Metric', name)).weight - 1 / 2) < 1e-6


def test_release_impact_rows_keep_the_lengths_together_and_metrics_uncut():
    at = AppTest.from_function(app_screen, args=('release_impact', {'ri_pick_value': 'Custom date…'}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    for name in ('Baseline business days', 'Rollout business days', 'After business days'):
        assert abs(_column_of(at, _is('NumberInput', name)).weight - 1 / 3) < 1e-6
    add = _column_of(at, _is('Button', 'Add to releases.yaml in the draft'))
    assert add is _column_of(at, _is('DateInput', 'Release or change date')) or abs(add.weight - 1 / 3) < 1e-6
    assert _column_of(at, _is('Button', 'Add to releases.yaml in the draft')) is not \
        _column_of(at, _is('Selectbox', 'Release'))
    for name in ('Change vs baseline', 'Excess tickets during rollout', 'After phase vs baseline'):
        assert abs(_column_of(at, _is('Metric', name)).weight - 1 / 2) < 1e-6
    import re
    specs = ' '.join(c.proto.spec for c in at.get('plotly_chart')).replace(' ', '')
    assert not re.search(r'"title":\{"text":"[^"]', specs)
    assert any(c.value == 'Mac tickets per business day.' for c in at.caption)


def test_repeat_devices_puts_figures_above_the_chart_and_names_the_heatmap_in_a_caption():
    at = AppTest.from_function(app_screen, args=('repeat_devices',), default_timeout=APP_TIMEOUT)
    at.run()
    for name in ('Assets with tickets', 'More than one ticket', 'Repeats (30 days before)'):
        assert abs(_column_of(at, _is('Metric', name)).weight - 1 / 2) < 1e-6
    assert any(c.value.startswith('Rows: the theme of a ticket.') for c in at.caption)
    specs = [c.proto.spec for c in at.get('plotly_chart')]
    assert not any('Assets by number of tickets' in s or 'next ticket theme' in s for s in specs)
    assert any('Tickets per asset: %{x}' in s and 'Assets: %{y:,}' in s for s in specs)


def test_rule_tuning_buttons_sit_together_and_the_version_picker_is_wide():
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    assert _column_of(at, _is('Button', 'Save rules')) is None
    if any(s.label == 'Earlier version' for s in at.selectbox):
        assert abs(_column_of(at, _is('Selectbox', 'Earlier version')).weight - 2 / 3) < 1e-6


def test_overview_platforms_and_export_window_read_as_elsewhere():
    at = AppTest.from_function(app_screen, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    spec = next(c.proto.spec for c in at.get('plotly_chart') if '"Mobile"' in c.proto.spec)
    assert '"mobile"' in spec  # the click still sends the stored value
    at = AppTest.from_function(app_screen, args=('export',), default_timeout=APP_TIMEOUT)
    at.run()
    assert any(m.value.startswith('Analysis window **') for m in at.markdown)


def _explorer_rows(at):
    return next(d for d in at.dataframe if 'theme_rule' in d.value.columns).value


def _open(at):
    return [s.value for s in at.subheader if s.value.startswith('INC')]


def test_the_explorer_keeps_the_open_ticket_across_screens_and_searches():
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    num = _explorer_rows(at).iloc[3]['Number']
    _select_row(at, 'ex_table', 3)
    assert _open(at)[0].startswith(num)
    at.session_state['_screen'] = 'overview'
    at.run()
    at.session_state['_screen'] = 'explorer'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert _open(at) and _open(at)[0].startswith(num)
    # A search that leaves it out says so, instead of showing whichever ticket now sits at its row.
    at.text_input(key='ex_q').input('no ticket has this phrase').run()
    assert not _open(at) and any(c.value.startswith(f'{num} you had open is not in this list') for c in at.caption)
    # One that keeps it keeps it open, at its new row.
    at.text_input(key='ex_q').input(num).run()
    assert _open(at)[0].startswith(num)


def test_previous_and_next_step_through_the_list_and_close_ends_it():
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    rows = _explorer_rows(at)
    _select_row(at, 'ex_table', 0)
    nav = {b.key: b for b in at.button if b.key in ('ex_prev', 'ex_next', 'ex_close')}
    assert nav['ex_prev'].disabled and not nav['ex_next'].disabled
    assert (nav['ex_prev'].proto.shortcut, nav['ex_next'].proto.shortcut) == ('alt+up', 'alt+down')
    at.button(key='ex_next').click().run()
    at.button(key='ex_next').click().run()
    assert _open(at)[0].startswith(rows.iloc[2]['Number'])
    assert any(c.value.startswith(f'Ticket 3 of {len(rows):,}') for c in at.caption)
    at.button(key='ex_prev').click().run()
    assert _open(at)[0].startswith(rows.iloc[1]['Number'])
    at.button(key='ex_close').click().run()
    assert not _open(at)


def test_a_pasted_list_of_ticket_numbers_finds_those_tickets_and_names_the_missing():
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.run()
    want = _explorer_rows(at)['Number'].iloc[[0, 5]].tolist()
    at.text_input(key='ex_q').input(f'{want[0]}, {want[1].lower()}\nINC000000001').run()
    assert sorted(_explorer_rows(at)['Number']) == sorted(want)
    assert any(c.value == '2 of 3 ticket numbers found; not in the loaded files: INC000000001.' for c in at.caption)
    # The copyable list holds the same numbers, newest first.
    assert sorted(at.code[0].value.split(', ')) == sorted(want)
    # A loaded ticket outside the window is named as such and can be opened with the others.
    import pandas as pd
    df = at.session_state['data']
    s, _ = at.session_state['window']
    old = df.loc[df['Created'] < pd.Timestamp(s), 'Number'].iloc[0]
    at.text_input(key='ex_q').input(f'{want[0]} {old}').run()
    assert any(c.value == f'1 of 2 ticket numbers found; loaded but not in this list (window, filters, or the '
                          f'filter from another screen): {old}.' for c in at.caption)
    at.button(key='ex_numbers_all').click().run()
    assert at.session_state['drill'] == {'numbers': [n for n in df['Number'] if n in (want[0], old)],
                                         'all_loaded': True}
    # Opened from the explorer itself: no "Opened from Ticket explorer", and a long list is named in part.
    again = AppTest.from_function(app_screen, default_timeout=APP_TIMEOUT, args=(
        'explorer', {'drill': at.session_state['drill'], 'drill_from': 'explorer', 'drill_fresh': True}))
    again.run()
    assert again.info[0].value.startswith('Showing Tickets: ')
    from ticket_analysis.app.screens.explorer import _numbers_text
    assert _numbers_text([f'INC{i}' for i in range(40)]) == 'INC0, INC1, INC2 and 37 more'
    assert _numbers_text(['INC1', 'INC2']) == 'INC1, INC2'
    from ticket_analysis.app.screens.explorer import number_list
    assert number_list('INC1 INC2') == ['INC1', 'INC2'] and number_list('INC1') is None
    assert number_list('printer INC2') is None


def test_a_ticket_number_drill_from_another_screen_opens_the_ticket(analyzed):
    num = analyzed[0]['Number'].iloc[10]
    at = AppTest.from_function(app_screen, args=('explorer', {'drill': {'number': num}, 'drill_fresh': True}),
                               default_timeout=APP_TIMEOUT)
    at.run()
    assert _open(at)[0].startswith(num)


def test_the_window_box_sets_quick_lengths_and_shows_custom_dates_as_custom():
    import datetime as dt
    at = AppTest.from_function(app_screen, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    df = at.session_state['data']
    lo, hi = df['Created'].min().date(), df['Created'].max().date()
    assert at.selectbox(key='window_pick').value == '180'
    # Custom dates is not offered until dates are picked by hand: chosen, it changed nothing.
    assert 'custom' not in at.selectbox(key='window_pick').options
    at.selectbox(key='window_pick').select('90').run()
    assert at.session_state['window'] == (hi - dt.timedelta(days=89), hi)
    assert at.date_input(key='window_input').value == (hi - dt.timedelta(days=89), hi)
    at.selectbox(key='window_pick').select('month').run()
    last = hi if (hi + dt.timedelta(days=1)).day == 1 else hi.replace(day=1) - dt.timedelta(days=1)
    assert at.session_state['window'] == (last.replace(day=1), last)
    at.selectbox(key='window_pick').select('all').run()
    assert at.session_state['window'] == (lo, hi)
    at.date_input(key='window_input').set_value((lo + dt.timedelta(days=3), hi - dt.timedelta(days=3))).run()
    assert at.selectbox(key='window_pick').value == 'custom'
    assert 'Custom dates' in at.selectbox(key='window_pick').options
    from ticket_analysis.pipeline.metrics import last_full_month
    assert last_full_month(dt.date(2031, 1, 6), dt.date(2031, 12, 15)) == (dt.date(2031, 11, 1), dt.date(2031, 11, 30))
    # Data from 20 November to 15 December covers no whole month; 1 to 28 November gave 1 November to 31 October.
    assert last_full_month(dt.date(2031, 11, 20), dt.date(2031, 12, 15)) is None
    assert last_full_month(dt.date(2031, 11, 1), dt.date(2031, 11, 28)) is None
    assert last_full_month(dt.date(2031, 11, 1), dt.date(2031, 11, 30)) == (dt.date(2031, 11, 1), dt.date(2031, 11, 30))
    # Without a whole month the box does not offer one.
    short = AppTest.from_function(app_screen, args=('overview',), default_timeout=APP_TIMEOUT)
    short.run()
    d = short.session_state['data']
    short.session_state['data'] = d[(d['Created'] >= '2031-11-01') & (d['Created'] < '2031-11-29')]
    nov = (dt.date(2031, 11, 1), dt.date(2031, 11, 28))
    short.session_state['window'] = nov
    short.session_state['window_input'] = nov
    short.run()
    assert not short.exception, [e.value for e in short.exception]
    assert 'Last full calendar month' not in short.selectbox(key='window_pick').options


def test_spot_check_marks_the_rest_right_in_one_click_and_clears_a_sample():
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    radios = [r for r in at.radio if r.key and r.key.startswith('spot_')]
    radios[0].set_value('wrong').run()
    next(b for b in at.button if b.label == 'Mark the unmarked ones right').click().run()
    marks = [r.value for r in at.radio if r.key and r.key.startswith('spot_')]
    assert marks.count('wrong') == 1 and marks.count('right') == len(marks) - 1
    assert any(m.label == 'This sample' and m.value == f'{(len(marks) - 1) / len(marks):.0%}'
               for m in at.metric)
    assert at.button(key='spot_open_wrong').label == 'Open 1 ticket'
    kept = at.session_state['spot_marks']
    assert sum(v == 'right' for v in kept.values()) == len(marks) - 1
    at.button(key='spot_clear').click().run()
    assert {r.value for r in at.radio if r.key and r.key.startswith('spot_')} == {'unmarked'}


def test_raw_yaml_keeps_the_file_after_a_look_at_another_screen():
    at = AppTest.from_function(app_screen, args=('rule_tuning',), default_timeout=APP_TIMEOUT)
    at.run()
    at.selectbox(key='rt_raw_file').select('playbook').run()
    at.session_state['_screen'] = 'explorer'
    at.run()
    at.session_state['_screen'] = 'rule_tuning'
    at.run()
    assert at.selectbox(key='rt_raw_file').value == 'playbook'


def test_a_logged_action_can_be_deleted_and_the_owner_is_offered_again():
    from ticket_analysis.pipeline import actions as A
    A.add({'title': 'First', 'theme': 'Backup', 'subtheme': '', 'date': '2031-11-01', 'status': 'done',
           'owner': 'Mac engineering', 'note': ''})
    A.add({'title': 'Logged twice', 'theme': 'Backup', 'subtheme': '', 'date': '2031-11-01', 'status': 'done',
           'owner': 'Mac engineering', 'note': ''})
    at = AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    assert all(t.value == 'Mac engineering' for t in at.text_input if t.label == 'Owner (team)')
    # The editor's state is what a row deletion in the browser sends.
    at.session_state['fo_actions_0'] = {'edited_rows': {}, 'added_rows': [], 'deleted_rows': [1]}
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    at.button(key='fo_actions_del').click().run()
    assert [a['title'] for a in A.read()] == ['First']


def test_every_app_chart_has_its_numbers_in_a_table_too():
    # Theme detail's trend and Release impact's daily line had none; a screen reader gets nothing from a plot.
    for screen, label, col in (('theme_detail', 'Weekly data', 'week'), ('release_impact', 'Daily data', 'day')):
        at = AppTest.from_function(app_screen, args=(screen,), default_timeout=APP_TIMEOUT)
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        box = next(e for e in at.expander if e.label == label)
        shown = box.dataframe[0].value
        assert col in shown and len(shown) and shown['tickets'].sum() > 0
