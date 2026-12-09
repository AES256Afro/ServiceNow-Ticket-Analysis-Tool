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
    # These tests load files made from the bundled export with the shipped rules, as the tool allows when asked.
    st.session_state.setdefault('allow_example_rules', True)
    load_data.render()


def _bare(screen):
    """One screen in a session with no data loaded; _screen in session state switches it."""
    import importlib

    import streamlit as st
    st.session_state['pages'] = {}
    importlib.import_module(f'ticket_analysis.app.screens.{st.session_state.get("_screen", screen)}').render()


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


def test_an_added_month_overlaps_as_a_note_and_a_loaded_file_can_be_left_out(later_export):
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    assert not any(s.key == 'ld_drop_pick' for s in at.selectbox)
    at.file_uploader[0].set_value((later_export.name, later_export.read_bytes(), XLSX))
    at.run()
    at.button(key='ld_add').click().run()
    assert not at.exception, [e.value for e in at.exception]
    pick = at.selectbox(key='ld_drop_pick')
    assert pick.options[0].startswith('synthetic_export.xlsx: 6,000 rows, 2031-01-06 to ')
    assert pick.options[1].startswith('incident.xlsx: 3,500 rows, ')
    pick.select(0).run()
    at.button(key='ld_drop').click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert set(at.session_state['data']['source_file']) == {'incident.xlsx'}
    # A replace like any other: Go back brings the first file back.
    assert any(b.key == 'ld_prev' for b in at.button)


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
    assert any('could not be loaded' in w.value and 'shipped example rules are used' in w.value for w in at.warning)


def test_the_cli_names_the_app_chosen_rules_folder_that_no_longer_loads(tmp_path, capsys):
    own = _own_rules(tmp_path)
    (own / 'themes.yaml').write_text('keyword_rules: [\n')
    settings.update(rules_dir=str(own))
    assert main(['methodology', '--export', str(EXPORT), '--out', str(tmp_path / 'm.md')]) == 2
    err = capsys.readouterr().err
    assert f'error: rules folder {own} (last chosen in the app; --rules picks another): ' in err
    # Named on the command line, the folder is the user's own words: the error stays as it was.
    assert main(['methodology', '--export', str(EXPORT), '--out', str(tmp_path / 'm.md'), '--rules', str(own)]) == 2
    assert 'last chosen in the app' not in capsys.readouterr().err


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
    # A filter set for a look is not kept: only the filters of a report built here are.
    assert settings.read()['view']['filters'] == {}
    first.session_state['_screen'] = 'export'
    first.run()
    next(b for b in first.button if b.label == 'Build findings report').click().run()
    assert settings.read()['view'] == {'filters': {'Location': ['Site H']}, 'window_days': 90, 'window_preset': None,
                                       'focus_by': 'subtheme', 'focus_top': 5, 'focus_cmp': 30,
                                       'ri_base': None, 'ri_after': None, 'ri_pick': None}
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


def test_a_default_window_is_not_kept_as_a_length():
    import pandas as pd
    # A first export of 91 days opens on all 91 of them; kept as 91 days, a 180-day export next session opened on
    # its last 91.
    first = AppTest.from_function(_session, args=('focus',), default_timeout=APP_TIMEOUT)
    first.run()
    d = first.session_state['data']
    from ticket_analysis.app import state
    first.session_state['data'] = d[d['Created'] >= d['Created'].max() - pd.Timedelta(days=90)]
    first.session_state['window'] = state.default_window(first.session_state['data'])
    first.run()
    assert settings.read()['view']['window_days'] is None


