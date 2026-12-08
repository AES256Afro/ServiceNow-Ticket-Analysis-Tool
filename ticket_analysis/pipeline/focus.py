"""Rank the Mac problems worth fixing first and attach suggested actions from playbook.yaml.

A problem is one theme / sub-theme pair. Its score is weighted tickets: every ticket counts once, an escalated
ticket or one on an asset that had another ticket in the previous 30 days counts more, and a problem that is
growing counts more than one that is fading. The score orders the list; the reasons and the plays are what the
engineer acts on.
"""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter

import pandas as pd

from . import metrics as M
from .releases import as_ranges, breakdown, release_start, windows_for

TOP = 10
MIN_TICKETS = 5
RECENT_DAYS = 28
PRIOR_DAYS = 84
# Below this many tickets in the prior period a growth figure is noise (2 to 4 tickets reads as +100%).
MIN_PRIOR_TICKETS = 10
GROWTH_CLIP = (0.75, 1.5)
# A release counts as linked to a problem when the problem gained at least this many tickets in its window.
MIN_RELEASE_EXCESS = 3
MAX_PLAYS = 3

SCORE_NOTE = ('Score = tickets in the window × (1 + escalation rate) × (1 + 30-day repeat share) × growth factor. '
              f'The growth factor compares the last {RECENT_DAYS} days with the {PRIOR_DAYS} days before them, per '
              f'covered day, and stays between {GROWTH_CLIP[0]} and {GROWTH_CLIP[1]}; it is 1 when the earlier period '
              f'has fewer than {MIN_PRIOR_TICKETS} tickets. Sub-themes with fewer than {MIN_TICKETS} tickets are '
              'left out.')

# Measures a play can test, with the column they read. All are "at least" thresholds.
PLAY_MEASURES = {
    'min_tickets': 'tickets',
    'min_escalation_rate': 'escalation_rate',
    'min_repeat_share': 'repeat_share',
    'min_reopen_rate': 'reopen_rate',
    'min_low_info_share': 'low_info_share',
    'min_growth': 'growth',
    'min_release_excess': 'release_excess',
    'min_model_lift': 'model_lift',
}
PLAY_KEYS = {'theme', 'subtheme', 'tag', 'min_tag_rate'} | set(PLAY_MEASURES)
PLACEHOLDERS = {'tickets', 'theme', 'subtheme', 'tag', 'tag_rate', 'escalation_rate', 'repeat_share', 'reopen_rate',
                'low_info_share', 'growth', 'release', 'release_excess', 'model', 'model_share', 'model_fleet_share',
                'kb'}
PLACEHOLDER_RE = re.compile(r'\{(\w+)\}')
DEFAULT_TAG_RATE = 0.2

COLUMNS = ['rank', 'theme', 'subtheme', 'tickets', 'score', 'escalation_rate', 'repeat_share', 'reopen_rate',
           'low_info_share', 'growth', 'release', 'release_excess', 'top_tag', 'top_tag_rate', 'model',
           'model_share', 'model_fleet_share', 'model_lift', 'kb', 'why', 'suggestions']


def _covered_days(ranges: list, lo: dt.date, hi: dt.date) -> int:
    return sum(max(0, (min(b, hi) - max(a, lo)).days + 1) for a, b in ranges)


def _growth(all_mac: pd.DataFrame, end: dt.date, ranges: list) -> pd.Series:
    """Per (theme, subtheme): change in tickets per covered day, last RECENT_DAYS against the PRIOR_DAYS before."""
    r_lo = end - dt.timedelta(days=RECENT_DAYS - 1)
    p_hi = r_lo - dt.timedelta(days=1)
    p_lo = p_hi - dt.timedelta(days=PRIOR_DAYS - 1)
    nr, np_ = _covered_days(ranges, r_lo, end), _covered_days(ranges, p_lo, p_hi)
    if not nr or not np_:
        return pd.Series(dtype=float)
    day = all_mac['Created'].dt.date
    keys = ['theme', 'subtheme']
    recent = all_mac[(day >= r_lo) & (day <= end)].groupby(keys).size()
    prior = all_mac[(day >= p_lo) & (day <= p_hi)].groupby(keys).size()
    t = pd.DataFrame({'recent': recent, 'prior': prior}).fillna(0)
    g = (t['recent'] / nr) / (t['prior'] / np_) - 1
    return g.where(t['prior'] >= MIN_PRIOR_TICKETS).round(3)


