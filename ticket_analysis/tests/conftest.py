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


@pytest.fixture(scope='session')
def _test_cache_dir(tmp_path_factory):
    return tmp_path_factory.mktemp('cache')


@pytest.fixture(autouse=True)
def _private_cache(monkeypatch, _test_cache_dir):
    # The app's cache holds the user's own runs and "reopen last files"; tests share a throwaway one instead.
    from ticket_analysis.app import state
    monkeypatch.setattr(state, 'CACHE_DIR', _test_cache_dir)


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
