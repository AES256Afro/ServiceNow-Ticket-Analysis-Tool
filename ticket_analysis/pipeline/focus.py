"""Rank the Mac problems worth fixing first and attach suggestions from playbook.yaml.

A problem is one theme / sub-theme pair, or a whole theme when ranking by theme. Its score is weighted tickets:
every ticket counts once, an escalated ticket or one on an asset that had another ticket in the previous 30 days
counts more, and a problem that is growing counts more than one that is fading. The score orders the list; the
reasons and the plays are what the engineer acts on.

A play is either an action (a fix, with the security requirement it must keep and the guidance behind it) or a
check (a setting or process of our own that may be producing the tickets).
"""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter

import pandas as pd

from . import metrics as M
from .releases import DEFAULT_BASELINE_DAYS, as_ranges, breakdown, release_start, windows_for

TOP = 10
MIN_TICKETS = 5
RECENT_DAYS = 28
PRIOR_DAYS = 84
# Below this many tickets in the prior period a growth figure is noise (2 to 4 tickets reads as +100%).
MIN_PRIOR_TICKETS = 10
GROWTH_CLIP = (0.75, 1.5)
# A release counts as linked to a problem when the problem gained at least this many tickets in its window.
MIN_RELEASE_EXCESS = 3
# The evidence line names a linked release only from this many: "+3 during Release Bravo" on a 219-ticket theme read
# as blaming the release. The same threshold as the shipped release play.
EVIDENCE_RELEASE_EXCESS = 10
MAX_ACTIONS = 3
MAX_CHECKS = 2
# A theme's suggestions also draw on its largest sub-themes, where the repeated fix is not diluted.
DRIVERS = 3
LEVELS = ('theme', 'subtheme')
DEFAULT_LEVEL = 'theme'
LEVEL_NOUNS = {'theme': ('theme', 'themes'), 'subtheme': ('sub-theme', 'sub-themes')}
LEVEL_LABELS = {k: many.capitalize() for k, (_, many) in LEVEL_NOUNS.items()}
KINDS = ('action', 'check')

SCORE_NOTE = ('The score is a weighted ticket count: tickets × (1 + escalation rate) × (1 + repeat share) × trend '
              'factor. A theme whose tickets were all escalated scores twice its ticket count, and repeats (tickets on '
              'a Mac that had another ticket in the 30 days before) raise it the same way. The trend factor compares '
              f'tickets per day in the last {RECENT_DAYS} days with the {PRIOR_DAYS} days before, which can reach back '
              'before the window and count only days the loaded files cover. It stays between '
              f'{GROWTH_CLIP[0]} and {GROWTH_CLIP[1]}, and is 1 when those {PRIOR_DAYS} days hold fewer than '
              f'{MIN_PRIOR_TICKETS} tickets. Themes and sub-themes with fewer than {MIN_TICKETS} tickets are not '
              'ranked.')
PLAYS_NOTE = (f'Each item shows up to {MAX_ACTIONS} actions and up to {MAX_CHECKS} checks: the first ones in the file '
              'whose conditions it meets. An action is a fix, with the security requirement it must keep and the '
              'guidance behind it. A check is a setting or process of our own that may be producing the tickets. A '
              f"theme's suggestions can also come from its {DRIVERS} largest sub-themes; those start with the "
              "sub-theme's name and ticket count.")
NO_PLAY = 'No suggestion in playbook.yaml fits this item.'
NO_PLAYBOOK = 'No playbook.yaml in the rules folder, so items are ranked without suggestions.'
REFERENCE_NOTE = ('References name public guidance by publication and control. Confirm the current revision and the '
                  'organization\'s own policy before changing a control.')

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
PLAY_FIELDS = {'name', 'kind', 'when', 'suggest', 'keeps', 'guidance'}
PLACEHOLDERS = {'tickets', 'item', 'theme', 'subtheme', 'tag', 'tag_rate', 'escalation_rate', 'repeat_share',
                'reopen_rate', 'low_info_share', 'growth', 'release', 'release_excess', 'model', 'model_share',
                'model_fleet_share', 'kb'}
PLACEHOLDER_RE = re.compile(r'\{(\w+)\}')
DEFAULT_TAG_RATE = 0.2

COLUMNS = ['rank', 'theme', 'subtheme', 'tickets', 'share', 'score', 'escalation_rate', 'repeat_share',
           'reopen_rate', 'low_info_share', 'growth', 'release', 'release_excess', 'top_tag', 'top_tag_rate',
           'model', 'model_share', 'model_fleet_share', 'model_lift', 'kb', 'why', 'drivers', 'evidence',
           'evidence_open', 'suggestions']


# The columns problems() reads from the window's Mac tickets.
USED = ['Created', 'theme', 'subtheme', 'model', 'asset_id', 'tags', 'kb_articles', 'escalated', 'repeat_30d',
        'reopens', 'low_info']


def _keys(by: str) -> list[str]:
    if by not in LEVELS:
        raise ValueError(f'by must be one of {LEVELS}, got {by!r}')
    return ['theme', 'subtheme'] if by == 'subtheme' else ['theme']


def _covered_days(ranges: list, lo: dt.date, hi: dt.date) -> int:
    return sum(max(0, (min(b, hi) - max(a, lo)).days + 1) for a, b in ranges)


