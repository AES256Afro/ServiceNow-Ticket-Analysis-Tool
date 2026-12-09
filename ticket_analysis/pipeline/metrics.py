"""Aggregate tables: themes, sub-themes, tags, trends, repeat devices and follow-up chains."""
from __future__ import annotations

from collections import Counter

import pandas as pd

FOLLOWUP_DAYS = 30


# Load sets escalated from this field (load.py); the exports and the app help quote the same sentence.
ESCALATION_DEFINITION = ('Escalated: tickets with a value in the export\'s Time to first escalation field. The '
                         'escalation rate is the share of an item\'s tickets that were escalated')
REPEAT_DEFINITION = (f'tickets whose asset had another ticket in the previous {FOLLOWUP_DAYS} days, looked up in '
                     'all loaded data (any platform, before the window or outside the filters); blank asset IDs '
                     'never repeat')


def add_repeat_flags(df: pd.DataFrame, days: int = FOLLOWUP_DAYS) -> pd.DataFrame:
    """repeat_30d: the same asset had another ticket in the previous `days` days.

    The column keeps the name repeat_30d whatever `days` is, since every reader looks it up by that name.

    The asset ID stands in for the caller, since exports have no caller column.
    """
    out = df.copy()
    has_asset = out['asset_id'] != ''
    # Number breaks ties between tickets logged in the same second, so the flag does not follow upload order.
    s = out.loc[has_asset].sort_values(['asset_id', 'Created', 'Number'], kind='stable')
    prev = s.groupby('asset_id')['Created'].shift(1)
    flag = (s['Created'] - prev) <= pd.Timedelta(days=days)
    out['repeat_30d'] = False
    out.loc[flag.index, 'repeat_30d'] = flag.fillna(False).astype(bool)
    return out


def overview_stats(df: pd.DataFrame) -> dict:
    mac = df[df['platform'] == 'macOS']
    mob = df[df['platform'] == 'mobile']
    return {
        'tickets': len(df),
        'mac_tickets': len(mac),
        'unique_mac_assets': int(mac.loc[mac['asset_id'] != '', 'asset_id'].nunique()),
        'mobile_tickets': len(mob),
        'mobile_by_device': mob['subtheme'].value_counts().to_dict(),
        'windows_tickets': int((df['platform'] == 'windows').sum()),
        'escalated_share': round(float(df['escalated'].mean()), 3) if len(df) else 0.0,
        'low_info_tickets': int(df['low_info'].sum()),
    }


def unclassified(df: pd.DataFrame, theme: str) -> tuple[int, float]:
    """(count, share) of Mac tickets that no rule gave a theme: they carry the rules' unclassified theme."""
    mac = df[df['platform'] == 'macOS']
    n = int((mac['theme'] == theme).sum())
    return n, (n / len(mac) if len(mac) else 0.0)


def theme_table(df: pd.DataFrame, by: str = 'theme') -> pd.DataFrame:
    if 'repeat_30d' not in df:
        df = add_repeat_flags(df)
    if df.empty:
        return pd.DataFrame(columns=[by, 'tickets', 'share', 'unique_assets', 'escalation_rate', 'repeat_share',
                                     'reopen_rate', 'low_info_share', 'avg_reassignments'])
    g = df.groupby(by)
    t = pd.DataFrame({
        'tickets': g.size(),
        'unique_assets': g['asset_id'].agg(lambda s: s[s != ''].nunique()),
        'escalation_rate': g['escalated'].mean().round(3),
        'repeat_share': g['repeat_30d'].mean().round(3),
        'reopen_rate': g['reopens'].apply(lambda s: (s.fillna(0) > 0).mean()).round(3),
        'low_info_share': g['low_info'].mean().round(3),
        'avg_reassignments': g['reassignments'].mean().round(2),
    })
    t.insert(1, 'share', (t['tickets'] / t['tickets'].sum()).round(3))
    return t.sort_values('tickets', ascending=False).reset_index()


