"""Example rules on data they were not written for: banner, export stamps, CLI refusal, unclassified warning."""
import io
import shutil
import subprocess
import sys
from pathlib import Path

import openpyxl
import pandas as pd
import pytest
import yaml

from ticket_analysis import DEFAULT_RULES_DIR, PROJECT_DIR, settings
from ticket_analysis import example_notice as EX
from ticket_analysis.__main__ import main
from ticket_analysis.export.common import ExportContext
from ticket_analysis.export.findings import findings_report
from ticket_analysis.export.methodology import methodology_note
from ticket_analysis.export.static_html import build_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.rules import RulesError, rules_from_texts, set_version

from .conftest import APP_TIMEOUT, EXPORT, SYN
COMMANDS = [('snapshot', 'html'), ('workbook', 'xlsx'), ('methodology', 'md'), ('findings', 'md')]


@pytest.fixture(scope='module')
def other_export(tmp_path_factory):
    """A synthetic export that is not the bundled one: same generator, another seed."""
    out = tmp_path_factory.mktemp('seed11_small')
    subprocess.run([sys.executable, str(SYN / 'generate_synthetic_export.py'), '--rows', '1500', '--seed', '11',
                    '--out', str(out)], check=True, capture_output=True)
    return out / 'synthetic_export.xlsx'


@pytest.fixture(scope='module')
def own_rules(tmp_path_factory):
    """The shipped rules saved under a version that is not an example version."""
    out = tmp_path_factory.mktemp('own_rules')
    for f in DEFAULT_RULES_DIR.glob('*.yaml'):
        if f.name != 'changelog.yaml':
            (out / f.name).write_text(set_version(f.read_text(encoding='utf-8'), 'org-1'), encoding='utf-8')
    return out


# --- when the notice applies

def test_applies_only_to_example_rules_on_other_files(other_export, tmp_path, monkeypatch):
    bundled, other = EX.bundled_hash(), EX.file_hash(other_export)
    assert bundled == EX.sha256(EXPORT.read_bytes()) != other
    assert not EX.applies('example-14', [bundled])
    assert not EX.applies('example-14', [bundled, bundled])
    assert EX.applies('example-14', [other])
    # One real file among bundled ones is still real data.
    assert EX.applies('example-14', [bundled, other])
    # Files nobody hashed are not known to be the bundled export.
    assert EX.applies('example-14', [])
    assert EX.applies('Example-2', [other])
    assert not EX.applies('org-1', [other]) and not EX.applies('2031.1', [])
    # A copy of the project without the synthetic data has nothing to compare with.
    monkeypatch.setattr(EX, 'BUNDLED_EXPORT', tmp_path / 'missing.xlsx')
    assert EX.bundled_hash() is None and EX.applies('example-14', [bundled])


def test_a_renamed_copy_of_the_bundled_export_is_still_the_bundled_export(tmp_path):
    copy = tmp_path / 'my_tickets.xlsx'
    shutil.copy(EXPORT, copy)
    assert not EX.applies('example-1', [EX.file_hash(copy)])


# --- exports

@pytest.fixture(scope='module')
def stamped(analyzed, package_rules):
    out, info = analyzed
    return ExportContext.build(out, info, package_rules, start='2031-07-05', end='2031-12-31', example_rules=True)


@pytest.fixture(scope='module')
def plain(analyzed, package_rules):
    out, info = analyzed
    return ExportContext.build(out, info, package_rules, start='2031-07-05', end='2031-12-31')


def test_snapshot_is_stamped_in_its_title_heading_and_on_every_page(stamped, plain):
    doc = build_snapshot(stamped)
    assert f'<title>{EX.MARK}: ' in doc and f'<h1>{EX.MARK}: ' in doc
    assert f'<div class="watermark" role="alert">{EX.MARK}. {EX.NOTICE}</div>' in doc
    # Sticky on screen; in print, in ink on the first page and in every page's top margin, where it covers no text.
    print_css = doc[doc.index('@media print{'):]
    assert 'position:sticky' in doc and print_css.index('.watermark{position:static') < print_css.index('\n}')
    assert f'@page{{@top-center{{content:"{EX.MARK}"' in doc
    clean = build_snapshot(plain)
    assert EX.MARK not in clean and EX.NOTICE not in clean and 'class="watermark"' not in clean