def _growth(all_mac: pd.DataFrame, end: dt.date, ranges: list, keys: list[str]) -> dict:
    """Per group: change in tickets per covered day, last RECENT_DAYS against the PRIOR_DAYS before."""
    r_lo = end - dt.timedelta(days=RECENT_DAYS - 1)
    p_hi = r_lo - dt.timedelta(days=1)
    p_lo = p_hi - dt.timedelta(days=PRIOR_DAYS - 1)
    nr, np_ = _covered_days(ranges, r_lo, end), _covered_days(ranges, p_lo, p_hi)
    if not nr or not np_:
        return {}
    day = all_mac['Created'].dt.date
    recent = all_mac[(day >= r_lo) & (day <= end)].groupby(keys).size()
    prior = all_mac[(day >= p_lo) & (day <= p_hi)].groupby(keys).size()
    t = pd.DataFrame({'recent': recent, 'prior': prior}).fillna(0)
    g = ((t['recent'] / nr) / (t['prior'] / np_) - 1).where(t['prior'] >= MIN_PRIOR_TICKETS).round(3)
    return {(k if isinstance(k, tuple) else (k,)): float(v) for k, v in g.items() if pd.notna(v)}


def _release_links(all_mac: pd.DataFrame, releases: list[dict], start: dt.date, end: dt.date, ranges: list,
                   baseline_days: int, window_days: int | None, keys: list[str]) -> dict:
    """Group -> (release name, excess tickets) for the release in the window that added most."""
    best: dict = {}
    wins = windows_for(releases, window_days)
    for r in releases:
        days = wins.get(r['name']) or []
        if not days or days[-1] < start or release_start(r) > end:
            continue
        b = breakdown(all_mac, r, releases, keys, baseline_days, window_days, ranges)
        for row in b.to_dict('records'):
            x = int(row['excess_tickets'])
            key = tuple(row[k] for k in keys)
            if x >= MIN_RELEASE_EXCESS and x > best.get(key, ('', 0))[1]:
                best[key] = (str(r['name']), x)
    return best


def _top(counter: Counter, n: int) -> tuple[str, float]:
    if not counter or not n:
        return '', 0.0
    k, c = counter.most_common(1)[0]
    return k, round(c / n, 3)


def problems(df: pd.DataFrame, full: pd.DataFrame, releases: list[dict] | None = None, end=None,
             ranges=None, baseline_days: int = DEFAULT_BASELINE_DAYS, window_days: int | None = None,
             by: str = DEFAULT_LEVEL) -> pd.DataFrame:
    """Every Mac group with at least MIN_TICKETS tickets in df, scored and sorted.

    A group is a theme / sub-theme pair (by='subtheme') or a whole theme (by='theme', sub-theme left blank).
    df is the analysis window (filters applied); full is all loaded tickets with the same filters but no window,
    for the growth and release comparisons that reach back before the window. ranges are the day ranges the
    loaded files cover (releases.coverage); without them they come from full.
    """
    keys = _keys(by)
    full = M.add_repeat_flags(full) if 'repeat_30d' not in full else full
    if 'repeat_30d' not in df:
        df = df.join(full['repeat_30d']) if full.index.is_unique and df.index.isin(full.index).all() \
            else M.add_repeat_flags(df)
    # Only the columns read below: copying the note fields of every Mac ticket cost more than the scoring.
    mac = df.loc[df['platform'] == 'macOS', [c for c in USED if c in df]]
    if mac.empty:
        return pd.DataFrame(columns=COLUMNS)
    all_mac = full.loc[full['platform'] == 'macOS', ['Created'] + keys]
    ranges = as_ranges(ranges, full)
    end = pd.Timestamp(end).date() if end is not None else mac['Created'].max().date()
    start = mac['Created'].min().date()
    growth = _growth(all_mac, end, ranges, keys)
    links = _release_links(all_mac, releases or [], start, end, ranges, baseline_days, window_days, keys)
    # An Asset cell with no " - " part is both the asset ID and the model (load.split_asset), and nothing tells
    # which. It never counts as a model: an ID names one device, and the cell is a loaded asset ID, which the
    # export check refuses.
    mac = mac.assign(model=mac['model'].where(mac['model'].str.upper() != mac['asset_id'], ''))
    # A fleet that is mostly one model puts most of every problem on it; only a share well above the model's
    # share of all Mac tickets points at the hardware. Both shares count tickets with no model in the
    # denominator, as the text says "of all Mac tickets".
    fleet = mac['model'].value_counts(normalize=True)
    rows = []
    for key, g in mac.groupby(keys, sort=False):
        key = key if isinstance(key, tuple) else (key,)
        n = len(g)
        if n < MIN_TICKETS:
            continue
        tags = Counter(t for ts in g['tags'] for t in ts)
        top_tag, top_rate = _top(tags, n)
        model, model_share = _top(Counter(g['model'][g['model'] != '']), n)
        fleet_share = float(fleet.get(model, 0.0)) if model else 0.0
        kbs = Counter(k for ks in g['kb_articles'] for k, _ in ks)
        gr = growth.get(key)
        rel, excess = links.get(key, ('', 0))
        row = {
            'theme': key[0], 'subtheme': key[1] if by == 'subtheme' else '', 'tickets': n,
            'share': round(n / len(mac), 3),
            'escalation_rate': round(float(g['escalated'].mean()), 3),
            'repeat_share': round(float(g['repeat_30d'].mean()), 3),
            'reopen_rate': round(float((g['reopens'].fillna(0) > 0).mean()), 3),
            'low_info_share': round(float(g['low_info'].mean()), 3),
            'growth': gr, 'release': rel, 'release_excess': excess,
            'top_tag': top_tag, 'top_tag_rate': top_rate, 'model': model, 'model_share': model_share,
            'model_fleet_share': round(fleet_share, 3),
            'model_lift': round(model_share / fleet_share, 2) if fleet_share else 0.0,
            'kb': kbs.most_common(1)[0][0] if kbs else '',
            'tag_rates': {t: c / n for t, c in tags.items()},
        }
        factor = trend_factor(gr)
        row['score'] = round(n * (1 + row['escalation_rate']) * (1 + row['repeat_share']) * factor, 1)
        rows.append(row)
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.DataFrame(rows).sort_values(['score', 'tickets', 'theme', 'subtheme'],
                                         ascending=[False, False, True, True], kind='stable').reset_index(drop=True)
    # A column of floats and None becomes NaN, and NaN passes "is None" and fails every comparison: a play
    # with min_growth would then match a problem that has no growth figure.
    out['growth'] = pd.Series([None if pd.isna(v) else float(v) for v in out['growth']], index=out.index,
                              dtype=object)
    out.insert(0, 'rank', range(1, len(out) + 1))
    out['why'] = [why(r) for r in out.to_dict('records')]
    return out