def group_table(df: pd.DataFrame, groups: dict[str, list[str]]) -> pd.DataFrame:
    """theme_table for each theme group: the group's tickets, its share of df, and its themes largest first.

    Every group gets a row, so one with no tickets in the window still shows as 0."""
    cols = ['group', 'tickets', 'share', 'unique_assets', 'escalation_rate', 'repeat_share', 'themes']
    if not groups:
        return pd.DataFrame(columns=cols)
    if 'repeat_30d' not in df:
        df = add_repeat_flags(df)
    rows = []
    for name, members in groups.items():
        d = df[df['theme'].isin(members)]
        counts = d['theme'].value_counts()
        rows.append({
            'group': name, 'tickets': len(d), 'share': round(len(d) / len(df), 3) if len(df) else 0.0,
            'unique_assets': d.loc[d['asset_id'] != '', 'asset_id'].nunique(),
            'escalation_rate': round(float(d['escalated'].mean()), 3) if len(d) else 0.0,
            'repeat_share': round(float(d['repeat_30d'].mean()), 3) if len(d) else 0.0,
            'themes': '; '.join([f'{k} ({v})' for k, v in counts.items()]
                                + [f'{t} (0)' for t in members if t not in counts]),
        })
    return pd.DataFrame(rows, columns=cols).sort_values('tickets', ascending=False, kind='stable') \
        .reset_index(drop=True)


def tag_rates(df: pd.DataFrame, by: str = 'theme') -> pd.DataFrame:
    """Tag counts and the share of tickets in each group that carry the tag."""
    rows = []
    for key, sub in df.groupby(by):
        n = len(sub)
        c = Counter(t for tags in sub['tags'] for t in tags)
        for tag, k in c.items():
            rows.append({by: key, 'tag': tag, 'tickets': k, 'rate': round(k / n, 3) if n else 0.0})
    cols = [by, 'tag', 'tickets', 'rate']
    return pd.DataFrame(rows, columns=cols).sort_values([by, 'tickets'], ascending=[True, False]).reset_index(drop=True)


def tag_matrix(df: pd.DataFrame, by: str = 'theme') -> pd.DataFrame:
    """Wide table: rows are groups, columns are tags, cells are the rate.

    A group whose tickets carry no tag keeps a row of zeros, so the table lists every group in df.
    """
    wide = tag_rates(df, by).pivot_table(index=by, columns='tag', values='rate', fill_value=0.0)
    return wide.reindex(sorted(df[by].dropna().unique()), fill_value=0.0).rename_axis(by)


def trend(df: pd.DataFrame, freq: str = 'week', by: str | None = None, start=None, end=None,
          ranges: list | None = None) -> pd.DataFrame:
    """Tickets per week (weeks start Monday) or month.

    Without `by`, periods with no tickets are filled with 0 so a quiet week shows as a dip rather
    than vanishing from the line. With start/end (the analysis window), a `partial` column marks
    periods the window only covers in part: their counts are not comparable with full periods.
    ranges (releases.coverage) are the days the loaded exports cover: a period with none of them is
    left out rather than shown as zero tickets, and one with only some of them is partial.
    """
    col = 'week' if freq == 'week' else 'month'
    keys = [col] + ([by] if by else [])
    out = df.groupby(keys).size().rename('tickets').reset_index()
    if by or out.empty:
        return out
    lo = pd.Timestamp(start) if start is not None else out[col].min()
    hi = pd.Timestamp(end) if end is not None else out[col].max()
    rule = 'W-MON' if col == 'week' else 'MS'
    first = lo.to_period('W-SUN').start_time if col == 'week' else lo.to_period('M').start_time
    idx = pd.date_range(first, hi, freq=rule)
    out = out.set_index(col).reindex(idx.union(out[col]), fill_value=0).rename_axis(col).reset_index()
    span_end = out[col] + (pd.Timedelta(days=6) if col == 'week' else pd.offsets.MonthEnd(0))
    # Only a side the caller set can cut a period short; without an end the last period runs to its own end.
    if start is not None or end is not None or ranges:
        out['partial'] = False
    if start is not None:
        out['partial'] |= out[col] < lo.normalize()
    if end is not None:
        out['partial'] |= span_end > hi.normalize()
    if ranges:
        spans = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b in ranges]
        covered = pd.Series([sum(max(0, (min(e, b) - max(s, a)).days + 1) for a, b in spans)
                             for s, e in zip(out[col], span_end)],
                            index=out.index)
        length = (span_end - out[col]).dt.days + 1
        out['partial'] |= covered < length
        out = out[covered > 0].reset_index(drop=True)
    return out


