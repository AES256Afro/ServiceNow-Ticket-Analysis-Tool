import functools
import json
import subprocess
import sys

import pandas as pd
import pytest

from ticket_analysis import DEFAULT_RULES_DIR, PROJECT_DIR
from ticket_analysis.pipeline.load import load_exports
from ticket_analysis.pipeline.rules import load_rules
from ticket_analysis.pipeline.run import analyze, classify_themes

SYN = PROJECT_DIR / 'synthetic_data'
EXPORT = SYN / 'synthetic_export.xlsx'
TRUTH = SYN / 'ground_truth.csv'
EXPECTED = SYN / 'expected_results.json'
RULES_EXAMPLE = PROJECT_DIR / 'rules_example'
REFERENCE = PROJECT_DIR / 'reference' / 'reference_results.json'
# Seconds per AppTest run. Each run loads and classifies the export; 60 ran out on a loaded machine.
APP_TIMEOUT = 180


@pytest.fixture(scope='session')
def _test_cache_dir(tmp_path_factory):
    return tmp_path_factory.mktemp('cache')


@pytest.fixture(autouse=True)
def _private_cache(monkeypatch, _test_cache_dir, tmp_path):
    # The app's cache holds the user's own runs and "reopen last files"; tests share a throwaway one instead.
    from ticket_analysis import settings
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', _test_cache_dir)
    # Spot-check marks are kept in one store in the cache; one test's marks would count in the next.
    for f in _test_cache_dir.glob('*.marks'):
        f.unlink(missing_ok=True)
    # The user's own rules folder and view settings; each test starts without any, CLI subprocesses included.
    monkeypatch.setattr(settings, 'SETTINGS_FILE', tmp_path / 'settings.json')
    monkeypatch.setenv('TICKET_ANALYSIS_SETTINGS', str(tmp_path / 'settings.json'))
    # An organization's converted rules in local/rules would replace the shipped rules the tests are written for.
    monkeypatch.setattr(settings, 'ORG_RULES_DIR', tmp_path / 'org-rules')
    monkeypatch.setenv('TICKET_ANALYSIS_RULES', str(tmp_path / 'org-rules'))
    # Most tests work on the bundled export with the shipped rules, which Demo mode offers; tests of the default
    # (Demo mode off) unset this.
    monkeypatch.setenv('TICKET_ANALYSIS_DEMO', '1')
    from ticket_analysis.pipeline import actions
    monkeypatch.setattr(actions, 'ACTIONS_FILE', tmp_path / 'actions.yaml')
    monkeypatch.setenv('TICKET_ANALYSIS_ACTIONS', str(tmp_path / 'actions.yaml'))
    # The app keeps 3 runs; the tests load many rule variants and would keep classifying the same ones again.
    monkeypatch.setattr(state, 'prune_cache', functools.partial(state.prune_cache, keep=100))


@pytest.fixture(scope='session')
def example_rules():
    return load_rules(RULES_EXAMPLE)


@pytest.fixture(scope='session')
def package_rules():
    return load_rules(DEFAULT_RULES_DIR)


def classify_one(rules, short, desc, category='Other', model='MacBook Pro', close_notes=''):
    """Theme, sub-theme and mobile theme columns for one ticket."""
    df = pd.DataFrame([{'model': model, 'Category 3': category, 'Short description': short, 'Description': desc,
                        'Close notes': close_notes}])
    return classify_themes(df, rules).iloc[0]


@pytest.fixture(scope='session')
def raw():
    df, rep = load_exports([str(EXPORT)])
    assert df is not None, rep.problems()
    return df


@pytest.fixture(scope='session')
def analyzed(raw, package_rules):
    return analyze(raw, package_rules)


@pytest.fixture(scope='session')
def analyzed_example(raw, example_rules):
    return analyze(raw, example_rules)


def app_screen(name, state=None, sidebar=True):
    """AppTest script: load the synthetic export, apply state once, then draw one screen.

    AppTest runs the function's source on its own, so every import is inside it. A test can switch screens
    within one session by setting _screen in session state. sidebar=False leaves the filters out: a reclassify
    drops the window box, and AppTest then fails to resend it.
    """
    import importlib

    import streamlit as st

    from ticket_analysis.app import state as app_state
    if 'data' not in st.session_state:
        from ticket_analysis import PROJECT_DIR
        p = PROJECT_DIR / 'synthetic_data' / 'synthetic_export.xlsx'
        files = [(p.name, p.read_bytes())]
        df, info, rep = app_state.load_and_analyze(files, app_state.current_rules())
        app_state.set_data(df, info, rep, files)
    if state and not st.session_state.get('_test_state_set'):
        st.session_state['_test_state_set'] = True
        st.session_state.update(state)
    st.session_state['pages'] = {}
    if sidebar:
        app_state.sidebar_filters(st.session_state['data'])
    name = st.session_state.get('_screen', name)
    importlib.import_module(f'ticket_analysis.app.screens.{name}').render()


@pytest.fixture(scope='session')
def reference():
    return json.loads(REFERENCE.read_text())


@pytest.fixture(scope='session')
def truth():
    return pd.read_csv(TRUTH, dtype=str).fillna('')


@pytest.fixture(scope='session')
def seed11(tmp_path_factory):
    out = tmp_path_factory.mktemp('seed11')
    subprocess.run([sys.executable, str(SYN / 'generate_synthetic_export.py'), '--rows', '12000', '--seed', '11',
                    '--out', str(out)], check=True, capture_output=True)
    return out