def item(r: dict) -> str:
    """What a problem is called: its sub-theme, or its theme when ranking by theme."""
    return r['subtheme'] or r['theme']


def pct(x: float) -> str:
    return f'{x:.0%}'


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def group_lines(listed: pd.DataFrame, mac: pd.DataFrame, groups: dict[str, list[str]]) -> list[str]:
    """One sentence per theme group: its Mac tickets and where its items stand in the list shown.

    A group of several small themes can hold more tickets than the top item while none of its themes ranks high;
    this line is where that shows."""
    out = []
    for r in M.group_table(mac, groups).itertuples():
        ranks = [str(x) for x in listed.loc[listed['theme'].isin(groups[r.group]), 'rank']]
        n = len(groups[r.group])
        where = (f'its items in this list rank {_and(ranks)}' if len(ranks) > 1 else
                 f'its item in this list ranks {ranks[0]}' if ranks else 'none of its items is in this list')
        out.append(f'{r.group}: {r.tickets:,} tickets ({pct(r.share)} of Mac tickets) across {n} '
                   f'{"theme" if n == 1 else "themes"}; {where}.')
    return out


def level_noun(by: str, n: int) -> str:
    """The level's noun for n items: theme or themes, sub-theme or sub-themes."""
    one, many = LEVEL_NOUNS[by]
    return one if n == 1 else many


def nothing_ranked(by: str) -> str:
    return f'No Mac {LEVEL_NOUNS[by][1]} have at least {MIN_TICKETS} tickets in the window, so nothing is ranked.'


def suggestions_note(playbook: dict | None) -> str:
    """Where suggestions come from: the playbook's plays, or the plain fact that there is no playbook."""
    if not playbook:
        return NO_PLAYBOOK
    n = len(playbook.get('plays') or [])
    return (f'Suggestions come from the {n} play{"" if n == 1 else "s"} (suggestion rules) in playbook.yaml. '
            f'{PLAYS_NOTE}')


def release_note(baseline_days: int) -> str:
    """How an item is linked to a release, in the words the evidence line and the release play use."""
    return (f'Release: an item is linked to a release when its tickets during the rollout exceed, by '
            f'{MIN_RELEASE_EXCESS} or more, what the rate of the {baseline_days} business days before predicts '
            f'(excess tickets, methodology step 6). The evidence line names the release from '
            f'{EVIDENCE_RELEASE_EXCESS} excess tickets.')


def signed_pct(x: float | None) -> str:
    """A growth figure as +40% or -12%; blank when there is none."""
    return '' if x is None else f'{x:+.0%}'


DRIVERS_LABEL = 'Largest sub-themes (share of this theme)'


def trend_factor(growth: float | None) -> float:
    """The score's trend factor for a growth figure."""
    return 1.0 if growth is None else min(max(1 + growth, GROWTH_CLIP[0]), GROWTH_CLIP[1])


def score_example(r: dict) -> str:
    """The score of item r worked out, for the "How this list was built" notes."""
    return (f'Item {r["rank"]}: {r["tickets"]:,} × {1 + r["escalation_rate"]:.3f} × {1 + r["repeat_share"]:.3f} × '
            f'{trend_factor(r["growth"]):.3f} = {r["score"]:,.0f}.')


def drivers_text(drivers: list[dict]) -> str:
    """A theme's largest sub-themes as "Restore 1,230 (60%), Schedule 12 (24%)".

    Counts carry a thousands separator: "Microsoft 365 1296" reads to the export privacy check as a phone number
    and the snapshot and findings report would be refused.
    """
    return ', '.join(f'{d["subtheme"]} {d["tickets"]:,} ({pct(d["share"])})' for d in drivers)


