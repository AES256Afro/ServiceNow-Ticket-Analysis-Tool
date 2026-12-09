"""Release impact: tickets per business day before, during and after each rollout window."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

# How far a phase may reach past other releases' windows to find its free business days (about a year), so
# back-to-back rollouts still get a full baseline when the data has one.
PHASE_SEARCH_LIMIT = 260
# The Release impact screen, the exports and the CLI all start from this, so their figures agree.
DEFAULT_BASELINE_DAYS = 20
# The export's last day is partial (pulled mid-day) when its last ticket came this many hours before the usual last
# ticket of a weekday, measured over at least PARTIAL_MIN_DAYS other weekdays.
PARTIAL_HOURS = 3
PARTIAL_MIN_DAYS = 5


def round1(x: float) -> float:
    # numpy rounds half to even on the scaled value (20.85 -> 20.8); the reference table was
    # produced that way, so plain round() on a Python float would differ in the last digit.
    return float(np.round(np.float64(x), 1))


def business_days(start: dt.date, n: int, forward: bool = True) -> list[dt.date]:
    """n weekdays from start (inclusive) going forward, or the n weekdays before start going back."""
    step = dt.timedelta(days=1 if forward else -1)
    out, d = [], start if forward else start + step
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += step
    return out if forward else out[::-1]


def release_start(r: dict) -> dt.date:
    s = r['start']
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s))


def markers(releases: list[dict]) -> list[tuple[dt.date, str]]:
    """(start date, name) per release, for release lines on trend charts."""
    return [(release_start(r), r['name']) for r in releases]


def coverage(df: pd.DataFrame) -> list[tuple[dt.date, dt.date]]:
    """Day ranges the loaded exports cover: each file's first to last day, merged where they touch.

    Two exports with months between them leave a gap that no file describes; counting those days
    as zero tickets would invent a drop and inflate any release measured across it. Ranges with only
    a weekend between them count as touching. Pass the rows before duplicates across files are
    dropped (load_exports keeps that result in LoadReport.coverage): after the drop an overlapping
    file seems to start at its first ticket the other file did not have.
    """
    if df.empty:
        return []
    day = df['Created'].dt.date
    spans = (day.groupby(df['source_file']).agg(['min', 'max']).itertuples(index=False, name=None)
             if 'source_file' in df else [(day.min(), day.max())])
    out: list[list[dt.date]] = []
    for lo, hi in sorted(spans):
        if out and (lo <= out[-1][1] + dt.timedelta(days=1)
                    or np.busday_count(out[-1][1] + dt.timedelta(days=1), lo) == 0):
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    # A partial last day counted as covered would read as a quiet day in every rate and comparison that ends on
    # it; its tickets still count wherever tickets are counted.
    part = partial_last_day(df)
    if part is not None and out[-1][1] == part:
        out[-1][1] = part - dt.timedelta(days=1)
        if out[-1][1] < out[-1][0]:
            out.pop()
    return [(lo, hi) for lo, hi in out]


def last_ticket_times(df: pd.DataFrame) -> tuple[dt.date, dt.time, dt.time] | None:
    """(last day, its last ticket's time, the median last-ticket time of the other weekdays), or None when the
    last day is a weekend day or fewer than PARTIAL_MIN_DAYS other weekdays have tickets."""
    if df.empty:
        return None
    created = df['Created']
    last = created.groupby(created.dt.date).max()
    day = last.index[-1]
    others = last.iloc[:-1]
    others = others[[d.weekday() < 5 for d in others.index]]
    if day.weekday() >= 5 or len(others) < PARTIAL_MIN_DAYS:
        return None
    minutes = others.dt.hour * 60 + others.dt.minute
    usual = int(np.median(minutes))
    return day, last.iloc[-1].time(), dt.time(usual // 60, usual % 60)


def partial_last_day(df: pd.DataFrame) -> dt.date | None:
    """The last loaded day when it looks cut short: a weekday whose last ticket came PARTIAL_HOURS or more before
    the usual last ticket (an export pulled at noon). None otherwise."""
    t = last_ticket_times(df)
    if t is None:
        return None
    day, last, usual = t
    return day if (usual.hour * 60 + usual.minute) - (last.hour * 60 + last.minute) >= PARTIAL_HOURS * 60 else None


def gaps(ranges: list) -> list[tuple[dt.date, dt.date]]:
    """(first, last) missing day between consecutive coverage ranges."""
    return [(hi + dt.timedelta(days=1), lo - dt.timedelta(days=1)) for (_, hi), (lo, _) in zip(ranges, ranges[1:])]


def as_ranges(data_range, df: pd.DataFrame) -> list[tuple[dt.date, dt.date]]:
    """data_range as a list of (first, last) day pairs: one pair, several, or worked out from df."""
    if data_range is None:
        return coverage(df)
    if len(data_range) == 2 and isinstance(data_range[0], dt.date):
        return [tuple(data_range)]
    return [tuple(r) for r in data_range]


def windows_for(releases: list[dict], window_days: int | None = None) -> dict[str, list[dt.date]]:
    return {r['name']: business_days(release_start(r), int(window_days or r['rollout_business_days'])) for r in releases}


def phase_days(release: dict, all_windows: dict[str, list[dt.date]], baseline_days: int = DEFAULT_BASELINE_DAYS,
               after_days: int | None = None, ranges: list | None = None) -> dict[str, list[dt.date]]:
    """Baseline and after phases skip days inside any release window, so one rollout never inflates another's
    baseline.

    Days outside every (first, last) day pair in ranges (see coverage) are dropped from every phase:
    with no export behind them they would count as zero-ticket days and skew the change. A phase can
    then be shorter than asked, or empty. Without ranges no day is dropped.
    """
    w = all_windows[release['name']]
    busy = {d for ws in all_windows.values() for d in ws}
    base = _free_days(w[0], baseline_days, busy, forward=False)
    after_n = baseline_days if after_days is None else after_days
    after = _free_days(w[-1] + dt.timedelta(days=1), after_n, busy, forward=True)

    def inside(days):
        return [d for d in days if any(lo <= d <= hi for lo, hi in ranges)] if ranges is not None else days
    return {'baseline': inside(base), 'window': inside(w), 'after': inside(after)}


def _free_days(start: dt.date, n: int, busy: set, forward: bool) -> list[dt.date]:
    """The n business days nearest start (after it, or before it going back) that sit in no release window."""
    days = business_days(start, n + PHASE_SEARCH_LIMIT, forward=forward)
    free = [d for d in (days if forward else reversed(days)) if d not in busy][:n]
    return free if forward else free[::-1]


def _rate(daily: pd.Series, days: list[dt.date]) -> float:
    return sum(int(daily.get(d, 0)) for d in days) / len(days) if days else float('nan')


def release_impact(df: pd.DataFrame, releases: list[dict], baseline_days: int = DEFAULT_BASELINE_DAYS,
                   window_days: int | None = None, after_days: int | None = None,
                   data_range=None) -> pd.DataFrame:
    """One row per release: per-day rates per phase, percent change and excess tickets.

    df holds the tickets to count (normally macOS only), with a datetime 'Created' column.
    Days outside data_range are dropped rather than counted as zero. data_range is one (first, last)
    day pair or a list of them (see coverage); by default it is worked out from df. Pass the loaded
    exports' coverage when df is a filtered subset: the subset's own first and last ticket would
    turn quiet days inside the export into "no data" and shrink the baseline.
    """
    daily = daily_series(df)
    ranges = as_ranges(data_range, df)
    wins = windows_for(releases, window_days)
    rows = []
    for r in releases:
        ph = phase_days(r, wins, baseline_days, after_days, ranges=ranges)
        w = ph['window']
        base = _rate(daily, ph['baseline'])
        actual = sum(int(daily.get(d, 0)) for d in w)
        row = {'name': r['name'], 'start': str(release_start(r)), 'business_days': len(w),
               'baseline_days': len(ph['baseline']), 'baseline_per_day': round1(base),
               'window_per_day': None, 'after_per_day': None, 'pct_change': None, 'excess_tickets': None}
        if w:
            row['window_per_day'] = round1(actual / len(w))
            row['after_per_day'] = round1(_rate(daily, ph['after'])) if ph['after'] else None
            if pd.notna(base):
                row['pct_change'] = round1(100 * (actual / len(w) / base - 1)) if base else None
                row['excess_tickets'] = int(np.round(np.float64(actual - base * len(w))))
        rows.append(row)
    return pd.DataFrame(rows)


def rank_releases(impact: pd.DataFrame) -> pd.DataFrame:
    """Largest excess first. Equal excess shares a rank and keeps start order; a release without excess (its
    baseline or window has no days in the loaded data) has no rank and goes last."""
    excess = pd.to_numeric(impact['excess_tickets'], errors='coerce')
    out = (impact.assign(_x=excess, _s=impact['start'].astype(str))
           .sort_values(['_x', '_s'], ascending=[False, True], kind='stable', na_position='last')
           .reset_index(drop=True))
    out.insert(0, 'rank', out['_x'].rank(method='min', ascending=False).astype('Int64'))
    return out.drop(columns=['_x', '_s'])


def breakdown(df: pd.DataFrame, release: dict, releases: list[dict], by: str | list[str] = 'theme',
              baseline_days: int = DEFAULT_BASELINE_DAYS, window_days: int | None = None,
              data_range=None) -> pd.DataFrame:
    """Per-group baseline and window rates for one release, sorted by excess.

    data_range is as in release_impact.
    """
    wins = windows_for(releases if any(r['name'] == release['name'] for r in releases) else releases + [release],
                       window_days)
    ph = phase_days(release, wins, baseline_days, ranges=as_ranges(data_range, df))
    by = [by] if isinstance(by, str) else list(by)
    if not ph['window'] or not ph['baseline']:
        # No window or no baseline day inside the data: no per-group comparison. release_impact still reports
        # the window rate in that case; a breakdown without a baseline has nothing to show.
        return pd.DataFrame(columns=by + ['baseline_tickets', 'window_tickets', 'baseline_per_day', 'window_per_day',
                                          'pct_change', 'excess_tickets'])
    day = df['Created'].dt.date
    counts = {}
    for phase in ('baseline', 'window'):
        sub = df[day.isin(set(ph[phase]))]
        counts[phase] = sub.groupby(by).size()
    t = pd.DataFrame(counts).fillna(0)
    nb, nw = len(ph['baseline']), len(ph['window'])
    t['baseline_per_day'] = (t['baseline'] / nb).round(2)
    t['window_per_day'] = (t['window'] / nw).round(2)
    # From the unrounded rates: rounding first turns 1/60 per day into 0.02 and skews small groups.
    t['pct_change'] = ((t['window'] / nw) / (t['baseline'] / nb) * 100 - 100).round(1).where(t['baseline'] > 0)
    # The total comes from the summed counts, as in release_impact: summing the per-group floats can
    # land a hair off an exact half and round the other way.
    total = int(np.round(np.float64(t['window'].sum() - t['baseline'].sum() / nb * nw)))
    t['excess_tickets'] = _round_to_total(t['window'] - t['baseline'] / nb * nw, total)
    t = t.rename(columns={'baseline': 'baseline_tickets', 'window': 'window_tickets'})
    t[['baseline_tickets', 'window_tickets']] = t[['baseline_tickets', 'window_tickets']].astype(int)
    return t.sort_values('excess_tickets', ascending=False).reset_index()


def _round_to_total(raw: pd.Series, total: int) -> pd.Series:
    """Whole tickets per group that add up to the rounded total release_impact reports.

    Rounding each group on its own let the theme rows of a release miss its total by a few tickets.
    """
    if raw.empty:
        return raw.astype(int)
    floor = np.floor(raw)
    short = total - int(floor.sum())
    bump = (raw - floor).sort_values(ascending=False, kind='stable').index[:short]
    out = floor.astype(int)
    out.loc[bump] += 1
    return out


def daily_series(df: pd.DataFrame) -> pd.Series:
    """Tickets per calendar day of Created."""
    return df.groupby(df['Created'].dt.date).size()
