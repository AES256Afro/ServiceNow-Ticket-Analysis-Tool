"""Choices kept between sessions (settings.py), the app screens that keep them, and the CLI run that writes every
file into one folder."""
import shutil
import zipfile
from pathlib import Path

import pytest

from ticket_analysis import DEFAULT_RULES_DIR, settings
from ticket_analysis.__main__ import main
from ticket_analysis.example_notice import BUNDLED_EXPORT as EXPORT

from .conftest import APP_TIMEOUT, app_screen

AppTest = pytest.importorskip('streamlit.testing.v1').AppTest
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def _load_screen():
    import streamlit as st

    from ticket_analysis.app.screens import load_data
    st.session_state['pages'] = {}
    load_data.render()


def _bare(screen):
    """One screen in a session with no data loaded."""
    import importlib

    import streamlit as st
    st.session_state['pages'] = {}
    importlib.import_module(f'ticket_analysis.app.screens.{screen}').render()


def _session(screen, extra=None):
    """app_screen without the sidebar, then the end-of-run write streamlit_app does."""
    from ticket_analysis.app import state
    from ticket_analysis.tests.conftest import app_screen
    app_screen(screen, extra, False)
    state.save_view()


def _own_rules(tmp_path) -> Path:
    own = tmp_path / 'own rules'
    shutil.copytree(DEFAULT_RULES_DIR, own, ignore=shutil.ignore_patterns('history'))
    return own


@pytest.fixture(scope='module')
def later_export(tmp_path_factory):
    """The newest 3,500 tickets of the bundled export (about seven months) moved 60 days on and renumbered: a
    later file, longer than the 90-day window carried over."""
    import pandas as pd
    raw = pd.read_excel(EXPORT)
    part = raw.head(3500).copy()  # newest first
    part['Number'] = [f'INC9{i:06d}' for i in range(len(part))]
    part['Created'] = pd.to_datetime(part['Created']) + pd.Timedelta(days=60)
    out = tmp_path_factory.mktemp('later') / 'incident.xlsx'
    part.to_excel(out, index=False)
    return out


def test_a_typed_folder_loses_quotes_and_expands_home():
    assert settings.folder('  "~/rules" ') == Path.home() / 'rules'
    assert settings.folder("'/srv/rules'") == Path('/srv/rules')


def test_settings_merge_and_survive_a_damaged_file(tmp_path):
    settings.update(rules_dir=str(tmp_path))
    settings.update(view={'focus_top': 5})
    assert settings.read() == {'rules_dir': str(tmp_path), 'view': {'focus_top': 5}}
    assert settings.rules_dir() == tmp_path
    settings.update(rules_dir=str(tmp_path / 'gone'))
    assert settings.rules_dir() is None
    settings.SETTINGS_FILE.write_text('{not json')
    assert settings.read() == {}


def test_the_rules_folder_chosen_in_the_app_is_used_next_session_and_by_the_cli(tmp_path, capsys):
    own = _own_rules(tmp_path)
    at = AppTest.from_function(app_screen, args=('load_data', None, False), default_timeout=APP_TIMEOUT)
    at.run()
    # Pasted from Finder with quotes: still the folder.
    next(t for t in at.text_input if t.label == 'Rules folder').input(f'"{own}"')
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert settings.rules_dir() == own.resolve()
    again = AppTest.from_function(app_screen, args=('load_data', None, False), default_timeout=APP_TIMEOUT)
    again.run()
    assert not again.exception, [e.value for e in again.exception]
    assert Path(next(t for t in again.text_input if t.label == 'Rules folder').value).resolve() == own.resolve()
    assert Path(again.session_state['rules'].source).resolve() == own.resolve()
    assert main(['methodology', '--export', str(EXPORT), '--out', str(tmp_path / 'm.md')]) == 0
    assert f'from {own.resolve()}' in capsys.readouterr().err