def test_workbook_is_stamped_on_every_sheet_and_keeps_its_tables(stamped, plain):
    marked_xlsx, plain_xlsx = build_workbook(stamped), build_workbook(plain)
    wb = openpyxl.load_workbook(io.BytesIO(marked_xlsx))
    assert wb.properties.title.startswith(EX.MARK)
    assert len(wb.worksheets) >= 15
    for ws in wb.worksheets:
        assert ws['A1'].value == f'{EX.MARK}. {EX.NOTICE}', ws.title
        assert ws.freeze_panes == 'A3' and ws.sheet_properties.tabColor is not None, ws.title
        assert EX.MARK in ws.oddHeader.center.text, ws.title
    # The tables are whole, one row down.
    marked = pd.read_excel(io.BytesIO(marked_xlsx), sheet_name='Themes', header=1)
    usual = pd.read_excel(io.BytesIO(plain_xlsx), sheet_name='Themes')
    pd.testing.assert_frame_equal(marked, usual)
    meth = pd.read_excel(io.BytesIO(marked_xlsx), sheet_name='Methodology', header=1)
    assert dict(zip(meth['item'], meth['value']))['notice'] == EX.NOTICE
    clean = openpyxl.load_workbook(io.BytesIO(plain_xlsx))
    assert not clean.properties.title or EX.MARK not in clean.properties.title
    assert all(EX.MARK not in str(ws['A1'].value) and ws.freeze_panes == 'A2' for ws in clean.worksheets)
    assert 'notice' not in set(pd.read_excel(io.BytesIO(plain_xlsx), sheet_name='Methodology')['item'])


def test_methodology_and_findings_are_stamped(stamped, plain):
    note = methodology_note(stamped)
    assert note.startswith(f'# {EX.MARK}: Methodology\n\n> **{EX.NOTICE}**')
    assert note.rstrip().endswith(EX.HOW_TO_CLEAR) and note.count(EX.NOTICE) == 2
    report = findings_report(stamped)
    assert report.startswith(f'# {EX.MARK}: Mac helpdesk tickets: the top 10 themes to address\n\n> **{EX.NOTICE}**')
    # Once at the top and once under each of the ten items, which get copied out one at a time.
    assert report.count(EX.NOTICE) == 11
    for doc in (methodology_note(plain), findings_report(plain)):
        assert EX.MARK not in doc and EX.NOTICE not in doc


# --- command line

@pytest.mark.parametrize('cmd, ext', COMMANDS)
def test_cli_refuses_example_rules_on_another_export(cmd, ext, other_export, tmp_path, capsys):
    target = tmp_path / f'out.{ext}'
    assert main([cmd, '--export', str(other_export), '--out', str(target)]) == 2
    err = capsys.readouterr().err
    assert EX.NOTICE in err and '--allow-example-rules' in err and 'example-' in err and 'pass --rules' in err
    assert f'Convert your organization\'s rules into {settings.ORG_RULES_DIR}' in err
    assert not target.exists()


def test_cli_uses_the_organizations_rules_in_local_rules_without_being_told(other_export, own_rules, tmp_path):
    shutil.copytree(own_rules, settings.ORG_RULES_DIR)
    assert settings.default_rules_dir() == settings.ORG_RULES_DIR
    target = tmp_path / 'findings.md'
    assert main(['findings', '--export', str(other_export), '--out', str(target)]) == 0
    text = target.read_text(encoding='utf-8')
    assert EX.MARK not in text and 'Rules version: org-1' in text
    # A folder chosen in the app still comes first.
    settings.update(rules_dir=str(DEFAULT_RULES_DIR))
    assert settings.default_rules_dir() == DEFAULT_RULES_DIR
    assert main(['findings', '--export', str(other_export), '--out', str(target)]) == 2


def test_cli_names_local_rules_when_they_do_not_load(other_export, tmp_path, capsys):
    settings.ORG_RULES_DIR.mkdir()
    (settings.ORG_RULES_DIR / 'themes.yaml').write_text('not: [rules\n', encoding='utf-8')
    assert main(['findings', '--export', str(other_export), '--out', str(tmp_path / 'f.md')]) == 2
    assert "the organization's rules; --rules picks another" in capsys.readouterr().err