def test_the_last_full_month_is_kept_as_itself_not_as_a_day_count(tmp_path, capsys):
    import datetime as dt

    from ticket_analysis.pipeline import metrics as M
    assert M.last_full_month(dt.date(2031, 1, 6), dt.date(2031, 3, 14)) == (dt.date(2031, 2, 1), dt.date(2031, 2, 28))
    assert M.last_full_month(dt.date(2031, 1, 6), dt.date(2031, 1, 31)) is None
    first = AppTest.from_function(_session, args=('focus',), default_timeout=APP_TIMEOUT)
    first.run()
    first.session_state['window'] = (dt.date(2031, 12, 1), dt.date(2031, 12, 31))
    first.run()
    assert not first.exception, [e.value for e in first.exception]
    assert settings.read()['view']['window_preset'] == 'month'
    nxt = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    nxt.run()
    next(b for b in nxt.button if b.label == 'Load the bundled synthetic export').click()
    nxt.run()
    assert nxt.session_state['window'] == (dt.date(2031, 12, 1), dt.date(2031, 12, 31))
    assert 'window: last full calendar month' in nxt.session_state['view_toast']
    # The command line takes the month by name: 30 days kept as a count would start on 2 December.
    settings.update(view={'window_days': 30, 'window_preset': 'month'})
    out = tmp_path / 'f.md'
    assert main(['findings', '--export', str(EXPORT), '--out', str(out)]) == 0
    err = capsys.readouterr().err
    assert 'window: last full calendar month' in err and 'window 2031-12-01 to 2031-12-31' in err
    settings.update(view={'window_days': 30, 'window_preset': None})
    assert main(['findings', '--export', str(EXPORT), '--out', str(out)]) == 0
    assert 'window 2031-12-02 to 2031-12-31' in capsys.readouterr().err


def test_cli_filter_takes_a_tag_as_the_app_shows_it_and_names_fields_as_typed(tmp_path, capsys):
    out = tmp_path / 'f.md'
    assert main(['findings', '--export', str(EXPORT), '--out', str(out), '--no-saved-view',
                 '--filter', 'tag=vpn reinstall', '--filter', 'site=Nowhere', '--filter', 'site=Site A']) == 0
    err = capsys.readouterr().err
    assert 'warning: no loaded ticket has site Nowhere' in err
    assert 'Tag: vpn reinstall' in out.read_text() and 'no loaded ticket has tag' not in err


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


def test_kept_files_that_no_longer_load_are_reported_on_load_data(tmp_path):
    # Reopened from another screen, the failed report was stored bare and Load data, which unpacks
    # (report, files kept), stopped with a TypeError.
    import io

    import pandas as pd

    from ticket_analysis.app import state
    buf = io.BytesIO()
    pd.read_excel(EXPORT).drop(columns='Assignment Group').to_excel(buf, index=False)
    state.remember_files([('incident.xlsx', buf.getvalue())])
    at = AppTest.from_function(_bare, args=('overview',), default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label.startswith('Reopen last files')).click()
    at.run()
    assert any('could not be analyzed' in e.value for e in at.error)
    at.session_state['_screen'] = 'load_data'
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any('Assignment Group' in e.value for e in at.error)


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
        # The last 90 days, as the Window box named it: they end on the new last day.
        assert s['f_Location'] == ['Site H'] and s['window'] == (new_end - dt.timedelta(days=89), new_end)
    else:
        assert len(s['files']) == 1 and 'f_Location' not in s
        assert s['window'] == (new_end - dt.timedelta(days=89), new_end)
        assert any('keeps its length, 90 days' in i.value for i in at.info)


def test_other_files_drop_the_open_ticket_marks_and_drill_and_a_rules_reload_keeps_the_drill(later_export):
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    df = at.session_state['data']
    at.session_state['drill'] = {'theme': df['theme'].iloc[0]}
    at.session_state['ex_table_value'] = df.index[0]
    at.session_state['ex_q_value'] = 'printer'
    at.session_state['spot_marks'] = {(df['Number'].iloc[0], '', df['theme'].iloc[0], ''): 'right'}
    at.run()
    # The same files again, as a rules save or rules folder reload does: the drill still applies.
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state['drill'] == {'theme': df['theme'].iloc[0]}
    at.file_uploader[0].set_value((later_export.name, later_export.read_bytes(), XLSX))
    at.run()
    next(b for b in at.button if b.label == 'Analyze uploaded files').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    for k in ('drill', 'ex_table_value', 'ex_q_value', 'spot_marks'):
        assert k not in at.session_state, k


def test_added_files_keep_dates_picked_by_hand(later_export):
    import datetime as dt
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    end = at.session_state['data']['Created'].max().date()
    picked = (end - dt.timedelta(days=100), end - dt.timedelta(days=11))
    at.session_state['window'] = picked
    at.run()
    at.file_uploader[0].set_value((later_export.name, later_export.read_bytes(), XLSX))
    at.run()
    next(b for b in at.button if b.label == 'Add to the loaded files').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state['window'] == picked


