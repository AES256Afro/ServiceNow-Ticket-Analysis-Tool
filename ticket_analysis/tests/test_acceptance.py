"""HANDOFF section 10: pipeline acceptance against the synthetic ground truth."""
import json
import time

from ticket_analysis.acceptance import THRESHOLDS, run_check
from ticket_analysis import DEFAULT_RULES_DIR

from .conftest import EXPECTED, EXPORT, RULES_EXAMPLE, TRUTH

EXACT_KEYS = ['rules_version', 'rows', 'by_platform', 'android_tickets', 'platform_accuracy', 'theme_accuracy',
              'subtheme_accuracy', 'tag_micro_precision', 'tag_micro_recall', 'per_tag', 'mac_by_theme',
              'template_lines_removed', 'releases', 'pii_rows_before_scrub', 'pii_rows_after_scrub', 'checks', 'passed']


def test_matches_reference_exactly(reference):
    res = json.loads(json.dumps(run_check([EXPORT], TRUTH, EXPECTED, RULES_EXAMPLE), default=str))
    for k in EXACT_KEYS:
        assert res[k] == reference[k], k


def test_package_rules_pass_thresholds():
    """The shipped rules add mobile themes and low-information detection; Mac results must not change."""
    res = run_check([EXPORT], TRUTH, EXPECTED, DEFAULT_RULES_DIR)
    assert res['passed'], res['checks']
    assert res['theme_accuracy'] == 1.0


def test_regenerated_seed11_12000_rows(seed11):
    t0 = time.perf_counter()
    res = run_check([seed11 / 'synthetic_export.xlsx'], seed11 / 'ground_truth.csv',
                    seed11 / 'expected_results.json', RULES_EXAMPLE)
    elapsed = time.perf_counter() - t0
    assert res['rows'] == 12000
    assert res['passed'], {k: v for k, v in res.items() if k in ('checks', 'releases')}
    assert res['platform_accuracy'] >= THRESHOLDS['platform_accuracy']
    assert elapsed < 30, f'12,000 rows took {elapsed:.1f}s'


def test_repeated_truth_rows_are_refused(tmp_path):
    import pandas as pd
    import pytest
    from ticket_analysis.acceptance import CheckInputError
    t = pd.read_csv(TRUTH, dtype=str)
    bad = tmp_path / 'truth.csv'
    pd.concat([t, t.head(3)]).to_csv(bad, index=False)
    with pytest.raises(CheckInputError, match='appear more than once'):
        run_check([EXPORT], bad, EXPECTED, RULES_EXAMPLE)