def why(r: dict) -> str:
    """The reasons behind a problem's rank, in plain words."""
    parts = [f'{r["tickets"]:,} tickets ({pct(r["share"])} of Mac tickets)']
    if r['growth'] is not None and abs(r['growth']) >= 0.15:
        parts.append(f'daily rate {"up" if r["growth"] > 0 else "down"} {pct(abs(r["growth"]))} in the last '
                     f'{RECENT_DAYS} days against the {PRIOR_DAYS} before')
    if r['escalation_rate'] >= 0.5:
        parts.append(f'{pct(r["escalation_rate"])} escalated')
    if r['repeat_share'] >= 0.2:
        parts.append(f'{pct(r["repeat_share"])} on a Mac that had another ticket in the 30 days before')
    if r['release'] and r['release_excess'] >= EVIDENCE_RELEASE_EXCESS:
        parts.append(f'{r["release_excess"]:,} more tickets than expected during the {r["release"]} rollout')
    if r['top_tag'] and r['top_tag_rate'] >= DEFAULT_TAG_RATE:
        # A tag records a cause, a fix or a status, so the line says only that tickets carry it.
        parts.append(f'{pct(r["top_tag_rate"])} tagged {r["top_tag"].replace("_", " ")}')
    if r['model_lift'] >= 1.5:
        parts.append(f'{pct(r["model_share"])} on {r["model"]} ({pct(r["model_fleet_share"])} of all Mac tickets)')
    if r['low_info_share'] >= 0.2:
        parts.append(f'{pct(r["low_info_share"])} closed without a usable note')
    return '; '.join(parts)


def _as_list(v) -> list:
    return [] if v is None else list(v) if isinstance(v, (list, tuple)) else [v]


def play_matches(play: dict, r: dict) -> str | None:
    """The tag a play matched on ('' when it names none), or None when it does not apply to problem r."""
    when = play.get('when') or {}
    if 'theme' in when and r['theme'] not in _as_list(when['theme']):
        return None
    # A problem ranked by theme has no sub-theme, so a play that names one waits for the sub-theme ranking.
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
        'tickets': f'{r["tickets"]:,}', 'item': item(r), 'theme': r['theme'], 'subtheme': r['subtheme'], 'tag': tag,
        'tag_rate': pct(r['tag_rates'].get(tag, 0.0)),
        'escalation_rate': pct(r['escalation_rate']), 'repeat_share': pct(r['repeat_share']),
        'reopen_rate': pct(r['reopen_rate']), 'low_info_share': pct(r['low_info_share']),
        'growth': signed_pct(r['growth']),
        'release': r['release'], 'release_excess': f'{r["release_excess"]:,}',
        'model': r['model'], 'model_share': pct(r['model_share']),
        'model_fleet_share': pct(r['model_fleet_share']), 'kb': r['kb'],
    }
    return PLACEHOLDER_RE.sub(lambda m: values.get(m.group(1), m.group(0)), ' '.join(str(text).split()))


def suggestions(r: dict, playbook: dict | None, drivers: list[dict] | tuple = ()) -> list[dict]:
    """The plays that fit problem r, in file order: up to MAX_ACTIONS actions and MAX_CHECKS checks.

    drivers are the problem's largest sub-themes when r is a whole theme. A play is tried on r first and then on
    each driver, and is used once, with the figures of the row it matched.
    Each suggestion is {'kind', 'source', 'tickets', 'text', 'keeps', 'guidance'}: source is the driver's sub-theme
    or '' and tickets its ticket count (0 for r itself), keeps is '' and guidance [] when the play has none.
    """
    out, left = [], {'action': MAX_ACTIONS, 'check': MAX_CHECKS}
    for play in (playbook or {}).get('plays') or []:
        kind = play.get('kind', 'action')
        if not left.get(kind):
            continue
        for row in (r, *drivers):
            tag = play_matches(play, row)
            if tag is not None:
                break
        else:
            continue
        left[kind] -= 1
        out.append({'kind': kind, 'source': '' if row is r else item(row),
                    'tickets': 0 if row is r else row['tickets'],
                    'text': fill(play['suggest'], row, tag),
                    'keeps': fill(play['keeps'], row, tag) if play.get('keeps') else '',
                    'guidance': [' '.join(str(g).split()) for g in _as_list(play.get('guidance'))]})
    return out


def lead(s: dict) -> str:
    """A suggestion's text, led by the sub-theme it was drawn from, for the workbook (as_text) and the findings
    report.

    A full stop, not a colon: the workbook's scrub reads "Forgot password: 86% ..." as a disclosed password and
    writes "Forgot password: [SECRET]". Markdown around the lead has the same effect ("prompts.**" looks like a
    value), so the report writes it plain. The screen and the snapshot write it in their own markup with the same
    full stop.
    """
    # The count says what a percentage in the text is a share of: "69% ended in a reimage" can be 9 of 13.
    return f'{s["source"]} ({s["tickets"]:,} tickets). {s["text"]}' if s['source'] else s['text']


def details(s: dict) -> list[tuple[str, str]]:
    """A suggestion's extra lines as (label, text), the empty ones left out."""
    return [(name, text) for name, text in (('Must keep', s['keeps']), ('Reference', '; '.join(s['guidance'])))
            if text]


def as_text(s: dict) -> str:
    """One suggestion on one line, for a spreadsheet cell."""
    return ' '.join([lead(s)] + [f'{name}: {text}' for name, text in details(s)])