def test_export_build_all_builds_every_file_and_offers_one_zip():
    at = AppTest.from_function(app_screen, args=('export',), default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Build all').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert all(at.session_state[k] for k in ('findings', 'xlsx', 'html'))
    assert any(b.label == 'Download all four, internal (.zip)' for b in at.get('download_button'))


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
    kinds = {'ticket_methodology_': '.md', 'ticket_workbook_': '.xlsx', 'ticket_findings_': '.md',
             'ticket_snapshot_': '.html'}
    stamps = set()
    for n in names:
        pre = next(k for k in kinds if n.startswith(k))
        assert n.endswith(kinds[pre])
        stamps.add(n[len(pre):].rsplit('.', 1)[0])
    assert len(names) == 4 and len(stamps) == 1 and stamps.pop().endswith('_2031-10-03_2031-12-31')


def test_cli_all_files_the_month_like_save_to_a_folder_and_can_leave_the_workbook_out(tmp_path, capsys):
    settings.update(reports_dir=str(tmp_path / 'filed'))
    assert main(['all', '--export', str(EXPORT), '--start', '2031-12-01', '--end', '2031-12-31',
                 '--no-workbook']) == 0
    names = sorted(p.name for p in (tmp_path / 'filed' / '2031-12').iterdir())
    assert len(names) == 3 and not any(n.startswith('ticket_workbook_') for n in names)
    assert str(tmp_path / 'filed' / '2031-12') in capsys.readouterr().out


def test_cli_writes_a_report_to_standard_output_and_reads_a_folder_of_exports(tmp_path, capsys):
    folder = tmp_path / 'exports'
    folder.mkdir()
    shutil.copy(EXPORT, folder / EXPORT.name)
    (folder / '~$lock.xlsx').write_bytes(b'')
    assert main(['findings', '--export', str(folder), '--out', '-', '--last-days', '30']) == 0
    got = capsys.readouterr()
    assert got.out.startswith('# ') and 'wrote' not in got.out
    assert not (tmp_path / '-').exists() and not (Path.cwd() / '-').exists()
    assert main(['workbook', '--export', str(EXPORT), '--out', '-']) == 2
    assert 'cannot take the workbook' in capsys.readouterr().err
    (folder / EXPORT.name).unlink()
    (folder / '~$lock.xlsx').unlink()
    assert main(['findings', '--export', str(folder), '--out', str(tmp_path / 'f.md')]) == 2
    assert 'is a folder with no .xlsx file in it' in capsys.readouterr().err


def test_cli_reads_the_files_the_app_loaded_last(tmp_path, capsys):
    from ticket_analysis.app import state
    # The test cache is shared; another test's app session may have kept files.
    (state.CACHE_DIR / state.LAST_FILES).unlink(missing_ok=True)
    assert main(['findings', '--last-files', '--out', str(tmp_path / 'f.md')]) == 2
    assert 'keeps no last files' in capsys.readouterr().err
    state.remember_files([(EXPORT.name, EXPORT.read_bytes())])
    try:
        assert main(['findings', '--last-files', '--out', str(tmp_path / 'f.md'), '--last-days', '30']) == 0
        assert 'window 2031-12-02 to 2031-12-31' in capsys.readouterr().err
    finally:
        (state.CACHE_DIR / state.LAST_FILES).unlink(missing_ok=True)


def test_cli_window_defaults_to_the_apps_180_days():
    from ticket_analysis import __main__ as cli
    from ticket_analysis.app import state
    assert cli.DEFAULT_WINDOW_DAYS == state.DEFAULT_WINDOW_DAYS


def test_cli_default_window_is_the_last_180_days(tmp_path, capsys):
    assert main(['findings', '--export', str(EXPORT), '--out', str(tmp_path / 'f.md'), '--no-saved-view']) == 0
    assert 'window 2031-07-05 to 2031-12-31' in capsys.readouterr().err


def test_cli_window_starts_no_earlier_than_the_loaded_data_as_in_the_app(tmp_path, capsys):
    import pandas as pd
    raw = pd.read_excel(EXPORT)
    dec = tmp_path / 'incident.xlsx'
    raw[pd.to_datetime(raw['Created']) >= '2031-12-01'].to_excel(dec, index=False)
    assert main(['findings', '--export', str(dec), '--out', str(tmp_path / 'f.md'), '--no-saved-view',
                 '--allow-example-rules']) == 0
    # state.set_window_days gives the app 2031-12-01 to 2031-12-31 for this file.
    assert 'window 2031-12-01 to 2031-12-31' in capsys.readouterr().err
    assert '- Analysis window: 2031-12-01 to 2031-12-31 (31 days)' in (tmp_path / 'f.md').read_text(encoding='utf-8')


def test_a_settings_file_that_cannot_be_written_is_reported(tmp_path, monkeypatch, capsys):
    # The kept list is what next month's comparison reads; a silent failure left the user to find out then.
    ro = tmp_path / 'ro'
    ro.mkdir()
    monkeypatch.setattr(settings, 'SETTINGS_FILE', ro / 'settings.json')
    ro.chmod(0o500)
    try:
        assert settings.update(view={}) is False
        assert main(['findings', '--export', str(EXPORT), '--out', str(tmp_path / 'f.md')]) == 0
        err = capsys.readouterr().err
        assert "warning: The ranked list for next month's comparison could not be kept: " in err
        assert 'cannot be written' in err
    finally:
        ro.chmod(0o700)
    assert settings.update(view={}) is True


def test_last_files_on_a_core_install_is_an_error_not_a_traceback(monkeypatch, capsys):
    import sys

    import ticket_analysis.app as app
    monkeypatch.setitem(sys.modules, 'streamlit', None)
    monkeypatch.delitem(sys.modules, 'ticket_analysis.app.state', raising=False)
    monkeypatch.delattr(app, 'state', raising=False)
    assert main(['findings', '--last-files', '--out', '-']) == 2
    assert 'this install has no app (Streamlit is not installed)' in capsys.readouterr().err


def test_cli_help_names_the_exit_statuses_files_and_version(capsys):
    from ticket_analysis import PROJECT_DIR, __version__
    with pytest.raises(SystemExit) as done:
        main(['--version'])
    assert done.value.code == 0 and capsys.readouterr().out.strip().endswith(__version__)
    with pytest.raises(SystemExit):
        main(['--help'])
    shown = ' '.join(capsys.readouterr().out.split())
    assert 'Exit status: 0 done' in shown and '2 the command could not run' in shown
    readme = (PROJECT_DIR / 'README.md').read_text(encoding='utf-8')
    for name in ('TICKET_ANALYSIS_SETTINGS', 'TICKET_ANALYSIS_ACTIONS', 'TICKET_ANALYSIS_CACHE'):
        assert name in shown and name in readme


def test_check_takes_a_folder_of_exports_as_the_export_commands_do(tmp_path, capsys):
    # It stopped on "cannot be read as an .xlsx workbook ([Errno 21] Is a directory)".
    shutil.copy(EXPORT, tmp_path / EXPORT.name)
    assert main(['check', '--export', str(tmp_path)]) == 0
    assert '"passed": true' in capsys.readouterr().out
    empty = tmp_path / 'empty'
    empty.mkdir()
    assert main(['check', '--export', str(empty)]) == 2
    assert 'is a folder with no .xlsx file in it' in capsys.readouterr().err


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
    for r, mark in zip([r for r in first.radio if r.label.startswith('Mark for ')], ('right', 'wrong')):
        r.set_value(mark)
    first.run()
    second = _rules_screen()
    second.run()
    assert [r.value for r in second.radio if r.label.startswith('Mark for ')][:2] == ['right', 'wrong']
    assert {m.label: m.value for m in second.metric}['This sample'] == '50%'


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
    next(r for r in at.radio if r.label.startswith('Mark for ')).set_value('right').run()
    assert len(list(state.CACHE_DIR.glob('*.marks'))) == 1


def test_cli_takes_the_view_last_set_in_the_app_unless_told_not_to(tmp_path, capsys):
    settings.update(view={'filters': {'Location': ['Site A']}, 'window_days': 90, 'focus_by': 'subtheme',
                          'focus_top': 5, 'focus_cmp': None, 'ri_base': 30, 'ri_after': None})
    out = tmp_path / 'f.md'
    assert main(['findings', '--export', str(EXPORT), '--out', str(out)]) == 0
    err = capsys.readouterr().err
    assert ("from the app's last settings (--no-saved-view to ignore them): window of 90 days; Focus ranks "
            'sub-themes; top 5; release baseline 30 business days; Site: Site A') in err
    assert 'window 2031-10-03 to 2031-12-31' in err
    text = out.read_text()
    assert 'Site: Site A' in text and 'the top 5 sub-themes' in text.replace('**', '')
    # A flag wins over the kept value; --no-saved-view drops them all.
    assert main(['findings', '--export', str(EXPORT), '--out', str(out), '--top', '3', '--no-saved-view']) == 0
    err = capsys.readouterr().err
    assert 'from the app' not in err and 'Filters applied: none' in out.read_text()


def test_cli_filters_narrow_the_tickets_and_name_the_files(tmp_path, capsys):
    out = tmp_path / 'r'
    assert main(['all', '--export', str(EXPORT), '--out-dir', str(out), '--filter', 'site=Site A',
                 '--filter', 'platform=Mobile', '--filter', 'site=Site B', '--top', '5']) == 0
    names = sorted(p.name for p in out.iterdir())
    assert all('_top5_Site-A-Site-B-mobile.' in n for n in names), names
    text = next(out.glob('ticket_findings_*')).read_text()
    assert 'Site: Site A, Site B' in text and 'Platform: Mobile' in text
    with pytest.raises(SystemExit):
        main(['findings', '--export', str(EXPORT), '--out', str(tmp_path / 'x.md'), '--filter', 'colour=red'])
    assert 'is not FIELD=VALUE' in capsys.readouterr().err
    assert main(['findings', '--export', str(EXPORT), '--out', str(tmp_path / 'x.md'), '--filter', 'site=Mars']) == 2
    err = capsys.readouterr().err
    assert 'no loaded ticket has site Mars' in err and 'no loaded ticket matches the filters Site: Mars' in err


def test_export_offers_a_zip_to_share_and_saves_the_four_files_into_a_month_folder(tmp_path):
    at = AppTest.from_function(app_screen, args=('export',), default_timeout=APP_TIMEOUT)
    at.run()
    build = next(b for b in at.button if b.label == 'Build all')
    assert build.proto.shortcut == 'alt+b'
    build.click().run()
    assert not at.exception, [e.value for e in at.exception]
    share = next(b for b in at.get('download_button') if b.label == 'Download the three to share (.zip)')
    assert 'no asset IDs' in share.proto.help
    at.text_input(key='ex_reports_dir').input(str(tmp_path / 'reports')).run()
    at.button(key='ex_save').click().run()
    month = tmp_path / 'reports' / f'{at.session_state["window"][1]:%Y-%m}'
    names = sorted(p.name.split('_')[1] for p in month.iterdir())
    assert names == ['findings', 'methodology', 'snapshot', 'workbook']
    assert any(s.value.startswith(f'Wrote 4 files to {month}') for s in at.success)
    assert settings.read()['reports_dir'] == str(tmp_path / 'reports')
    # Never into the rules folder, which every load reads.
    at.text_input(key='ex_reports_dir').input(str(DEFAULT_RULES_DIR)).run()
    at.button(key='ex_save').click().run()
    assert any('inside the rules folder' in e.value for e in at.error)
    assert not (DEFAULT_RULES_DIR / f'{at.session_state["window"][1]:%Y-%m}').exists()
    # A blank or relative folder is refused before anything is written: it is read from the app's start folder.
    for typed, says in (('  ', 'Type a folder.'), ('reports', 'Type the whole path')):
        at.text_input(key='ex_reports_dir').input(typed).run()
        assert at.button(key='ex_save').disabled and at.warning[0].value.startswith(says)
    # Without the workbook, which lists asset IDs.
    at.text_input(key='ex_reports_dir').input(str(tmp_path / 'shared')).run()
    at.checkbox(key='ex_save_book').uncheck().run()
    assert at.button(key='ex_save').label == 'Save the three files there'
    at.button(key='ex_save').click().run()
    month = tmp_path / 'shared' / f'{at.session_state["window"][1]:%Y-%m}'
    assert sorted(p.name.split('_')[1] for p in month.iterdir()) == ['findings', 'methodology', 'snapshot']


def test_the_share_zip_leaves_the_workbook_out():
    from ticket_analysis.app.screens.export import SHARED
    assert 'xlsx' not in SHARED and set(SHARED) == {'findings', 'html', 'note'}


def test_every_output_is_named_by_kind_rules_window_and_what_else_sets_it_apart(analyzed, package_rules):
    from ticket_analysis.export.common import ExportContext, output_name
    ctx = ExportContext.build(*analyzed, package_rules, '2031-12-01', '2031-12-31')
    v = package_rules.version
    assert output_name('findings', ctx) == f'ticket_findings_{v}_2031-12-01_2031-12-31.md'
    assert output_name('share', ctx, 'Site-A') == f'ticket_share_{v}_2031-12-01_2031-12-31_Site-A.zip'
    ctx = ExportContext.build(*analyzed, package_rules, '2031-12-01', '2031-12-31', focus_by='subtheme',
                              focus_top=5, example_rules=True)
    assert output_name('workbook', ctx) == f'EXAMPLE_RULES_ticket_workbook_{v}_2031-12-01_2031-12-31_subthemes_top5.xlsx'


def test_a_load_that_replaced_the_files_can_be_undone(monkeypatch, tmp_path, later_export):
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', tmp_path / 'c')
    first = [(EXPORT.name, EXPORT.read_bytes())]
    later = [(later_export.name, later_export.read_bytes())]
    state.remember_files(first)
    state.remember_files(first)
    assert state.last_load(state.PREVIOUS_FILES) is None
    state.remember_files(later)
    assert state.last_load(state.PREVIOUS_FILES)['files'] == first and state.last_files() == later
    # Offered only in the session whose load replaced the files: in a new one there is no mistake to undo.
    at = AppTest.from_function(app_screen, args=('load_data',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not any(b.key == 'ld_prev' for b in at.button)

    import datetime as dt
    at = AppTest.from_function(_load_screen, default_timeout=APP_TIMEOUT)
    at.run()
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    end = at.session_state['data']['Created'].max().date()
    picked = (end - dt.timedelta(days=100), end - dt.timedelta(days=11))
    at.session_state['window'] = picked
    at.session_state['f_Location'] = ['Site H']
    at.run()
    at.file_uploader[0].set_value((later_export.name, later_export.read_bytes(), XLSX))
    at.run()
    next(b for b in at.button if b.label == 'Analyze uploaded files').click()
    at.run()
    assert 'f_Location' not in at.session_state
    back = at.button(key='ld_prev')
    assert back.label == 'Go back to the files loaded before'
    assert any(c.value.startswith('Replaced the wrong files? Loaded before: ' + state.md(EXPORT.name))
               for c in at.caption)
    back.click().run()
    assert not at.exception, [e.value for e in at.exception]
    s = at.session_state
    assert s['files'] == first and s['f_Location'] == ['Site H'] and s['window'] == picked
    assert any(x.value.startswith('Went back to ') and 'Site: Site H' in x.value for x in at.success)
    # No way "back" to the mistake, and no offer to apply the filters it reset.
    assert state.last_load(state.PREVIOUS_FILES) is None and not any(b.key == 'ld_prev' for b in at.button)
    assert 'ld_reset_note' not in s


@pytest.mark.parametrize('core', [False, True])
def test_run_sh_before_setup_says_what_to_run(tmp_path, core):
    # It stopped on ".venv/bin/streamlit: No such file or directory".
    import subprocess

    from ticket_analysis import PROJECT_DIR
    shutil.copy(PROJECT_DIR / 'run.sh', tmp_path / 'run.sh')
    if core:
        (tmp_path / '.venv' / 'bin').mkdir(parents=True)
        (tmp_path / '.venv' / 'bin' / 'python').symlink_to(shutil.which('python3') or '/usr/bin/python3')
    got = subprocess.run(['bash', str(tmp_path / 'run.sh')], capture_output=True, text=True, timeout=30)
    assert got.returncode == 1
    assert ('setup.sh --core leaves it out' if core else 'No .venv here yet: run ./setup.sh first') in got.stderr