def tickets_per_asset(df: pd.DataFrame) -> pd.DataFrame:
    per = df.loc[df['asset_id'] != ''].groupby('asset_id').size()
    dist = per.value_counts().sort_index()
    return pd.DataFrame({'tickets_per_asset': dist.index, 'assets': dist.values})


def top_assets(df: pd.DataFrame, n: int = 25) -> pd.DataFrame:
    d = df.loc[df['asset_id'] != '']
    if d.empty:
        return pd.DataFrame(columns=['asset_id', 'model', 'tickets', 'themes', 'first', 'last'])
    g = d.groupby('asset_id')
    t = pd.DataFrame({'model': g['model'].first(), 'tickets': g.size(), 'first': g['Created'].min(),
                      'last': g['Created'].max()})
    t = t.sort_values(['tickets', 'last'], ascending=[False, False]).head(n)
    # The theme list only for the assets kept: built for every asset it took most of the time.
    kept = d[d['asset_id'].isin(t.index)].groupby('asset_id')['theme']
    t.insert(2, 'themes', kept.agg(lambda s: '; '.join(f'{k} ({v})' for k, v in s.value_counts().items()))
             .reindex(t.index))
    return t.reset_index()


def followup_pairs(df: pd.DataFrame, days: int = FOLLOWUP_DAYS, by: str = 'theme') -> pd.DataFrame:
    """Consecutive tickets on one asset no more than `days` apart."""
    d = df.loc[df['asset_id'] != ''].sort_values(['asset_id', 'Created', 'Number'], kind='stable')
    # Only the columns read below: shifting the whole frame copies every note field of every ticket.
    nxt = d.groupby('asset_id')[['Created', by, 'Number']].shift(-1)
    gap = nxt['Created'] - d['Created']
    keep = gap <= pd.Timedelta(days=days)
    return pd.DataFrame({'asset_id': d.loc[keep, 'asset_id'], 'from': d.loc[keep, by], 'to': nxt.loc[keep, by],
                         'from_number': d.loc[keep, 'Number'], 'to_number': nxt.loc[keep, 'Number'],
                         'gap_days': (gap[keep].dt.total_seconds() / 86400).round(1)})


def followup_matrix(p: pd.DataFrame) -> pd.DataFrame:
    """Pairs from followup_pairs counted by the first ticket's group (rows) and the next one's (columns)."""
    if p.empty:
        return pd.DataFrame()
    m = pd.crosstab(p['from'], p['to'])
    # Case-blind order: "macOS updates" sorted after "Windows" and "Ticket follow-up" as plain sorting does.
    return m.reindex(index=sorted(m.index, key=str.casefold), columns=sorted(m.columns, key=str.casefold))


def kb_table(df: pd.DataFrame) -> pd.DataFrame:
    c = Counter(kb for kbs in df['kb_articles'] for kb in kbs)
    return pd.DataFrame([{'article': k, 'title': t, 'tickets': n} for (k, t), n in c.most_common()],
                        columns=['article', 'title', 'tickets'])


def basis_table(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby(['theme', 'theme_basis']).size().unstack(fill_value=0).reset_index()
