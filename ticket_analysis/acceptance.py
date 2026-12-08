"""Score a run against synthetic ground truth (HANDOFF section 10), or compare its counts with pinned ones."""
from __future__ import annotations

import datetime as dt
import json
import math
from collections import Counter
from pathlib import Path

import pandas as pd
import yaml

from .pipeline.load import load_exports
from .pipeline.privacy import FREE_TEXT_COLUMNS, pii_hits, scrub
from .pipeline.releases import release_impact
from .pipeline.rules import Rules, load_rules
from .pipeline.run import analyze
from .pipeline.subthemes import UNSPECIFIED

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

    rel = release_impact(df[df['platform'] == 'macOS'], rules.release_list)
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
    # Both files are checked before the export is analyzed, so a typo fails at once.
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
                              '{"name": text, "extra_tickets_total": number}, or "theme_counts" or "subtheme_counts" '
                              'for a comparison with pinned counts')
    df, rep = load_exports([str(p) for p in export])
    if df is None:
        raise CheckInputError('cannot analyze: ' + '; '.join(rep.problems()))
    out, info = analyze(df, rules, rep.files)
    res = score(out, rules, truth_df, exp, info.template_lines)
    res['seconds'] = info.seconds
    return res


# Pinned reference counts: what an earlier analysis of the same export produced, kept beside the export and never
# in the repository. Aliases are the names the source kit's expected-results file uses.
COUNT_KINDS = ('theme_counts', 'subtheme_counts', 'tag_counts')
TOTALS = {'rows': 'rows', 'rows_in_window': 'rows', 'mac_tickets': 'mac_tickets', 'mac_in_scope': 'mac_tickets'}


def pinned_counts(path: str | Path) -> dict | None:
    """The file's content when it holds pinned counts, None when it is something else (the planted values of
    the synthetic check). YAML or JSON."""
    p = Path(path)
    try:
        text = p.read_text(encoding='utf-8')
        try:
            # JSON first: a JSON file indented with tabs is not valid YAML.
            doc = json.loads(text)
        except json.JSONDecodeError:
            doc = yaml.safe_load(text)
    except (yaml.YAMLError, UnicodeDecodeError, RecursionError) as e:
        if p.suffix.lower() in ('.yaml', '.yml'):
            raise CheckInputError(f'{path}: cannot be read as YAML ({type(e).__name__})') from None
        return None
    if isinstance(doc, dict) and 'planted_releases' not in doc and ('theme_counts' in doc or 'subtheme_counts' in doc):
        return doc
    if p.suffix.lower() in ('.yaml', '.yml'):
        raise CheckInputError(f'{path}: needs theme_counts or subtheme_counts (pinned counts to compare a run with)')
    return None


def _whole(where: str, v) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise CheckInputError(f'{where}: expected a whole number of 0 or more, got {v!r}')
    return v


def _flat(path, kind: str, doc) -> dict[str, int]:
    if not isinstance(doc, dict):
        raise CheckInputError(f'{path} {kind}: expected a mapping of name to count')
    return {str(k): _whole(f'{path} {kind}.{k}', v) for k, v in doc.items()}


def _day(v) -> dt.date:
    # A YAML timestamp arrives as a datetime, which is also a date but cannot be compared with one.
    if isinstance(v, dt.datetime):
        return v.date()
    return v if isinstance(v, dt.date) else dt.datetime.fromisoformat(str(v)).date()


def _window(path, value) -> tuple[dt.date, dt.date]:
    """Start and end days, both included. A time of day is ignored."""
    try:
        start, end = (_day(v) for v in value)
    except (TypeError, ValueError):
        raise CheckInputError(f'{path} window: expected [start, end] as YYYY-MM-DD dates, got {value!r}') from None
    if start > end:
        raise CheckInputError(f'{path} window: {start} is after {end}')
    return start, end