def test_a_remembered_folder_that_no_longer_loads_gives_the_shipped_rules_and_says_so(tmp_path):
    own = _own_rules(tmp_path)
    (own / 'themes.yaml').write_text('keyword_rules: [\n')
    settings.update(rules_dir=str(own))
    at = AppTest.from_function(app_screen, args=('load_data', None, False), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any('could not be loaded' in w.value and 'shipped rules are used' in w.value for w in at.warning)


def test_switching_rules_folders_asks_before_dropping_a_draft(tmp_path):
    own = _own_rules(tmp_path)
    # Another organization's rules: a copy word for word would keep the draft (see the test below).
    (own / 'tags.yaml').write_text((own / 'tags.yaml').read_text() + '# our own tags\n')
    at = AppTest.from_function(app_screen, args=('rule_tuning', None, False), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_area[0].input(at.text_area[0].value + '\n# draft edit\n')
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    at.session_state['_screen'] = 'load_data'
    at.run()
    # The same folder again (its files edited outside the app) keeps the draft.
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert 'draft_texts' in at.session_state
    next(t for t in at.text_input if t.label == 'Rules folder').input(str(own))
    at.run()
    assert not any(b.label == 'Use this rules folder' for b in at.button)
    next(b for b in at.button if b.label == 'Switch and discard the draft').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert 'draft_texts' not in at.session_state
    assert any('draft changes to themes were discarded' in s.value for s in at.success)


def test_view_settings_come_back_in_the_next_session_and_can_be_undone():
    first = AppTest.from_function(_session, args=('focus',), default_timeout=APP_TIMEOUT)
    first.run()
    end = first.session_state['data']['Created'].max().date()
    import datetime as dt
    first.session_state['window'] = (end - dt.timedelta(days=89), end)
    first.session_state['f_Location'] = ['Site H']
    first.session_state['focus_by'] = 'subtheme'
    first.session_state['focus_top'] = 5
    first.session_state['focus_cmp'] = 30
    first.run()
    assert not first.exception, [e.value for e in first.exception]
    assert settings.read()['view'] == {'filters': {'Location': ['Site H']}, 'window_days': 90,
                                       'focus_by': 'subtheme', 'focus_top': 5, 'focus_cmp': 30,
                                       'ri_base': None, 'ri_after': None}
    nxt = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    nxt.run()
    next(b for b in nxt.button if b.label == 'Load the bundled synthetic export').click()
    nxt.run()
    assert not nxt.exception, [e.value for e in nxt.exception]
    s = nxt.session_state
    assert s['f_Location'] == ['Site H'] and s['focus_by'] == 'subtheme' and s['focus_top'] == 5
    assert s['focus_cmp'] == 30
    assert (s['window'][1] - s['window'][0]).days == 89
    assert any(i.value.startswith('Settings from the last session were applied') for i in nxt.info)
    next(b for b in nxt.button if b.label == 'Use the defaults instead').click()
    nxt.run()
    assert 'f_Location' not in nxt.session_state and 'focus_by' not in nxt.session_state
    assert 'focus_cmp' not in nxt.session_state
    assert (nxt.session_state['window'][1] - nxt.session_state['window'][0]).days == 179


def test_a_screen_without_data_reopens_the_last_files_in_place():
    from ticket_analysis.app import state
    state.remember_files([(EXPORT.name, EXPORT.read_bytes())])
    at = AppTest.from_function(_bare, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label.startswith('Reopen last files')).click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.title[0].value == 'Overview' and len(at.session_state['data']) == 6000
    assert not any(b.label.startswith('Reopen last files') for b in at.button)


def test_load_guide_starts_closed_once_files_were_loaded_before():
    from ticket_analysis.app import state
    state.remember_files([(EXPORT.name, EXPORT.read_bytes())])
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    assert not next(e for e in at.expander if e.label == 'How this works').proto.expanded


@pytest.mark.parametrize('add', [True, False])
def test_added_files_keep_the_filters_and_other_files_keep_the_window_length(later_export, add):
    import datetime as dt
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    end = at.session_state['data']['Created'].max().date()
    picked = (end - dt.timedelta(days=89), end)
    at.session_state['window'] = picked
    at.session_state['f_Location'] = ['Site H']
    at.run()
    at.file_uploader[0].set_value((later_export.name, later_export.read_bytes(), XLSX))
    at.run()
    label = 'Add to the loaded files' if add else 'Analyze uploaded files'
    next(b for b in at.button if b.label == label).click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    s = at.session_state
    new_end = s['data']['Created'].max().date()
    assert new_end > end
    if add:
        assert len(s['files']) == 2 and len(s['data']) == 9500
        assert s['f_Location'] == ['Site H'] and s['window'] == picked
    else:
        assert len(s['files']) == 1 and 'f_Location' not in s
        assert s['window'] == (new_end - dt.timedelta(days=89), new_end)
        assert any('keeps its length, 90 days' in i.value for i in at.info)


def test_export_build_all_builds_every_file_and_offers_one_zip():
    at = AppTest.from_function(app_screen, args=('export',), default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Build all').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert all(at.session_state[k] for k in ('findings', 'xlsx', 'html'))
    assert any(b.label == 'Download all four as a .zip' for b in at.get('download_button'))


def test_the_zip_holds_each_file_under_its_own_name():
    import io

    from ticket_analysis.app.screens.export import bundle
    names = {'findings': 'f.md', 'xlsx': 'w.xlsx', 'html': 's.html', 'note': 'm.md'}
    raw = bundle({'findings': '# F', 'xlsx': b'PK', 'html': '<p>', 'note': 'M'}, names)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert sorted(z.namelist()) == sorted(names.values())
        assert z.read('w.xlsx') == b'PK' and z.read('f.md') == b'# F'


def test_cli_all_writes_the_four_files_named_like_the_export_screen(tmp_path):
    out = tmp_path / 'reports' / 'december'
    (tmp_path / 'reports').mkdir()
    assert main(['all', '--export', str(EXPORT), '--out-dir', str(out), '--last-days', '90']) == 0
    names = sorted(p.name for p in out.iterdir())
    kinds = {'methodology_': '.md', 'ticket_analysis_': '.xlsx', 'ticket_findings_': '.md', 'ticket_snapshot_': '.html'}
    stamps = set()
    for n in names:
        pre = next(k for k in kinds if n.startswith(k))
        assert n.endswith(kinds[pre])
        stamps.add(n[len(pre):].rsplit('.', 1)[0])
    assert len(names) == 4 and len(stamps) == 1 and stamps.pop().endswith('_2031-10-03_2031-12-31')


def test_cli_refuses_an_output_it_cannot_write_before_loading(tmp_path, capsys):
    assert main(['findings', '--export', str(EXPORT), '--out', str(tmp_path)]) == 2
    assert 'must name a file in a folder that exists' in capsys.readouterr().err
    assert main(['all', '--export', str(EXPORT), '--out-dir', str(tmp_path / 'no' / 'such')]) == 2
    assert 'the folder above it does not exist' in capsys.readouterr().err
    (tmp_path / 'f').write_text('')
    assert main(['all', '--export', str(EXPORT), '--out-dir', str(tmp_path / 'f')]) == 2
    assert 'is a file, not a folder' in capsys.readouterr().err


def test_reclassifying_reuses_the_loaded_frame_and_gives_what_a_fresh_load_gives(monkeypatch):
    from ticket_analysis import PROJECT_DIR
    from ticket_analysis.app import state
    from ticket_analysis.pipeline.rules import load_rules
    files = [(EXPORT.name, EXPORT.read_bytes())]
    loaded, _, rep = state.load_and_analyze(files, load_rules(DEFAULT_RULES_DIR))
    other = load_rules(PROJECT_DIR / 'rules_example')
    fresh, info, _ = state.load_and_analyze(files, other)
    for p in state.CACHE_DIR.glob('*.pkl'):
        if p.name != state.LAST_FILES:
            p.unlink()

    def no_excel(_files):
        raise AssertionError('the export was read again')
    monkeypatch.setattr(state, 'load_exports', no_excel)
    again, info2, _ = state.load_and_analyze(files, other, (loaded, rep))
    assert again.equals(fresh) and list(again.columns) == list(fresh.columns)
    assert {**vars(info), 'seconds': 0} == {**vars(info2), 'seconds': 0}


def _rules_screen(screen='rule_tuning'):
    return AppTest.from_function(app_screen, args=(screen, None, False), default_timeout=APP_TIMEOUT)


def test_another_rules_folder_starts_a_new_draft_even_without_changes(tmp_path):
    own = _own_rules(tmp_path)
    (own / 'tags.yaml').write_text((own / 'tags.yaml').read_text() + '# our own tags\n')
    at = _rules_screen()
    at.run()
    assert 'draft_texts' in at.session_state  # Rule tuning opened: a draft equal to the shipped rules
    at.session_state['_screen'] = 'load_data'
    at.run()
    next(t for t in at.text_input if t.label == 'Rules folder').input(str(own))
    at.run()
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    at.session_state['_screen'] = 'rule_tuning'
    at.run()
    assert any(m.value.endswith('No draft changes.') for m in at.markdown)


def test_a_copy_of_the_rules_folder_keeps_the_draft(tmp_path):
    own = _own_rules(tmp_path)
    at = _rules_screen()
    at.run()
    at.text_area[0].input(at.text_area[0].value + '\n# draft edit\n')
    next(b for b in at.button if b.label == 'Apply YAML to draft').click()
    at.run()
    at.session_state['_screen'] = 'load_data'
    at.run()
    next(t for t in at.text_input if t.label == 'Rules folder').input(str(own))
    at.run()
    # Same rules word for word: nothing to discard, so no question.
    assert not any(b.label == 'Switch and discard the draft' for b in at.button)
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state['rules_dir'] == str(own)
    assert '# draft edit' in at.session_state['draft_texts']['themes']


def test_an_unsaved_draft_comes_back_in_the_next_session():
    first = _rules_screen()
    first.run()
    first.text_area[0].input(first.text_area[0].value + '\n# draft edit\n')
    next(b for b in first.button if b.label == 'Apply YAML to draft').click()
    first.run()
    kept = settings.read()['draft']
    assert kept['changed'] == ['themes'] and '# draft edit' in kept['texts']['themes']
    second = _rules_screen()
    second.run()
    assert any(m.value.startswith(f'A draft from {kept["saved"].replace("-", chr(92) + "-")} was not saved')
               for m in second.markdown)
    next(b for b in second.button if b.label == 'Restore the draft').click()
    second.run()
    assert not second.exception, [e.value for e in second.exception]
    assert '# draft edit' in second.session_state['draft_texts']['themes']
    assert any(s.value == 'Draft restored. Its impact is below.' for s in second.success)
    # Discarded, it is gone for the session after too.
    next(b for b in second.button if b.label == 'Yes, discard the draft').click()
    second.run()
    assert settings.read().get('draft') is None
    third = _rules_screen()
    third.run()
    assert not any(b.label == 'Restore the draft' for b in third.button)


def test_a_kept_draft_is_not_offered_against_other_rules(tmp_path):
    first = _rules_screen()
    first.run()
    first.text_area[0].input(first.text_area[0].value + '\n# draft edit\n')
    next(b for b in first.button if b.label == 'Apply YAML to draft').click()
    first.run()
    kept = settings.read()['draft']
    settings.update(draft=kept | {'base': 'saved since'})
    second = _rules_screen()
    second.run()
    assert not any(b.label == 'Restore the draft' for b in second.button)
    assert settings.read().get('draft') is None


def test_spot_check_marks_come_back_for_the_same_files():
    first = _rules_screen()
    first.run()
    for r, mark in zip([r for r in first.radio if r.label == 'Mark'], ('right', 'wrong')):
        r.set_value(mark)
    first.run()
    second = _rules_screen()
    second.run()
    assert [r.value for r in second.radio if r.label == 'Mark'][:2] == ['right', 'wrong']
    assert {m.label: m.value for m in second.metric}['Spot-check accuracy'] == '50%'


def test_uploads_join_the_last_files_in_a_new_session(later_export):
    from ticket_analysis.app import state
    state.remember_files([(EXPORT.name, EXPORT.read_bytes())])
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    assert next(b for b in at.button if b.label == 'Add to the last files').disabled
    at.file_uploader[0].set_value([('incident.xlsx', later_export.read_bytes(), XLSX)])
    at.run()
    next(b for b in at.button if b.label == 'Add to the last files').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert [n for n, _ in at.session_state['files']] == [EXPORT.name, 'incident.xlsx']
    assert len(at.session_state['data']) == 6000 + 3500


def test_a_look_at_spot_check_writes_no_marks_file():
    from ticket_analysis.app import state
    at = _rules_screen()
    at.run()
    assert not list(state.CACHE_DIR.glob('*.marks'))
    next(r for r in at.radio if r.label == 'Mark').set_value('right').run()
    assert len(list(state.CACHE_DIR.glob('*.marks'))) == 1
