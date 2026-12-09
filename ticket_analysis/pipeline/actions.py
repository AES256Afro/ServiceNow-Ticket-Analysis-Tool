"""Actions taken on Focus items, and whether their tickets fell once each went live.

The log is local/actions.yaml (git ignores local/): a list of entries with a title, the theme (and optionally the
sub-theme and tag) the action targets, the day it went live, a status, an owner and a note. Titles, owners and
notes are written by people and printed in the exports, so a text the export privacy check would refuse is
refused when it is logged.

The effect compares the target's tickets per day after go-live with the days before it, scaled by how the other
Mac tickets moved over the same days, so a quiet holiday month does not read as a fix that worked.
"""
from __future__ import annotations

import datetime as dt
import math
import os
import tempfile
from pathlib import Path

import pandas as pd
import yaml

from .. import PROJECT_DIR
from ..labels import tag_name

ACTIONS_FILE = Path(os.environ.get('TICKET_ANALYSIS_ACTIONS') or PROJECT_DIR / 'local' / 'actions.yaml')
STATUSES = ('planned', 'in progress', 'done', 'dropped')
TEXT_FIELDS = ('title', 'owner', 'note')
# Days right after go-live are left out: tickets already open, and Macs that have not picked the change up yet.
SETTLE_DAYS = 5
# The rate before go-live comes from up to this many loaded days; after go-live, up to as many are counted.
BEFORE_DAYS = AFTER_DAYS = 56
# Fewer days than this after settling and the count is mostly chance.
MIN_DAYS = 14
# A difference beyond this many standard deviations of a Poisson count is more than chance explains.
SIGMAS = 3


METHOD = (f'An action is measured once its status is done: its tickets per day from {SETTLE_DAYS} days after go-live, '
          f'over up to {AFTER_DAYS} loaded days, against the {BEFORE_DAYS} days before, scaled by how the other Mac '
          'tickets moved over the same days. A difference within three standard deviations of the expected count is '
          'reported as no clear change. It shows what followed the action, not that the action caused it.')


class ActionError(ValueError):
    pass


def read() -> list[dict]:
    """The logged actions; an unreadable file raises ActionError, a missing one is an empty log."""
    try:
        text = ACTIONS_FILE.read_text(encoding='utf-8')
    except FileNotFoundError:
        return []
    except OSError as e:
        raise ActionError(f'{ACTIONS_FILE} cannot be read ({e})') from None
    try:
        got = yaml.safe_load(text) or []
    except yaml.YAMLError as e:
        raise ActionError(f'{ACTIONS_FILE} is not valid YAML ({e}); fix or move it') from None
    if not isinstance(got, list) or not all(isinstance(a, dict) for a in got):
        raise ActionError(f'{ACTIONS_FILE} is not a list of actions; fix or move it')
    return [normal(a) for a in got]


def normal(a: dict) -> dict:
    """An entry with every field present: text fields as text, the date as a date or None."""
    out = {k: '' if a.get(k) is None else str(a.get(k)).strip() for k in ('title', 'theme', 'subtheme', 'tag',
                                                                          'status', 'owner', 'note')}
    d = a.get('date')
    if isinstance(d, dt.datetime):
        d = d.date()
    elif isinstance(d, str):
        try:
            d = dt.date.fromisoformat(d.strip())
        except ValueError:
            d = None
    out['date'] = d if isinstance(d, dt.date) else None
    out['id'] = a['id'] if isinstance(a.get('id'), int) else None
    return out


def problems(a: dict) -> list[str]:
    """Why an entry cannot be logged; empty when it can."""
    from .privacy import describe, export_hits
    out = []
    if not a['title']:
        out.append('give the action a title')
    if not a['theme']:
        out.append('name the theme it targets')
    if a['status'] not in STATUSES:
        out.append(f'status must be one of {", ".join(STATUSES)}, got {a["status"]!r}')
    if a['date'] is None:
        out.append('give the day it went live, or is planned to (YYYY-MM-DD)')
    for k in TEXT_FIELDS:
        # The findings report and the workbook print these; the report refuses the whole document over one hit.
        if found := export_hits(' '.join(a[k].split())):
            out.append(f'the {k} would stop the findings report: {describe(found)}')
    return out


def write(actions: list[dict]) -> list[dict]:
    """Check every entry, number new ones and replace the file. Raises ActionError naming the first problem."""
    actions = [normal(a) for a in actions]
    for i, a in enumerate(actions, 1):
        if found := problems(a):
            raise ActionError(f'action {i} ({a["title"] or "untitled"}): ' + '; '.join(found))
    top = max([a['id'] for a in actions if a['id']] or [0])
    for a in actions:
        if not a['id']:
            top += 1
            a['id'] = top
    rows = [{'id': a['id'], 'title': a['title'], 'theme': a['theme'], 'subtheme': a['subtheme'], 'tag': a['tag'],
             'date': a['date'].isoformat(), 'status': a['status'], 'owner': a['owner'], 'note': a['note']}
            for a in actions]
    ACTIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=ACTIONS_FILE.parent, prefix='.actions.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            yaml.safe_dump(rows, fh, sort_keys=False, allow_unicode=True)
        os.replace(tmp, ACTIONS_FILE)
    except OSError as e:
        Path(tmp).unlink(missing_ok=True)
        raise ActionError(f'{ACTIONS_FILE} cannot be written ({e})') from None
    return actions


def add(entry: dict) -> list[dict]:
    return write(read() + [entry])


