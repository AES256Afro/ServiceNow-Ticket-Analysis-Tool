"""Score a run against synthetic ground truth (HANDOFF section 10)."""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import pandas as pd

from .pipeline.load import load_exports
from .pipeline.privacy import FREE_TEXT_COLUMNS, pii_hits, scrub
from .pipeline.releases import release_impact
from .pipeline.rules import Rules, load_rules
from .pipeline.run import analyze

THRESHOLDS = {'platform_accuracy': 0.99, 'theme_accuracy': 0.95, 'subtheme_accuracy': 0.90,
              'tag_micro_precision': 0.95, 'tag_micro_recall': 0.95, 'release_excess_tolerance': 0.35}


def score(df: pd.DataFrame, rules: Rules, truth: pd.DataFrame, expected: dict, template_lines: int) -> dict:
    j = df.set_index('Number').join(truth.set_index('Number'))
    mac = j[j['true_platform'] == 'macOS']
    plat_acc = float((j['platform'] == j['true_platform']).mean())
    theme_acc = float((mac['theme'] == mac['true_theme']).mean())
    sub_acc = float((mac['subtheme'] == mac['true_subtheme']).mean())
    tp = fp = fn = 0
    per_tag: dict[str, list[int]] = {}
    for pred, true in zip(mac['tags'], mac['true_tags']):
        p, t = set(pred), set(str(true).split(';')) - {''}
        tp += len(p & t)
        fp += len(p - t)
        fn += len(t - p)
        for x in p | t:
            s = per_tag.setdefault(x, [0, 0, 0])
            s[0] += x in p and x in t
            s[1] += x in p and x not in t
            s[2] += x in t and x not in p
    prec, rec = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    android = int(((j['platform'] == 'mobile') & (j['subtheme'] == 'Android')).sum())

    rel = release_impact(df[df['platform'] == 'macOS'], rules.releases.get('releases') or [])
    rel = rel[['name', 'start', 'business_days', 'baseline_per_day', 'window_per_day', 'pct_change',
               'excess_tickets']].to_dict('records') if len(rel) else []
    planted = {r['name']: r['extra_tickets_total'] for r in expected['planted_releases']}
    for r in rel:
        r['planted_excess'] = planted.get(r['name'])
        # A release with no baseline reads as NaN, not None, once another release has numbers.
        if r['planted_excess'] is not None and pd.notna(r['baseline_per_day']):
            r['tolerance'] = round(max(THRESHOLDS['release_excess_tolerance'] * r['planted_excess'],
                                       3 * (r['baseline_per_day'] * r['business_days']) ** 0.5))
    # Every planted release must be configured and measurable: a renamed release or one outside the
    # loaded data fails the check instead of dropping out of it.
    measured = {r['name']: r for r in rel if r.get('tolerance') is not None and pd.notna(r['excess_tickets'])}
    rel_ok = all(n in measured and abs(measured[n]['excess_tickets'] - x) <= measured[n]['tolerance']
                 for n, x in planted.items())

    text_cols = [c for c in FREE_TEXT_COLUMNS if c != 'Short description']
    pii_before = pii_hits(df, text_cols)
    scrubbed = df[text_cols].map(scrub)
    pii_after = pii_hits(scrubbed)

    checks = {
        'platform_accuracy': plat_acc >= THRESHOLDS['platform_accuracy'],
        'theme_accuracy': theme_acc >= THRESHOLDS['theme_accuracy'],
        'subtheme_accuracy': sub_acc >= THRESHOLDS['subtheme_accuracy'],
        'tag_micro_precision': prec >= THRESHOLDS['tag_micro_precision'],
        'tag_micro_recall': rec >= THRESHOLDS['tag_micro_recall'],
        'android_count_matches': android == expected['android_tickets'],
        'release_excess_within_tolerance': rel_ok,
        'pii_scrub_removes_all': sum(pii_before.values()) > 0 and sum(pii_after.values()) == 0,
    }
    res = {
        'rules_version': rules.version, 'rows': len(df), 'by_platform': dict(Counter(df['platform'])),
        'android_tickets': android,
        'platform_accuracy': round(plat_acc, 4), 'theme_accuracy': round(theme_acc, 4),
        'subtheme_accuracy': round(sub_acc, 4),
        'tag_micro_precision': round(prec, 4), 'tag_micro_recall': round(rec, 4),
        'per_tag': {k: {'precision': round(v[0] / max(v[0] + v[1], 1), 3), 'recall': round(v[0] / max(v[0] + v[2], 1), 3)}
                    for k, v in sorted(per_tag.items())},
        'mac_by_theme': dict(Counter(mac['theme']).most_common()),
        'template_lines_removed': template_lines,
        'releases': rel,
        'pii_rows_before_scrub': dict(pii_before), 'pii_rows_after_scrub': dict(pii_after),
        'checks': {k: bool(v) for k, v in checks.items()},
    }
    res['passed'] = all(res['checks'].values())
    misses = mac[mac['theme'] != mac['true_theme']]
    if len(misses):
        res['theme_confusions_top5'] = [f'{t} -> {p}: {n}' for (t, p), n in
                                        Counter(zip(misses['true_theme'], misses['theme'])).most_common(5)]
    return res


def _number(v) -> bool:
    # json.dump writes NaN by default, and bool is an int to Python.
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


class CheckInputError(ValueError):
    """An export, ground-truth or expected-results file that cannot be scored."""


TRUTH_COLUMNS = ['Number', 'true_platform', 'true_device', 'true_theme', 'true_subtheme', 'true_tags']


def run_check(export: list[str | Path], truth: str | Path, expected: str | Path, rules_dir: str | Path) -> dict:
    rules = load_rules(rules_dir)
    df, rep = load_exports([str(p) for p in export])
    if df is None:
        raise CheckInputError('cannot analyze: ' + '; '.join(rep.problems()))
    out, info = analyze(df, rules, rep.files)
    try:
        truth_df = pd.read_csv(truth, dtype=str).fillna('')
        exp = json.loads(Path(expected).read_text())
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise CheckInputError(f'cannot read {truth} or {expected}: {e}') from None
    missing = [c for c in TRUTH_COLUMNS if c not in truth_df]
    if missing:
        raise CheckInputError(f'{truth}: missing columns {", ".join(missing)}')
    # The scores join on Number; a repeated row would count its ticket twice.
    repeated = truth_df.loc[truth_df['Number'].duplicated(), 'Number']
    if len(repeated):
        raise CheckInputError(f'{truth}: {repeated.nunique()} incident number(s) appear more than once '
                              f'(first: {repeated.iloc[0]})')
    if (not isinstance(exp, dict) or 'android_tickets' not in exp or not isinstance(exp.get('planted_releases'), list)
            or not all(isinstance(p, dict) and isinstance(p.get('name'), str)
                       and _number(p.get('extra_tickets_total')) for p in exp['planted_releases'])
            or not _number(exp['android_tickets'])):
        raise CheckInputError(f'{expected}: needs a numeric "android_tickets" and a "planted_releases" list of '
                              '{"name": text, "extra_tickets_total": number}')
    res = score(out, rules, truth_df, exp, info.template_lines)
    res['seconds'] = info.seconds
    return res