def _wanted(pinned: dict, path) -> tuple[tuple[dt.date, dt.date] | None, dict[str, dict[str, int]]]:
    """The window and the counts a pinned file asks for, each value checked."""
    window = _window(path, pinned['window']) if pinned.get('window') is not None else None
    want: dict[str, dict[str, int]] = {}
    for key, kind in TOTALS.items():
        if key in pinned:
            n = _whole(f'{path} {key}', pinned[key])
            if kind in want and want[kind][kind] != n:
                other = next(k for k in TOTALS if TOTALS[k] == kind and k != key and k in pinned)
                raise CheckInputError(f'{path}: {other} ({want[kind][kind]}) and {key} ({n}) are two names for the '
                                      'same total; keep one')
            want[kind] = {kind: n}
    if 'theme_counts' in pinned:
        want['theme_counts'] = _flat(path, 'theme_counts', pinned['theme_counts'])
    if 'subtheme_counts' in pinned:
        if not isinstance(pinned['subtheme_counts'], dict):
            raise CheckInputError(f'{path} subtheme_counts: expected a mapping of theme to sub-theme counts')
        want['subtheme_counts'] = {}
        for theme, subs in pinned['subtheme_counts'].items():
            for sub, n in _flat(path, f'subtheme_counts.{theme}', subs).items():
                name = f'{theme} / {sub.strip() or UNSPECIFIED}'
                want['subtheme_counts'][name] = want['subtheme_counts'].get(name, 0) + n
    if 'tag_counts' in pinned:
        want['tag_counts'] = _flat(path, 'tag_counts', pinned['tag_counts'])
    return window, want


def compare_counts(df: pd.DataFrame, pinned: dict, path: str | Path = 'expected') -> dict:
    """Differences between an analyzed frame and pinned counts.

    Theme, sub-theme and tag counts are Mac tickets, as on the Overview. Every name on either side is compared,
    so a theme the pinned file lacks counts as expected 0. A blank sub-theme name in the pinned file stands for
    this tool's "Unspecified" (a theme with no sub-theme rules).
    """
    window, want = _wanted(pinned, path)
    if window:
        day = df['Created'].dt.date
        df = df[(day >= window[0]) & (day <= window[1])]
    mac = df[df['platform'] == 'macOS']
    got: dict[str, dict[str, int]] = {'rows': {'rows': len(df)}, 'mac_tickets': {'mac_tickets': len(mac)}}
    if 'theme_counts' in want:
        got['theme_counts'] = {str(k): int(v) for k, v in mac['theme'].value_counts().items()}
    if 'subtheme_counts' in want:
        got['subtheme_counts'] = {f'{t} / {s}': int(n)
                                  for (t, s), n in mac.groupby(['theme', 'subtheme']).size().items()}
    if 'tag_counts' in want:
        got['tag_counts'] = dict(Counter(t for tags in mac['tags'] for t in tags))
    differences = [{'kind': kind, 'name': name, 'got': got[kind].get(name, 0), 'expected': exp.get(name, 0)}
                   for kind, exp in want.items()
                   for name in sorted(set(exp) | set(got[kind]))
                   if got[kind].get(name, 0) != exp.get(name, 0)]
    used = set(TOTALS) | set(COUNT_KINDS) | {'window'}
    return {
        'window': [d.isoformat() for d in window] if window else None,
        'rows': len(df), 'mac_tickets': len(mac),
        'compared': {kind: len(set(exp) | set(got[kind])) for kind, exp in want.items()},
        'differences': differences,
        'not_compared': sorted(str(k) for k in pinned if k not in used),
        'passed': not differences,
    }


def run_count_check(export: list[str | Path], pinned: dict, rules_dir: str | Path,
                    path: str | Path = 'expected') -> dict:
    rules = load_rules(rules_dir)
    # The pinned values are checked before the export is analyzed, so a typo fails at once.
    _wanted(pinned, path)
    df, rep = load_exports([str(p) for p in export])
    if df is None:
        raise CheckInputError('cannot analyze: ' + '; '.join(rep.problems()))
    out, info = analyze(df, rules, rep.files)
    return {'rules_version': rules.version, 'expected_file': str(path), **compare_counts(out, pinned, path),
            'seconds': info.seconds}