def test_cli_writes_stamped_files_with_the_flag(other_export, tmp_path):
    for cmd, ext in COMMANDS:
        target = tmp_path / f'out_{cmd}.{ext}'
        assert main([cmd, '--export', str(other_export), '--out', str(target), '--allow-example-rules']) == 0
        if ext == 'xlsx':
            wb = openpyxl.load_workbook(target)
            assert all(str(ws['A1'].value).startswith(EX.MARK) for ws in wb.worksheets)
        else:
            text = target.read_text(encoding='utf-8')
            assert EX.MARK in text.splitlines()[0] or f'<title>{EX.MARK}' in text
            assert EX.NOTICE in text


def test_cli_does_not_stamp_the_bundled_export_or_other_rules(other_export, own_rules, tmp_path):
    # The bundled export, also under another name, with example rules: the documented demonstration.
    copy = tmp_path / 'renamed.xlsx'
    shutil.copy(EXPORT, copy)
    for src in (EXPORT, copy):
        target = tmp_path / f'{src.stem}.md'
        assert main(['findings', '--export', str(src), '--out', str(target)]) == 0
        assert EX.MARK not in target.read_text(encoding='utf-8')
    # Rules of one's own on other data: nothing to warn about, and the flag changes nothing.
    for extra in ([], ['--allow-example-rules']):
        target = tmp_path / f'own{len(extra)}.md'
        assert main(['findings', '--export', str(other_export), '--rules', str(own_rules), '--out', str(target),
                     *extra]) == 0
        text = target.read_text(encoding='utf-8')
        assert EX.MARK not in text and 'Rules version: org-1' in text
    # One other file among bundled ones is refused.
    assert main(['snapshot', '--export', str(EXPORT), str(other_export), '--out', str(tmp_path / 'mix.html')]) == 2


# --- unclassified share

def test_unclassified_counts_mac_tickets_with_the_unclassified_theme():
    df = pd.DataFrame({'platform': ['macOS'] * 4 + ['mobile'] * 2,
                       'theme': ['Backup', 'Other / unclassified', 'Other / unclassified', 'Backup', 'x', 'y']})
    assert M.unclassified(df, 'Other / unclassified') == (2, 0.5)
    assert M.unclassified(df[df['platform'] == 'mobile'], 'Other / unclassified') == (0, 0.0)


def test_unclassified_warning_share_defaults_and_is_validated(package_rules):
    assert 'unclassified_warning_share' not in package_rules.themes
    assert package_rules.unclassified_warning_share == 0.03

    def with_share(value):
        text = package_rules.texts['themes'] + f'\nunclassified_warning_share: {value}\n'
        return rules_from_texts(dict(package_rules.texts, themes=text))
    assert with_share(0.1).unclassified_warning_share == 0.1
    assert with_share(0).unclassified_warning_share == 0.0
    for bad in ('1.5', '-0.1', 'true', 'lots'):
        with pytest.raises(RulesError, match='unclassified_warning_share: expected a share from 0 to 1'):
            with_share(bad)


# --- the app

st_testing = pytest.importorskip('streamlit.testing.v1')