def split(sugg: list[dict]) -> tuple[list[dict], list[dict]]:
    """(actions, checks)."""
    return [s for s in sugg if s['kind'] == 'action'], [s for s in sugg if s['kind'] == 'check']


def _ranked(df, full, rules, end, ranges, baseline_days, window_days, top, by):
    """The top problems, as a frame and as rows that keep their tag rates, and each row's largest sub-themes."""
    args = (df, full, rules.release_list, end, ranges, baseline_days, window_days)
    p = problems(*args, by)
    p = p if top is None else p.head(top)
    subs: dict = {}
    if by == 'theme' and len(p):
        for row in problems(*args, 'subtheme').to_dict('records'):
            subs.setdefault(row['theme'], []).append(row)
    rows = p.to_dict('records')
    return p, rows, [sorted(subs.get(r['theme'], []), key=lambda d: -d['tickets'])[:DRIVERS] for r in rows]


# What Focus can compare its list with: the same window moved back this many days (0: no comparison). The monthly
# run compares with last month's.
COMPARE_DAYS = {0: 'Nothing', 7: 'The list 7 days earlier', 30: 'The list 30 days earlier (last month)',
                91: 'The list 91 days earlier (last quarter)'}
# What Focus and the CLI compare with when nothing was chosen, if the loaded files or a kept list reach it: the
# monthly report's question is what changed since last month's.
DEFAULT_COMPARE = 30
COMPARE_HELP = ('A window that is one whole calendar month is compared with the month before (30) or the month '
                'three months before (91).')


# A calendar month is compared with the month before (30) or the same month a quarter back (91): moved back 30
# days, December's list met 1 November to 1 December, a day of December in it, and March's 30 January to 1 March.
MONTHS_BACK = {30: 1, 91: 3}


def _whole_month(start: dt.date, end: dt.date) -> bool:
    return (start.day == 1 and (end + dt.timedelta(days=1)).day == 1
            and (start.year, start.month) == (end.year, end.month))


def earlier_name(start: dt.date, end: dt.date, days: int) -> str:
    """What the earlier list is called in the text: for a whole calendar month the month it ranks, else the
    days moved back."""
    if _whole_month(start, end) and days in MONTHS_BACK:
        return ('the list for the month before' if MONTHS_BACK[days] == 1 else
                f'the list for the month {MONTHS_BACK[days]} months before')
    return f'the list {days} days earlier'