def _release_links(all_mac: pd.DataFrame, releases: list[dict], start: dt.date, end: dt.date, ranges: list,
                   baseline_days: int, window_days: int | None) -> dict:
    """(theme, subtheme) -> (release name, excess tickets) for the release in the window that added most."""
    best: dict = {}
    wins = windows_for(releases, window_days)
    for r in releases:
        days = wins.get(r['name']) or []
        if not days or days[-1] < start or release_start(r) > end:
            continue
        b = breakdown(all_mac, r, releases, ['theme', 'subtheme'], baseline_days, window_days, ranges)
        for row in b.itertuples(index=False):
            x = int(row.excess_tickets)
            key = (row.theme, row.subtheme)
            if x >= MIN_RELEASE_EXCESS and x > best.get(key, ('', 0))[1]:
                best[key] = (str(r['name']), x)
    return best


def _top(counter: Counter, n: int) -> tuple[str, float]:
    if not counter or not n:
        return '', 0.0
    k, c = counter.most_common(1)[0]
    return k, round(c / n, 3)


def problems(df: pd.DataFrame, full: pd.DataFrame, releases: list[dict] | None = None, end=None,
             ranges=None, baseline_days: int = 20, window_days: int | None = None) -> pd.DataFrame:
    """Every Mac theme / sub-theme pair with at least MIN_TICKETS tickets in df, scored and sorted.

    df is the analysis window (filters applied); full is all loaded tickets with the same filters but no window,
    for the growth and release comparisons that reach back before the window. ranges are the day ranges the
    loaded files cover (releases.coverage); without them they come from full.
    """
    full = M.add_repeat_flags(full) if 'repeat_30d' not in full else full
    if 'repeat_30d' not in df:
        df = df.join(full['repeat_30d']) if full.index.is_unique and df.index.isin(full.index).all() \
            else M.add_repeat_flags(df)
    mac = df[df['platform'] == 'macOS']
    if mac.empty:
        return pd.DataFrame(columns=COLUMNS)
    all_mac = full[full['platform'] == 'macOS']
    ranges = as_ranges(ranges, full)
    end = pd.Timestamp(end).date() if end is not None else mac['Created'].max().date()
    start = mac['Created'].min().date()
    growth = _growth(all_mac, end, ranges)
    links = _release_links(all_mac, releases or [], start, end, ranges, baseline_days, window_days)
    # A fleet that is mostly one model puts most of every problem on it; only a share well above the model's
    # share of all Mac tickets points at the hardware.
    fleet = mac.loc[mac['model'] != '', 'model'].value_counts(normalize=True)
    rows = []
    for (theme, sub), g in mac.groupby(['theme', 'subtheme'], sort=False):
        n = len(g)
        if n < MIN_TICKETS:
            continue
        tags = Counter(t for ts in g['tags'] for t in ts)
        top_tag, top_rate = _top(tags, n)
        model, model_share = _top(Counter(g['model'][g['model'] != '']), n)
        kbs = Counter(k for ks in g['kb_articles'] for k, _ in ks)
        kb = kbs.most_common(1)[0][0] if kbs else ''
        gr = growth.get((theme, sub))
        gr = None if gr is None or pd.isna(gr) else float(gr)
        rel, excess = links.get((theme, sub), ('', 0))
        row = {
            'theme': theme, 'subtheme': sub, 'tickets': n,
            'escalation_rate': round(float(g['escalated'].mean()), 3),
            'repeat_share': round(float(g['repeat_30d'].mean()), 3),
            'reopen_rate': round(float((g['reopens'].fillna(0) > 0).mean()), 3),
            'low_info_share': round(float(g['low_info'].mean()), 3),
            'growth': gr, 'release': rel, 'release_excess': excess,
            'top_tag': top_tag, 'top_tag_rate': top_rate, 'model': model, 'model_share': model_share,
            'model_fleet_share': round(float(fleet.get(model, 0.0)), 3),
            'model_lift': round(model_share / fleet[model], 2) if model in fleet and fleet[model] else 0.0,
            'kb': kb,
            'tag_rates': {t: c / n for t, c in tags.items()},
        }
        factor = 1.0 if gr is None else min(max(1 + gr, GROWTH_CLIP[0]), GROWTH_CLIP[1])
        row['score'] = round(n * (1 + row['escalation_rate']) * (1 + row['repeat_share']) * factor, 1)
        rows.append(row)
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.DataFrame(rows).sort_values(['score', 'tickets', 'theme', 'subtheme'],
                                         ascending=[False, False, True, True], kind='stable').reset_index(drop=True)
    out.insert(0, 'rank', range(1, len(out) + 1))
    out['why'] = [why(r) for r in out.to_dict('records')]
    return out