def _app(export=None, version=None, break_printing=False, share=None, screen=None, forget=False, window=None):
    import importlib
    import re
    from pathlib import Path

    import pandas as pd
    import streamlit as st

    from ticket_analysis import PROJECT_DIR
    from ticket_analysis.app import state
    from ticket_analysis.pipeline.rules import rules_from_texts, set_version
    if 'data' not in st.session_state:
        rules = state.current_rules()
        texts = dict(rules.texts)
        if break_printing:
            # No category and no keyword leads to Printing any more, so its tickets end up unclassified.
            kept = [ln for ln in texts['themes'].split('\n') if not ln.strip().startswith('Printing (Mac side): [')]
            texts['themes'] = '\n'.join(
                re.sub(r"pattern: '.*'", "pattern: 'NEVER-MATCHES'", ln) if 'theme: Printing (Mac side)' in ln else ln
                for ln in kept)
        if share is not None:
            texts['themes'] += f'\nunclassified_warning_share: {share}\n'
        if version:
            texts = {n: set_version(t, version) for n, t in texts.items()}
        if texts != rules.texts:
            st.session_state['rules'] = rules_from_texts(texts)
        p = Path(export) if export else PROJECT_DIR / 'synthetic_data' / 'synthetic_export.xlsx'
        files = [(p.name, p.read_bytes())]
        df, info, rep = state.load_and_analyze(files, state.current_rules())
        st.session_state['findings'] = 'built before this load'
        state.set_data(df, info, rep, files)
        st.session_state['_findings_kept'] = 'findings' in st.session_state
        if window:
            st.session_state['window'] = window
    st.session_state['pages'] = {}
    state.sidebar_filters(st.session_state['data'])
    state.example_banner()
    st.session_state['_example'] = state.example_rules()
    data, name = state.csv_export(pd.DataFrame({'Number': ['a', 'b'], 'theme': ['x', 'y']}), 'tickets.csv')
    st.session_state['_csv'] = (data.decode(), name)
    if screen:
        importlib.import_module(f'ticket_analysis.app.screens.{screen}').render()
    if forget:
        state.forget_data()
        st.session_state['_example_after_forget'] = state.example_rules()