def set_status(action_id: int, status: str) -> list[dict]:
    """Change one logged action's status, found by its ID, and write the log."""
    got = read()
    if not any(a['id'] == action_id for a in got):
        raise ActionError(f'no logged action has ID {action_id}; it may have been deleted in another session')
    return write([{**a, 'status': status} if a['id'] == action_id else a for a in got])


def target(a: dict) -> str:
    return ' / '.join(x for x in (a['theme'], a['subtheme']) if x) + (f' (tag {tag_name(a["tag"])})' if a['tag'] else '')


def targets(mac: pd.DataFrame, a: dict) -> pd.Series:
    """Mac tickets the action is aimed at."""
    hit = mac['theme'] == a['theme']
    if a['subtheme']:
        hit &= mac['subtheme'] == a['subtheme']
    if a['tag']:
        hit &= mac['tags'].map(lambda ts: a['tag'] in ts).astype(bool)
    return hit


def applies_to(a: dict, r: dict) -> bool:
    """The action concerns a Focus item: same theme, and its sub-theme when both name one."""
    return a['theme'] == r['theme'] and (not a['subtheme'] or not r['subtheme'] or a['subtheme'] == r['subtheme'])


def _covered(days: list[dt.date], ranges) -> list[dt.date]:
    return [d for d in days if any(lo <= d <= hi for lo, hi in ranges)]


def effect(mac_all: pd.DataFrame, a: dict, ranges) -> dict:
    """The action's measured effect on all loaded Mac tickets (sidebar filters applied, no window).

    Keys: verdict ('not measured', 'too early', 'no data', 'fewer', 'more' or 'no clear change'), text (one
    sentence for a reader), and for a measured action expected, observed, change and the days counted.
    """
    if a['status'] != 'done' or a['date'] is None:
        return {'verdict': 'not measured', 'text': 'Not measured: the effect is measured once the status is done.'}
    live = a['date']
    before = _covered([live - dt.timedelta(days=i) for i in range(BEFORE_DAYS, 0, -1)], ranges)
    first = live + dt.timedelta(days=SETTLE_DAYS)
    after = _covered([first + dt.timedelta(days=i) for i in range(AFTER_DAYS)], ranges)
    if len(before) < MIN_DAYS:
        return {'verdict': 'no data', 'text': f'Not measured: the loaded files hold {len(before)} of the '
                                              f'{BEFORE_DAYS} days before {live}; {MIN_DAYS} are needed.'}
    if len(after) < MIN_DAYS:
        return {'verdict': 'too early', 'text': f'Too early: {len(after)} loaded days from {first} ({SETTLE_DAYS} '
                                                f'days after go-live); {MIN_DAYS} are needed.'}
    day = mac_all['Created'].dt.date
    hit = targets(mac_all, a)
    t_before, t_after = int((hit & day.isin(before)).sum()), int((hit & day.isin(after)).sum())
    o_before, o_after = int((~hit & day.isin(before)).sum()), int((~hit & day.isin(after)).sum())
    # Other Mac tickets per day after against before: 1 when they did not move, below 1 in a quiet period.
    trend = (o_after / len(after)) / (o_before / len(before)) if o_before else 1.0
    expected = t_before / len(before) * len(after) * trend
    out = {'expected': round(expected, 1), 'observed': t_after, 'days_before': len(before),
           'days_after': len(after), 'change': round(t_after / expected - 1, 3) if expected else None}
    span = f'{t_after:,} tickets in {len(after)} days from {first}, against {expected:,.0f} expected'
    if expected < 1:
        return {**out, 'verdict': 'no data', 'text': f'Not measured: {t_before} tickets in the {len(before)} days '
                                                     'before go-live, too few to compare.'}
    pct = abs(out['change'])
    if abs(t_after - expected) <= SIGMAS * math.sqrt(expected):
        return {**out, 'verdict': 'no clear change',
                'text': f'No clear change: {span} ({pct:.0%} {"fewer" if t_after < expected else "more"}, within '
                        'what chance explains).'}
    kind = 'fewer' if t_after < expected else 'more'
    return {**out, 'verdict': kind, 'text': f'{pct:.0%} {kind} than expected: {span}, more than chance explains.'}


def coverage_note(mac: pd.DataFrame, actions: list[dict]) -> str:
    """How many Mac tickets in the window the logged actions (other than dropped ones) are aimed at."""
    live = [a for a in actions if a['status'] != 'dropped']
    if not live or mac.empty:
        return ''
    hit = pd.Series(False, index=mac.index)
    for a in live:
        hit |= targets(mac, a)
    n = int(hit.sum())
    return (f'Logged actions other than dropped ones ({len(live)}) target {n:,} of the {len(mac):,} Mac tickets in '
            f'the window ({n / len(mac):.0%}), each ticket counted once.')


def table(mac_all: pd.DataFrame, actions: list[dict], ranges, owner: bool = True) -> pd.DataFrame:
    """One row per action with its measured effect, for the exports and the screen."""
    rows = []
    for i, a in enumerate(actions, 1):
        e = effect(mac_all, a, ranges)
        # An entry not yet written has no ID; its place in the list stands in.
        rows.append({'id': a['id'] or i, 'action': a['title'], 'target': target(a), 'status': a['status'],
                     **({'owner': a['owner']} if owner else {}), 'live': a['date'].isoformat() if a['date'] else '',
                     'effect': e['text']})
    cols = ['id', 'action', 'target', 'status'] + (['owner'] if owner else []) + ['live', 'effect']
    return pd.DataFrame(rows, columns=cols)