def _pct(x: float) -> str:
    return f'{x:.0%}'


def why(r: dict) -> str:
    """The reasons behind a problem's rank, in plain words."""
    parts = [f'{r["tickets"]} tickets']
    if r['growth'] is not None and abs(r['growth']) >= 0.15:
        parts.append(f'{"up" if r["growth"] > 0 else "down"} {_pct(abs(r["growth"]))} in the last {RECENT_DAYS} days')
    if r['escalation_rate'] >= 0.5:
        parts.append(f'{_pct(r["escalation_rate"])} escalated')
    if r['repeat_share'] >= 0.2:
        parts.append(f'{_pct(r["repeat_share"])} on a device with another ticket in 30 days')
    if r['release']:
        parts.append(f'+{r["release_excess"]} during {r["release"]}')
    if r['top_tag'] and r['top_tag_rate'] >= DEFAULT_TAG_RATE:
        parts.append(f'{_pct(r["top_tag_rate"])} resolved with {r["top_tag"]}')
    if r['model_lift'] >= 1.5:
        parts.append(f'{_pct(r["model_share"])} on {r["model"]} ({_pct(r["model_fleet_share"])} of all Mac tickets)')
    if r['low_info_share'] >= 0.2:
        parts.append(f'{_pct(r["low_info_share"])} closed without a usable note')
    return '; '.join(parts)


def _as_list(v) -> list:
    return [] if v is None else list(v) if isinstance(v, (list, tuple)) else [v]


def play_matches(play: dict, r: dict) -> str | None:
    """The tag a play matched on ('' when it names none), or None when it does not apply to problem r."""
    when = play.get('when') or {}
    if 'theme' in when and r['theme'] not in _as_list(when['theme']):
        return None
    if 'subtheme' in when and r['subtheme'] not in _as_list(when['subtheme']):
        return None
    for key, col in PLAY_MEASURES.items():
        if key in when and (r[col] is None or r[col] < when[key]):
            return None
    if 'tag' in when:
        hit = [t for t in _as_list(when['tag']) if r['tag_rates'].get(t, 0) >= when.get('min_tag_rate', DEFAULT_TAG_RATE)]
        if not hit:
            return None
        return max(hit, key=lambda t: r['tag_rates'][t])
    return ''


def fill(text: str, r: dict, tag: str) -> str:
    """Put a problem's figures into a play's text. Only the names in PLACEHOLDERS are replaced: str.format
    would let a rules file reach object attributes through a field like {tickets.__class__}."""
    tag = tag or r['top_tag']
    values = {
        'tickets': str(r['tickets']), 'theme': r['theme'], 'subtheme': r['subtheme'], 'tag': tag,
        'tag_rate': _pct(r['tag_rates'].get(tag, 0.0)),
        'escalation_rate': _pct(r['escalation_rate']), 'repeat_share': _pct(r['repeat_share']),
        'reopen_rate': _pct(r['reopen_rate']), 'low_info_share': _pct(r['low_info_share']),
        'growth': '' if r['growth'] is None else f'{r["growth"]:+.0%}',
        'release': r['release'], 'release_excess': str(r['release_excess']),
        'model': r['model'], 'model_share': _pct(r['model_share']),
        'model_fleet_share': _pct(r['model_fleet_share']), 'kb': r['kb'],
    }
    return PLACEHOLDER_RE.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def suggestions(r: dict, playbook: dict | None) -> list[str]:
    out = []
    for play in (playbook or {}).get('plays') or []:
        tag = play_matches(play, r)
        if tag is not None:
            out.append(fill(str(play['suggest']).strip(), r, tag))
        if len(out) == MAX_PLAYS:
            break
    return out


def focus(df: pd.DataFrame, full: pd.DataFrame, rules, end=None, ranges=None, baseline_days: int = 20,
          window_days: int | None = None, top: int = TOP) -> pd.DataFrame:
    """The top problems with their reasons and suggested actions (from the rules' playbook, if any)."""
    p = problems(df, full, rules.release_list, end, ranges, baseline_days, window_days).head(top)
    p['suggestions'] = [suggestions(r, rules.playbook) for r in p.to_dict('records')] if len(p) else []
    return p.drop(columns=['tag_rates'], errors='ignore')[COLUMNS]