def _run(**kw):
    at = st_testing.AppTest.from_function(_app, kwargs=kw, default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_bundled_export_with_example_rules_shows_no_banner():
    at = _run()
    assert not at.error and at.session_state['_example'] is False
    # A byte order mark first, so Excel reads the file as UTF-8.
    assert at.session_state['_csv'] == ('\ufeffNumber,theme\na,x\nb,y\n', 'tickets.csv')


def test_another_export_with_example_rules_shows_the_banner_and_stamps_csv(other_export):
    at = _run(export=str(other_export), screen='export')
    assert len(at.error) == 1 and at.error[0].value.startswith(f'**{EX.NOTICE}**')
    assert 'example\\-' in at.error[0].value and at.session_state['_example'] is True
    csv, name = at.session_state['_csv']
    assert name == 'EXAMPLE_RULES_tickets.csv'
    assert csv == f'\ufeff{EX.CSV_COLUMN},Number,theme\n{EX.MARK},a,x\n{EX.MARK},b,y\n'
    # The Export screen builds its files from the same answer.
    next(b for b in at.button if b.label == 'Build findings report').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state['findings'].startswith(f'# {EX.MARK}: ')
    next(b for b in at.button if b.label == 'Build snapshot').click()
    at.run()
    assert f'<title>{EX.MARK}: ' in at.session_state['html']


def test_another_export_with_rules_of_ones_own_shows_no_banner(other_export):
    at = _run(export=str(other_export), version='org-1', screen='export')
    assert not at.error and at.session_state['_example'] is False
    assert at.session_state['_csv'][1] == 'tickets.csv'
    next(b for b in at.button if b.label == 'Build findings report').click()
    at.run()
    assert EX.MARK not in at.session_state['findings'] and 'Rules version: org-1' in at.session_state['findings']


def test_new_data_drops_a_findings_report_built_from_the_old_and_forgetting_data_clears_the_notice(other_export):
    at = _run(export=str(other_export), forget=True)
    assert at.session_state['_findings_kept'] is False
    assert at.session_state['_example'] is True and at.session_state['_example_after_forget'] is False


@pytest.mark.parametrize('screen', ['overview', 'focus'])
def test_unclassified_warning_follows_the_threshold(screen):
    def warnings(at):
        return [w.value for w in at.warning if 'are unclassified' in w.value]
    # The shipped rules leave no synthetic Mac ticket unclassified.
    assert not warnings(_run(screen=screen))
    # Without a Printing rule about 4% are, over the default 3%.
    at = _run(screen=screen, break_printing=True)
    assert len(warnings(at)) == 1 and 'above the 3% these rules expect' in warnings(at)[0]
    assert '**3.8% of all loaded Mac tickets (219) are unclassified**' in warnings(at)[0]
    assert any(b.label == 'Open unclassified tickets' for b in at.button)
    # A threshold below the share warns, one above it does not.
    assert len(warnings(_run(screen=screen, break_printing=True, share=0.01))) == 1
    assert not warnings(_run(screen=screen, break_printing=True, share=0.05))


def test_unclassified_warning_counts_every_loaded_mac_ticket_whatever_the_window():
    import datetime as dt
    # One day: its own share would be a sample of a few tickets, not a measure of the rules.
    at = _run(screen='overview', break_printing=True, window=(dt.date(2031, 12, 12), dt.date(2031, 12, 12)))
    warning = next(w.value for w in at.warning if 'are unclassified' in w.value)
    assert '(219) are unclassified' in warning


def test_unclassified_warning_shows_the_limit_as_written():
    at = _run(screen='overview', break_printing=True, share=0.035)
    warning = next(w.value for w in at.warning if 'are unclassified' in w.value)
    assert '**3.8% of all loaded Mac tickets' in warning and 'above the 3.5% these rules expect' in warning


def test_unclassified_button_opens_every_loaded_ticket_it_counts():
    at = _run(screen='overview', break_printing=True)
    next(b for b in at.button if b.label == 'Open unclassified tickets').click()
    at.run()  # the harness has no pages, so the switch to the explorer fails after the drill is stored
    assert at.session_state['drill'] == {'theme': 'Other / unclassified', 'platform': 'macOS', 'all_loaded': True}


def test_methodology_escapes_markdown_in_the_rules_version(analyzed, package_rules):
    import dataclasses
    out, info = analyzed
    rules = dataclasses.replace(package_rules, themes=dict(package_rules.themes, version='_org_1_'))
    # Unescaped, Markdown would show the version in italics as "org_1".
    assert '- Rules version: \\_org_1\\_\n' in methodology_note(ExportContext.build(out, info, rules))


def test_share_gets_the_decimals_it_needs_to_read_above_the_limit():
    from ticket_analysis.app.state import _pct_above
    assert _pct_above(0.038, 0.03) == '3.8%'
    assert _pct_above(0.0304, 0.03) == '3.04%'
    assert _pct_above(0.0301, 0.03) == '3.01%'


def test_readme_documents_the_threshold_key_and_the_shipped_themes_leave_it_out():
    # The key is optional and absent from the shipped rules; the README is where a reader finds it.
    assert 'unclassified_warning_share' in (PROJECT_DIR / 'README.md').read_text(encoding='utf-8')
    assert 'unclassified_warning_share' not in yaml.safe_load(
        (DEFAULT_RULES_DIR / 'themes.yaml').read_text(encoding='utf-8'))


# --- Demo mode off (the default): no example data, and the rules folder is asked for

KIT_RULES = Path(__file__).parent / 'fixtures' / 'source_kit' / 'rules'
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def _load_screen():
    import streamlit as st

    from ticket_analysis.app.screens import load_data
    st.session_state['pages'] = {}
    load_data.render()


def _screen(name):
    import importlib

    import streamlit as st
    st.session_state['pages'] = {}
    importlib.import_module(f'ticket_analysis.app.screens.{name}').render()


@pytest.fixture
def no_demo(monkeypatch):
    monkeypatch.delenv('TICKET_ANALYSIS_DEMO', raising=False)


def _at(fn=_load_screen, args=()):
    at = st_testing.AppTest.from_function(fn, args=args, default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _labels(at):
    return [b.label for b in at.button]


def _set_up(at, folder):
    next(t for t in at.text_input if t.label == 'Rules folder').input(str(folder))
    at.run()
    next(b for b in at.button if b.label == 'Use these rules').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def _upload(at, path):
    at.file_uploader[0].set_value([(path.name, path.read_bytes(), XLSX)])
    at.run()
    next(b for b in at.button if b.label == 'Analyze uploaded files').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_demo_mode_is_off_unless_turned_on(no_demo, monkeypatch):
    assert settings.demo_mode() is False
    monkeypatch.setenv('TICKET_ANALYSIS_DEMO', '1')
    assert settings.demo_mode() is True
    # A choice made in the app wins over the environment.
    settings.update(demo_mode=False)
    assert settings.demo_mode() is False


def test_without_rules_load_data_asks_for_the_rules_folder_and_shows_no_example_data(no_demo):
    at = _at()
    assert any(h.value == 'Set up your rules' for h in at.subheader)
    labels = _labels(at)
    assert 'Use these rules' in labels and 'Load the bundled synthetic export' not in labels
    assert not at.file_uploader and not at.error
    assert not any('example' in i.value.lower() for i in at.info)
    # Other screens send the user to the setup, and offer no kept files.
    other = _at(_screen, ('overview',))
    assert any(i.value == 'Set up your rules folder on Load data first.' for i in other.info)
    assert 'Reopen last files' not in _labels(other)


def test_a_rules_folder_in_this_tools_schema_is_used_and_remembered(no_demo, other_export, own_rules):
    at = _at()
    _set_up(at, own_rules)
    assert at.session_state['rules'].version == 'org-1'
    assert settings.read()['rules_dir'] == str(own_rules.resolve())
    assert 'Load the bundled synthetic export' not in _labels(at)
    _upload(at, other_export)
    assert len(at.session_state['data']) == 1500 and not at.error
    # The next session starts with the same rules.
    assert _at().session_state['rules'].version == 'org-1'


def test_onsite_rules_are_converted_into_local_rules(no_demo, tmp_path):
    src = tmp_path / 'onsite'
    shutil.copytree(KIT_RULES, src)
    for f in src.glob('*.yaml'):
        f.write_text(f.read_text(encoding='utf-8').replace('version: example-1', 'version: site-3'), encoding='utf-8')
    at = _at()
    _set_up(at, src)
    assert at.session_state['rules'].version == 'site-3-repo'
    assert (settings.ORG_RULES_DIR / 'themes.yaml').is_file() and (settings.ORG_RULES_DIR / 'CONVERSION_NOTES.md').is_file()
    assert any(m.value.startswith('Converted the onsite rules') for m in at.success)


@pytest.mark.parametrize('which', ['shipped', 'onsite example'])
def test_example_rules_are_refused_at_setup(no_demo, which):
    at = _at()
    _set_up(at, DEFAULT_RULES_DIR if which == 'shipped' else KIT_RULES)
    assert any(e.value.startswith('**These are example rules') and 'Demo mode' in e.value for e in at.error)
    assert any(h.value == 'Set up your rules' for h in at.subheader)
    assert not settings.ORG_RULES_DIR.exists()


def test_a_missing_folder_is_named(no_demo, tmp_path):
    at = _at()
    _set_up(at, tmp_path / 'nowhere')
    assert any('No folder at' in e.value for e in at.error)


def test_demo_mode_offers_the_bundled_export_and_turning_it_off_drops_the_demo(no_demo):
    at = _at()
    at.toggle(key='ld_demo').set_value(True).run()
    assert settings.demo_mode() is True
    next(b for b in at.button if b.label == 'Load the bundled synthetic export').click()
    at.run()
    assert not at.exception and len(at.session_state['data']) == 6000
    assert any('Demo mode: these are the shipped example rules' in i.value for i in at.info)
    at.toggle(key='ld_demo').set_value(False).run()
    assert not at.exception, [e.value for e in at.exception]
    assert settings.demo_mode() is False and 'data' not in at.session_state
    assert any(h.value == 'Set up your rules' for h in at.subheader)
    # The demo's files are not offered again outside Demo mode.
    assert 'Reopen last files' not in _labels(at)


def test_demo_mode_lets_example_rules_run_on_another_export_with_the_banner(other_export):
    at = _at()
    _upload(at, other_export)
    assert len(at.session_state['data']) == 1500
    assert at.session_state['info'].rules_version.startswith('example-')


def test_switching_to_example_rules_outside_demo_mode_is_refused(no_demo, other_export, own_rules):
    shutil.copytree(own_rules, settings.ORG_RULES_DIR)
    at = _at()
    _upload(at, other_export)
    next(t for t in at.text_input if t.label == 'Rules folder').input(str(DEFAULT_RULES_DIR))
    at.run()
    next(b for b in at.button if b.label == 'Use this rules folder').click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(e.value.startswith('**These are example rules') for e in at.error)
    assert at.session_state['info'].rules_version == 'org-1'