def earlier_window(start: dt.date, end: dt.date, days: int) -> tuple[dt.date, dt.date]:
    """The window the list `days` earlier ranked: this one moved back, or for a whole calendar month the month
    MONTHS_BACK before it."""
    if _whole_month(start, end) and days in MONTHS_BACK:
        k = start.year * 12 + start.month - 1 - MONTHS_BACK[days]
        s = dt.date(k // 12, k % 12 + 1, 1)
        return s, dt.date((k + 1) // 12, (k + 1) % 12 + 1, 1) - dt.timedelta(days=1)
    return start - dt.timedelta(days=days), end - dt.timedelta(days=days)


def uncovered_days(start: dt.date, end: dt.date, ranges) -> int:
    """Days from start to end that no loaded file covers."""
    covered: set[int] = set()
    for a, b in ranges or []:
        lo, hi = max(a, start), min(b, end)
        covered.update(range(lo.toordinal(), hi.toordinal() + 1))
    return (end - start).days + 1 - len(covered)


def earlier(full: pd.DataFrame, rules, start: dt.date, end: dt.date, days: int, ranges=None,
            baseline_days: int = DEFAULT_BASELINE_DAYS, window_days: int | None = None,
            by: str = DEFAULT_LEVEL) -> tuple[pd.DataFrame | None, str]:
    """The ranking of the window `days` earlier (earlier_window), from the loaded tickets: (ranked, its window as
    text), or (None, why it cannot be ranked).

    Tickets after the earlier window's end are cut first, so that list is the one a run on that day would have
    given: later tickets would otherwise count toward its trend and repeats.
    """
    s, e = earlier_window(start, end, days)
    ranges = as_ranges(ranges, full)
    missing = uncovered_days(s, e, ranges)
    if missing:
        # Fewer days of tickets would rank every item lower and read as an improvement.
        name = earlier_name(start, end, days)
        return None, (f'{name[0].upper()}{name[1:]} ranks {s} to {e}, but the loaded files do not cover '
                      f'{missing:,} of those days. Load an export that reaches back to {s} along with this one to '
                      'compare.')
    cut = full[full['Created'] < pd.Timestamp(e) + pd.Timedelta(days=1)]
    win = cut[cut['Created'] >= pd.Timestamp(s)]
    return problems(win, cut, rules.release_list, e, ranges, baseline_days, window_days, by), f'{s} to {e}'


# Ranked lists kept from built findings reports (local/settings.json, kept_lists), for a comparison the loaded
# files cannot reach back to: last month's export need not be loaded again. Aggregates only: names and counts.
KEPT_LISTS = 12
KEPT_ROWS = 100
# How far a kept list's first and last day may be from the window asked for: a monthly report is not always built
# on the same day. Never half the shift or more, or a 7-day comparison would find this window's own list.
KEPT_SLACK = 7


def kept_slack(days: int) -> int:
    return min(KEPT_SLACK, (days - 1) // 2)


def kept_entry(ranked: pd.DataFrame, by: str, start: dt.date, end: dt.date, version: str, filters: list[str],
               built: dt.date) -> dict:
    rows = ranked.head(KEPT_ROWS)[['rank', 'theme', 'subtheme', 'tickets', 'score']]
    return {'by': by, 'start': str(start), 'end': str(end), 'rules': version, 'filters': list(filters),
            'built': str(built),
            'rows': [{'rank': int(r['rank']), 'theme': str(r['theme']), 'subtheme': str(r['subtheme'] or ''),
                      'tickets': int(r['tickets']), 'score': float(r['score'])} for r in rows.to_dict('records')]}


def keep_list(lists, entry: dict) -> list[dict]:
    """lists with entry added, newest last: a rebuild of the same list replaces it; at most KEPT_LISTS."""
    def same(x):
        return all(x.get(k) == entry[k] for k in ('by', 'start', 'end', 'filters'))
    kept = [x for x in lists or [] if isinstance(x, dict) and not same(x)]
    return (kept + [entry])[-KEPT_LISTS:]


def from_kept(lists, by: str, start: dt.date, end: dt.date, days: int, filters: list[str],
              version: str) -> tuple[pd.DataFrame | None, str]:
    """The kept list closest to the window `days` earlier (earlier_window), for the same level and filters:
    (ranked, its window as text), or (None, '')."""
    s, e = earlier_window(start, end, days)
    slack = kept_slack(days)
    fits = []
    for x in lists or []:
        try:
            xs, xe = dt.date.fromisoformat(x['start']), dt.date.fromisoformat(x['end'])
            ok = x['by'] == by and list(x['filters']) == list(filters) and x['rows']
        except (KeyError, TypeError, ValueError):
            continue
        if ok and abs((xe - e).days) <= slack and abs((xs - s).days) <= slack:
            fits.append((abs((xe - e).days), x))
    if not fits:
        return None, ''
    x = min(fits, key=lambda f: f[0])[1]
    other = f', counted with rules {x["rules"]}, not {version}' if x['rules'] != version else ''
    return (pd.DataFrame(x['rows']),
            f'kept from the findings report built on {x["built"]}: window {x["start"]} to {x["end"]}{other}')


def comparison_lines(listed: pd.DataFrame, changes: tuple[str, dict, list[str]], days: int,
                     name: str | None = None) -> tuple[str, list[str]]:
    """A heading and its lines for the exports: each item's change, then the items no longer on the list. name:
    what the earlier list is called (earlier_name)."""
    when, lines, left = changes
    name = name or f'the list {days} days earlier'
    if not lines:
        return f'Not compared with {name}', [when]
    # No colon after the name: "Forgot password: New on the list" reads to the export check as a disclosed password,
    # and the check refused every sub-theme report once the comparison was on by default.
    out = [f'{r["rank"]}. {item(r)} · {lines[(r["theme"], r["subtheme"] or "")]}' for r in listed.to_dict('records')]
    return f'Compared with {name} ({when})', out + [f'No longer on the list: {x}' for x in left]


def compare(listed: pd.DataFrame, ranked_now: pd.DataFrame, before: pd.DataFrame,
            days: int, kept: bool = False, name: str | None = None) -> tuple[dict, list[str]]:
    """Each listed item's place in the earlier ranking, keyed by (theme, subtheme), and the items of the earlier
    list (as long as this one) that are no longer on it, with where they rank now. kept: before is a list kept from
    a findings report, which holds the first KEPT_ROWS items ranked with the rules in use then. name: what the
    earlier list is called (earlier_name)."""
    def key(r):
        return r['theme'], r['subtheme'] or ''
    name = name or f'the list {days} days earlier'
    top, when = len(listed), f'in {name}'
    old = {key(r): r for r in before.to_dict('records')}
    lines = {}
    for r in listed.to_dict('records'):
        o = old.get(key(r))
        if o is None:
            # A kept list stops at KEPT_ROWS items and may come from other rules, so absence there is not a count.
            lines[key(r)] = (f'Not in {name} as a findings report kept it, which holds the first {KEPT_ROWS} items '
                             'ranked with the rules in use then.' if kept else
                             f'New: fewer than {MIN_TICKETS} tickets then, so not ranked in {name}.')
            continue
        was = f'(score {o["score"]:,.0f}, {o["tickets"]:,} tickets then)'
        lines[key(r)] = (f'New on the list: rank {o["rank"]} {when} {was}.' if o['rank'] > top else
                         f'Up from rank {o["rank"]} {when} {was}.' if o['rank'] > r['rank'] else
                         f'Down from rank {o["rank"]} {when} {was}.' if o['rank'] < r['rank'] else
                         f'Same rank {when} {was}.')
    now = {key(r): r['rank'] for r in ranked_now.to_dict('records')}
    left = [f'{item(o)}, rank {o["rank"]} {when}, '
            + (f'rank {now[key(o)]} now.' if key(o) in now else f'fewer than {MIN_TICKETS} tickets now, so not ranked.')
            for o in before.head(top).to_dict('records') if key(o) not in lines]
    return lines, left


def change_word(line: str | None) -> str:
    """A compare() line in a few words, for the list at the top of Focus: 'up from rank 4', 'new to the list,
    rank 12 before', 'new, too few tickets before', 'same rank', 'not in the kept list', or '' with no
    comparison."""
    if not line:
        return ''
    for pattern, word in ((r'New on the list: rank (\d+)', 'new to the list, rank {} before'),
                          (r'New:', 'new, too few tickets before'),
                          (r'Up from rank (\d+)', 'up from rank {}'), (r'Down from rank (\d+)', 'down from rank {}'),
                          (r'Same rank', 'same rank'), (r'Not in .* kept it', 'not in the kept list')):
        m = re.match(pattern, line)
        if m:
            return word.format(*m.groups())
    return ''


def playbook_changes(df: pd.DataFrame, full: pd.DataFrame, rules, old_playbook: dict | None, plays: list[dict],
                     end=None, ranges=None, baseline_days: int = DEFAULT_BASELINE_DAYS, window_days: int | None = None,
                     top: int | None = TOP, by: str = DEFAULT_LEVEL) -> tuple[list, list]:
    """What a playbook edit does to the top problems, ranked with rules (whose playbook is the edited one).

    Returns (fits, changes). fits has a list for each play in plays: the problems it fits, as (item, shown). A
    problem that fits a play does not show it when plays earlier in the file fill that kind's slots. changes holds
    (item, dropped, added) for each problem whose suggestions differ from old_playbook's, as lead texts.
    """
    _, rows, lists = _ranked(df, full, rules, end, ranges, baseline_days, window_days, top, by)
    fits: list[list] = [[] for _ in plays]
    changes = []
    for r, ds in zip(rows, lists):
        now = suggestions(r, rules.playbook, ds)
        for hits, play in zip(fits, plays):
            mine = suggestions(r, {'plays': [play]}, ds)
            if mine:
                hits.append((item(r), mine[0] in now))
        before, after = [lead(s) for s in suggestions(r, old_playbook, ds)], [lead(s) for s in now]
        if before != after:
            changes.append((item(r), [t for t in before if t not in after], [t for t in after if t not in before]))
    return fits, changes


def focus(df: pd.DataFrame, full: pd.DataFrame, rules, end=None, ranges=None, baseline_days: int = DEFAULT_BASELINE_DAYS,
          window_days: int | None = None, top: int | None = TOP, by: str = DEFAULT_LEVEL) -> pd.DataFrame:
    """The top problems with their reasons and suggestions (from the rules' playbook, if any). top=None: all.

    drivers holds a theme's largest sub-themes as {'subtheme', 'tickets', 'share'} (share of the theme's
    tickets); it is empty when ranking by sub-theme.
    """
    p, rows, lists = _ranked(df, full, rules, end, ranges, baseline_days, window_days, top, by)
    # A theme with one sub-theme ("Apps 432 (100%)") gets no list: it would repeat the theme. Suggestions still
    # draw on it.
    p['drivers'] = [[] if len(ds) == 1 and ds[0]['tickets'] == r['tickets'] else
                    [{'subtheme': d['subtheme'], 'tickets': d['tickets'], 'share': round(d['tickets'] / r['tickets'], 3)}
                     for d in ds] for r, ds in zip(rows, lists)]
    p['suggestions'] = [suggestions(r, rules.playbook, ds) for r, ds in zip(rows, lists)]
    mac = df[df['platform'] == 'macOS'] if 'platform' in df else df
    ra = M.repeat_assets(mac)
    # Grouped once: filtering every Mac ticket for each of 40 sub-theme items took most of focus() at 50,000 rows.
    keys = _keys(by)
    groups = {(k if isinstance(k, tuple) else (k,)): g for k, g in mac.groupby(keys, sort=False)}
    base, none = shares(mac), mac.iloc[:0]
    items = [evidence_items(r, groups.get(tuple(r[k] for k in keys), none), ra, rules.expected_tags, base)
             for r in rows]
    p['evidence'] = [[text for text, _ in x] for x in items]
    # What each line counts, as an explorer drill on top of the item's own: the Focus screen opens them.
    p['evidence_open'] = [[drill for _, drill in x] for x in items]
    return p.drop(columns=['tag_rates'], errors='ignore')[COLUMNS]


def _n(k: int, noun: str) -> str:
    return f'{k:,} {noun}{"s" if k != 1 else ""}'


# One site or assignment group holding this many of an item's tickets, this share of them and this many times its
# share of all Mac tickets points at something local (a site's network, a team's habit) rather than the fleet.
CONCENTRATION_MIN_TICKETS = 10
CONCENTRATION_SHARE = 0.25
CONCENTRATION_LIFT = 2.0
CONCENTRATION_FIELDS = {'Location': 'at one site', 'Assignment Group': 'in one assignment group'}
CONCENTRATION_NOTE = (f'Concentration: one site or assignment group with {CONCENTRATION_MIN_TICKETS} or more of an '
                      f'item\'s tickets, {CONCENTRATION_SHARE:.0%} or more of them and at least '
                      f'{"twice" if CONCENTRATION_LIFT == 2 else f"{CONCENTRATION_LIFT:g} times"} that site\'s or '
                      'group\'s share of all Mac tickets')


def shares(mac: pd.DataFrame) -> dict[str, pd.Series]:
    """Each concentration field's values as shares of all Mac tickets, for concentration()."""
    return {c: mac[c].value_counts(dropna=False) / len(mac) for c in CONCENTRATION_FIELDS if c in mac and len(mac)}


def concentration(t: pd.DataFrame, base: dict[str, pd.Series], of: str = 'all Mac tickets') -> list[str]:
    """Lines naming a site or assignment group that holds far more of t's tickets than of the tickets base
    counts (shares() of them, named by `of`)."""
    return [text for text, _ in concentration_items(t, base, of)]


# The explorer drill key for each concentration field.
CONCENTRATION_DRILLS = {'Location': 'site', 'Assignment Group': 'agroup'}


def concentration_items(t: pd.DataFrame, base: dict[str, pd.Series],
                        of: str = 'all Mac tickets') -> list[tuple[str, dict]]:
    """concentration()'s lines, each with the explorer drill that opens the site's or group's tickets."""
    out = []
    for col, where in CONCENTRATION_FIELDS.items():
        if col not in t or col not in base or t.empty:
            continue
        vc = t.loc[t[col] != '', col].value_counts()
        if vc.empty:
            continue
        v, n = vc.index[0], int(vc.iloc[0])
        share, base_share = n / len(t), float(base[col].get(v, 0.0))
        if n >= CONCENTRATION_MIN_TICKETS and share >= CONCENTRATION_SHARE and base_share and \
                share >= CONCENTRATION_LIFT * base_share:
            out.append((f'Concentrated {where}: {v} has {n:,} of its tickets ({pct(share)}), against '
                        f'{pct(base_share)} of {of}', {CONCENTRATION_DRILLS[col]: v}))
    return out


def loaded_marks(df: pd.DataFrame, marks: dict) -> dict:
    """The right and wrong marks on tickets loaded now with the classification they were judged with. The store
    keeps every month's marks, (number, short description, theme, sub-theme) -> mark."""
    marked = {k: m for k, m in (marks or {}).items()
              if m in ('right', 'wrong') and isinstance(k, tuple) and len(k) == 4}
    if not marked or df.empty:
        return {}
    rows = df.loc[df['Number'].isin({k[0] for k in marked}), ['Number', 'Short description', 'theme', 'subtheme']]
    loaded = set(rows.itertuples(index=False, name=None))
    return {k: m for k, m in marked.items() if k in loaded}


def spot_results(df: pd.DataFrame, marks: dict) -> dict[str, tuple[int, int]]:
    """{theme: (marked right, marked)} from Rule tuning's Spot-check marks, keyed (number, short description,
    theme, sub-theme) as it keeps them. Only loaded tickets that still carry the theme and sub-theme they were
    judged with count: a mark on a ticket the rules have since moved judged other rules."""
    out: dict[str, tuple[int, int]] = {}
    for key, mark in loaded_marks(df, marks).items():
        theme = key[2]
        right, n = out.get(theme, (0, 0))
        out[theme] = (right + (mark == 'right'), n + 1)
    return out


SPOT_NOTE = ('Spot-check: the share marked right of this theme\'s loaded tickets marked on Rule tuning. Only '
             'tickets a keyword rule placed are sampled; marks on tickets the rules have since moved are left out')


def spot_line(theme: str, spot: dict) -> str:
    """'Spot-check of its theme: 18 of 20 marked right (90%)', or '' with no marks on the theme."""
    right, n = (spot or {}).get(theme, (0, 0))
    return f'Spot-check of its theme: {right:,} of {_n(n, "ticket")} marked right ({pct(right / n)})' if n else ''


def evidence(r: dict, t: pd.DataFrame, ra: pd.DataFrame, expected: dict, base: dict) -> list[str]:
    """More evidence for problem r: assets with 2 or more of its tickets (M.repeat_assets), the expected
    tags its notes lack (tags.yaml expected_tags) and a site or group holding most of it (concentration). Each is
    left out when there is nothing to say. t is the problem's tickets, ra repeat_assets and base shares() of all
    Mac tickets."""
    return [text for text, _ in evidence_items(r, t, ra, expected, base)]


def evidence_items(r: dict, t: pd.DataFrame, ra: pd.DataFrame, expected: dict, base: dict) -> list[tuple[str, dict]]:
    """evidence()'s lines, each with the explorer drill keys that open the tickets it counts, on top of the
    item's theme, sub-theme and Mac platform. A line on several missing tags opens those lacking the most missed."""
    out = []
    sub = r['subtheme'] or M.WHOLE_THEME
    hit = ra[(ra['theme'] == r['theme']) & (ra['subtheme'] == sub)]
    if len(hit) and hit.iloc[0]['assets_2plus']:
        w = hit.iloc[0]
        out.append((f'Repeat assets: {_n(int(w["assets_2plus"]), "asset")} had 2 or more of its tickets '
                    f'({_n(int(w["repeat_tickets"]), "ticket")}), {int(w["assets_3plus"]):,} had 3 or more',
                    {'repeat': 2}))
    tags = expected.get(r['theme'])
    if tags:
        gaps = M.expected_gaps(t, {r['theme']: tags})
        missed = [g for g in gaps.to_dict('records') if g['missing']]
        if missed:
            miss = [f'{g["tag"].replace("_", " ")} in {pct(g["missing_share"])}' for g in missed]
            top = max(missed, key=lambda g: g['missing'])['tag']
            out.append(('Notes lack an expected tag: ' + ', '.join(miss) + ' of its tickets', {'lacks': top}))
    return out + concentration_items(t, base)
