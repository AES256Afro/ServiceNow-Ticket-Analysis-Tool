"""Screen 6: searchable, filterable ticket table with full text and scrubbed CSV export."""
from __future__ import annotations

import re
import zlib

import pandas as pd
import streamlit as st

from ... import example_notice as EX
from ... import labels as L
from ...pipeline import metrics as M
from ...pipeline.privacy import IDENTIFIER_COLUMNS, SCRUB_SUMMARY, scrub_frame
from ...pipeline.regex_guard import backtracking_problem
from ...pipeline.run import tag_evidence
from .. import state
from ...export import common as C

BASIS_HELP = ('Matched by says how the theme was found: a specific Category 3 value, a keyword in the short '
              'description, or a keyword in the description or close notes. No rule matched leaves the ticket '
              'unclassified; mobile and Windows tickets get a fixed theme. Keyword rule is the rule\'s number in '
              'the keyword table on Rule tuning (first match wins).')
# The stored values stay as they were: a filter saved in session state keeps working.
LOW_LABELS = {'any': 'any', 'only low-information': 'only these', 'exclude': 'leave these out'}
# The short description comes second: tenth, it was off screen on a narrow pane.
SHOW = ['Number', 'Short description', 'Created', 'platform', 'theme', 'subtheme', 'mobile_theme', 'theme_basis',
        'theme_rule', 'tags', 'low_info', 'Category 3', 'Location', 'Assignment Group', 'model', 'asset_id',
        'source_file']


def apply_drill(df: pd.DataFrame, drill: dict) -> pd.DataFrame:
    """Narrow df to a drill from another screen.

    Keys: theme, subtheme, platform, asset, number, site (Location), agroup (Assignment Group) (exact match);
    numbers (any of these); rule (the keyword rule, by number in the saved rules, decided the theme); group (a
    theme of that
    theme group); tag (ticket carries it); lacks (ticket does not carry it); week (week start); start and end
    (Created dates, end inclusive); business_days (weekdays only); doc_gap (a documentation gap: no usable close
    note, or lacking a tag its theme expects); repeat (the asset has at least this many of the tickets left by the
    rest). all_loaded is read by _drill_scope and open by render, not here.
    """
    out = df
    if drill.get('numbers'):
        out = out[out['Number'].isin(drill['numbers'])]
    for key, col in (('theme', 'theme'), ('subtheme', 'subtheme'), ('platform', 'platform'), ('asset', 'asset_id'),
                     ('number', 'Number'), ('site', 'Location'), ('agroup', 'Assignment Group')):
        if drill.get(key):
            out = out[out[col] == drill[key]]
    if drill.get('rule'):
        out = out[out['theme_rule'] == int(drill['rule'])]
    if drill.get('group'):
        out = out[out['theme'].isin(state.current_rules().theme_groups.get(drill['group'], []))]
    if drill.get('tag'):
        out = out[C.carries(out, [drill['tag']])]
    if drill.get('lacks'):
        out = out[~C.carries(out, [drill['lacks']])]
    if drill.get('week'):
        out = out[out['week'] == pd.Timestamp(drill['week'])]
    if drill.get('start'):
        out = out[out['Created'] >= pd.Timestamp(drill['start'])]
    if drill.get('end'):
        out = out[out['Created'] < pd.Timestamp(drill['end']) + pd.Timedelta(days=1)]
    if drill.get('business_days'):
        out = out[out['Created'].dt.day_of_week < 5]
    if drill.get('doc_gap'):
        out = out[M.doc_gap_mask(out, state.current_rules().expected_tags)]
    if drill.get('repeat'):
        # Last, so the count is of the tickets every other key leaves, as Theme detail counts them.
        known = out['asset_id'] != ''
        n = out.loc[known].groupby('asset_id')['asset_id'].transform('size')
        out = out.loc[n[n >= drill['repeat']].index]
    return out


OWN_FILTERS = tuple(k for k in state.EXPLORER_KEYS if k != 'ex_table')


def _clear_own_filters() -> None:
    for k in OWN_FILTERS:
        st.session_state.pop(k, None)
        st.session_state.pop(f'{k}_value', None)


def _kept(key: str, default, opts=None) -> dict:
    """Refill a filter from its copy (the second way above state.VIEW_KEYS), so a look at another screen does not
    clear the search; values these tickets do not have are left out of the box, and kept in the copy."""
    v = st.session_state.get(f'{key}_value', default)
    if opts is not None:
        v = [x for x in v if x in opts] if isinstance(default, list) else (v if v in opts else default)
    st.session_state[key] = v
    return {'key': key, 'on_change': state.copy_back, 'args': (f'{key}_value', key)}


# Keys that change how a drill is shown, not which tickets it holds. open: the ticket number to open in the list.
FLAGS = ('all_loaded', 'business_days', 'open')


def _drill_scope(drill: dict) -> tuple[pd.DataFrame, str]:
    """The tickets a drill starts from, and a note on what it sets aside."""
    if drill.get('all_loaded'):
        # The unclassified warning counts every loaded ticket, so its drill skips the window and sidebar filters.
        return state.require_data(), ' All loaded tickets: the window and sidebar filters are not applied.'
    if drill.get('start'):
        # A drill from the release screen targets a window that may lie outside the analysis window.
        note = ' These dates replace the analysis window; sidebar filters apply.'
    else:
        note = ''
    return state.filtered(use_window=not drill.get('start')), note


DRILL_NAMES = {'theme': 'Theme', 'subtheme': 'Sub-theme', 'group': 'Theme group', 'tag': 'Tag', 'platform': 'Platform',
               'asset': 'Asset', 'number': 'Ticket', 'numbers': 'Tickets', 'week': 'Week of', 'lacks': 'Lacks tag',
               'repeat': 'Repeat assets', 'site': 'Site', 'agroup': 'Assignment group',
               'doc_gap': 'Documentation gap', 'rule': 'Keyword rule'}
# A ticket number as ServiceNow writes it (INC0012345, RITM0001234).
NUMBER = re.compile(r'[A-Za-z]+\d+')
# The copyable number list stops here: a longer one is slow to draw on every rerun and too long to paste anywhere.
NUMBERS_SHOWN = 2000


def number_list(q: str) -> list[str] | None:
    """Two or more ticket numbers, as pasted from a list or an email: looked up, not searched as one phrase."""
    tokens = [t for t in re.split(r'[\s,;]+', q.strip()) if t]
    return tokens if len(tokens) > 1 and all(NUMBER.fullmatch(t) for t in tokens) else None


def _go(label) -> None:
    """Open another ticket (Previous, Next) or none. The table is drawn again under a new key, so its highlight
    follows instead of keeping the row the user clicked last."""
    if label is None:
        st.session_state.pop('ex_table_value', None)
    else:
        st.session_state['ex_table_value'] = label
    st.session_state['ex_nav'] = st.session_state.get('ex_nav', 0) + 1


def rule_text(n) -> str:
    """A keyword rule as the explorer names it: its number in the saved rules and the theme it gives. A number
    alone read as a row of the Rule tuning table, which a draft renumbers."""
    saved = state.current_rules().themes.get('keyword_rules') or []
    n = int(n)
    return f'rule {n} ({saved[n - 1].get("theme")})' if 0 < n <= len(saved) else f'rule {n}'


def drill_text(drill: dict) -> str:
    """What a drill narrows to, in words: "Theme: Backup; Tag: self service fix; created 2031-02-11 to
    2031-02-20, weekdays only"."""
    show = {'tag': L.tag_name, 'lacks': L.tag_name, 'platform': lambda v: L.PLATFORMS.get(v, v), 'rule': rule_text,
            'numbers': _numbers_text, 'repeat': lambda v: f'assets with {v} or more of these tickets',
            'doc_gap': lambda v: 'no usable close note, or lacking a tag its theme expects'}
    parts = [f'{DRILL_NAMES.get(k, k)}: {show.get(k, str)(v)}' for k, v in drill.items()
             if k not in FLAGS + ('start', 'end')]
    if drill.get('start'):
        parts.append(f'created {drill["start"]} to {drill.get("end", drill["start"])}'
                     + (', weekdays only' if drill.get('business_days') else ''))
    return '; '.join(parts)


def _numbers_text(numbers: list[str]) -> str:
    # The banner names a few: 40 pasted numbers filled a 320 px box.
    return ', '.join(numbers) if len(numbers) <= 5 else f'{", ".join(numbers[:3])} and {len(numbers) - 3:,} more'


def render():
    st.title('Ticket explorer')
    linked = state.from_address('ticket')
    if linked and not st.session_state.get('drill') and linked in set(state.require_data()['Number']):
        # A link to one ticket: open it among all loaded tickets, as a pasted number is.
        st.session_state['drill'] = {'numbers': [linked], 'all_loaded': True, 'open': linked}
        st.session_state['drill_fresh'] = True
    drill = st.session_state.get('drill') or {}
    fresh = st.session_state.get('drill_fresh', False)
    df, note = _drill_scope(drill)
    if drill:
        shown = drill_text(drill)
        pages = st.session_state.get('pages') or {}
        origin = pages.get(st.session_state.get('drill_from'))
        # A visit through the sidebar later on still applies the drill; it says so, or the narrower ticket count
        # reads as all tickets.
        if st.session_state.pop('drill_fresh', False):
            st.session_state['drill_stale'] = False
        elif st.session_state.get('page_changed'):
            st.session_state['drill_stale'] = True
        here = st.session_state.get('drill_from') == 'explorer'
        if here:
            # Opened from this screen (a pasted list): no "Opened from Ticket explorer" and no link to itself.
            origin = None
        where = origin.title if origin else 'another screen'
        if here:
            st.info('Showing ' + state.md(shown) + '.' + note
                    + (' Clear this filter to see all tickets.' if st.session_state.get('drill_stale') else ''))
        elif st.session_state.get('drill_stale'):
            st.info(f'Still narrowed by an earlier click on {where}. Showing ' + state.md(shown) + '.' + note
                    + ' Clear this filter to see all tickets.')
        else:
            st.info(f'Opened from {where}. Showing ' + state.md(shown) + '.' + note)
        row = st.container(horizontal=True)
        if row.button('Clear this filter', shortcut='Alt+X', key='ex_clear_drill'):
            st.session_state.pop('drill', None)
            st.session_state.pop('drill_stale', None)
            st.rerun()
        if origin:
            row.page_link(origin, label=f'Back to {origin.title}', icon=':material/arrow_back:')
        df = apply_drill(df, drill)

    # Search on a row of its own: four across left each multiselect about 90 px wide on a narrow pane.
    srow = st.container(horizontal=True, vertical_alignment='bottom')
    q = srow.text_input('Search all text (case-insensitive)', **_kept('ex_q', ''))
    # A keyword rule's pattern pasted here shows the tickets it would match before it is applied to the draft.
    as_pattern = srow.checkbox('As a pattern', **_kept('ex_regex', False), width='content',
                               help='Read the search as a regular expression, as keyword rules are written, such as '
                                    r'\bpdf (?:editor|viewer)\b. It searches every text field, work notes '
                                    'included, and ignores case, so it can show more tickets than a keyword rule '
                                    'with this pattern would take; Preview impact and save in Rule tuning shows '
                                    'those.')
    c = st.columns(3)
    opts = sorted(df['theme'].unique(), key=str.casefold)
    themes = c[0].multiselect('Theme', opts, **_kept('ex_theme', [], opts))
    opts = sorted(df['subtheme'].unique(), key=str.casefold)
    subs = c[1].multiselect('Sub-theme', opts, **_kept('ex_sub', [], opts))
    opts = sorted(df['theme_basis'].unique())
    basis = c[2].multiselect('Matched by', opts, format_func=L.basis, **_kept('ex_basis', [], opts))
    c2 = st.columns(3)
    opts = sorted(state.tags_in(df))
    tags = c2[0].multiselect('Tag', opts, format_func=L.tag_name, **_kept('ex_tag', [], opts))
    low = c2[1].selectbox('No usable close note', list(LOW_LABELS), format_func=LOW_LABELS.get,
                          **_kept('ex_low', 'any', list(LOW_LABELS)))
    opts = sorted(int(n) for n in df['theme_rule'].unique() if n)
    by_rule = c2[2].multiselect('Keyword rule', opts, format_func=rule_text,
                                help='The keyword rule that decided the theme, numbered as in the saved rules '
                                     '(Rule tuning, Keyword rules).', **_kept('ex_rule', [], opts))
    if themes:
        df = df[df['theme'].isin(themes)]
    if subs:
        df = df[df['subtheme'].isin(subs)]
    if basis:
        df = df[df['theme_basis'].isin(basis)]
    if tags:
        df = df[C.carries(df, tags)]
    if low != 'any':
        df = df[df['low_info'] == (low == 'only low-information')]
    if by_rule:
        df = df[df['theme_rule'].isin(by_rule)]
    numbers = number_list(q) if q else None
    not_found = []
    if numbers:
        want = {n.upper() for n in numbers}
        df = df[df['Number'].str.upper().isin(want)]
        not_found = sorted(want - set(df['Number'].str.upper()))
    elif q:
        hay = (df['Number'] + ' ' + df['Short description'] + ' ' + df['Description'] + ' ' + df['Close notes']
               + ' ' + df['Work notes'] + ' ' + df['Additional comments'])
        if not as_pattern:
            df = df[hay.str.contains(q, case=False, regex=False)]
        else:
            # Python's re, as the keyword rules are matched: pandas' string columns use RE2, which refuses the
            # lookbehinds the shipped rules use.
            try:
                rx = re.compile(q, re.IGNORECASE)
            except re.error as e:
                st.error(f'The search is not a valid pattern: {e}. Untick "As a pattern" to search for the text as '
                         'typed.')
                rx = None
            if rx is not None and (slow := backtracking_problem(q, re.IGNORECASE)):
                st.error(f'The search pattern is not run: {slow}.')
                rx = None
            df = df[[bool(rx and rx.search(x)) for x in hay]]
    df = df.sort_values('Created', ascending=False)

    head = st.container(horizontal=True, horizontal_alignment='distribute', vertical_alignment='center')
    head.write(f'**{len(df):,}** ticket{"s" if len(df) != 1 else ""}. Select a row to read its full text above '
               'the table.')
    head.button('Clear explorer filters', on_click=_clear_own_filters,
              disabled=all(st.session_state.get(k) in (None, '', [], 'any', False) for k in OWN_FILTERS))
    if numbers:
        # A pasted list often names tickets outside the window: say which are loaded elsewhere and open them.
        everywhere = state.require_data()['Number'].str.upper()
        elsewhere = [n for n in not_found if n in set(everywhere)]
        absent = [n for n in not_found if n not in elsewhere]
        text = (f'{len(set(n.upper() for n in numbers)) - len(not_found)} of {len(set(n.upper() for n in numbers))} '
                'ticket numbers found'
                + (f'; loaded but not in this list (window, filters, or the filter from another screen): '
                   f'{state.md(", ".join(elsewhere))}'
                   if elsewhere else '')
                + (f'; not in the loaded files: {state.md(", ".join(absent))}' if absent else '') + '.')
        if not elsewhere:
            st.caption(text)
        else:
            want = {n.upper() for n in numbers}
            loaded = [n for n in state.require_data()['Number'] if n.upper() in want]
            if state.line_with_open(text, 'ex_numbers_all', 'Opens every pasted number the loaded files hold, '
                                    'whatever the window and filters.', caption=True,
                                    label=f'Open all {len(loaded):,} tickets'):
                state.drill(numbers=loaded, all_loaded=True)
    with st.expander(f'Ticket numbers ({len(df):,}), to copy'):
        listed = [n for n in df['Number'].head(NUMBERS_SHOWN) if n]
        st.caption('Newest first. The copy button is at the top right of the box. Paste the list into the search '
                   'above to find these tickets again'
                   + (f'. Only the first {NUMBERS_SHOWN:,} are listed; narrow the filters for the rest.'
                      if len(df) > NUMBERS_SHOWN else '.'))
        # A fixed height that scrolls: 2,000 numbers drawn in full pushed the open ticket and the table 15,000 px
        # down. The copy button still copies all of them.
        st.code(', '.join(listed) or '(none)', language=None, wrap_lines=True, height=160)
    st.caption(BASIS_HELP)
    view = df[SHOW].copy()
    view['tags'] = view['tags'].map(lambda ts: ', '.join(map(L.tag_name, ts)))
    view['theme_basis'] = view['theme_basis'].map(L.basis)
    view['platform'] = view['platform'].map(lambda v: L.PLATFORMS.get(v, v))
    # 0 is "no keyword rule decided it" (a Category 3 value, nothing matched, or the platform's theme).
    view['theme_rule'] = view['theme_rule'].where(view['theme_rule'] > 0).astype('Int64')
    # The selected ticket is drawn above the table: below it, it opened off screen on a laptop and a selection
    # seemed to do nothing.
    detail = st.container()
    # The open ticket is kept by its row label (blank numbers are not unique), so a look at another screen keeps
    # it and a filter change never shows whichever ticket now sits at the old row position. The table key
    # follows the filters and Previous/Next, so its own selection never carries an old position over.
    if fresh and drill.get('number') and len(df) == 1:
        # A click on one ticket elsewhere means to read it.
        st.session_state['ex_table_value'] = df.index[0]
    elif fresh and drill.get('open'):
        # An evidence row: its tag's tickets, with the one whose snippet was clicked open.
        hit = df.index[df['Number'] == drill['open']]
        if len(hit):
            st.session_state['ex_table_value'] = hit[0]
    pick = st.session_state.get('ex_table_value')
    pos = df.index.get_loc(pick) if pick in df.index else None
    sig = repr((drill, q, themes, subs, basis, tags, low, state.filter_values(), st.session_state.get('window')))
    key = f'ex_table_{zlib.crc32(sig.encode())}_{st.session_state.get("ex_nav", 0)}'
    st.session_state['_ex_key'] = key
    ev = st.dataframe(view, hide_index=True, width='stretch', height=420, on_select='rerun',
                      selection_mode='single-row', key=key,
                      selection_default={'selection': {'rows': [pos]}} if pos is not None else None,
                      column_config=state.column_config(view, pinned=('Number',)))
    rows = [i for i in (ev.selection.rows if ev and ev.selection else []) if i < len(df)]
    if rows and rows[0] != pos:
        pos = rows[0]
        pick = st.session_state['ex_table_value'] = df.index[pos]
    elif not rows and pos is not None and st.session_state.get('_ex_seen') == (key, [pos]):
        # The open row was clicked again, which clears a selection: close the ticket.
        st.session_state.pop('ex_table_value', None)
        pos = None
    st.session_state['_ex_seen'] = (key, rows if pos is not None else [])
    state.to_address('ticket', df.iloc[pos]['Number'] if pos is not None else None)
    with detail:
        if pos is not None:
            _ticket(df.iloc[pos], df.index, pos)
        elif pick is not None and pick in state.require_data().index:
            st.caption(f'{state.md(state.require_data().at[pick, "Number"] or "The ticket")} you had open is not '
                       'in this list.')

    st.divider()
    st.subheader('Export these tickets')
    scrub_on = st.checkbox('Scrub personal data in the CSV export', value=True,
                           help=f'Replaces {SCRUB_SUMMARY} with placeholders. Asset IDs are kept. Names in free '
                                'text are not caught.')
    if not scrub_on:
        st.warning('The CSV will contain names, emails, phone numbers and ticket numbers. Keep it on this machine.')
    # Named like the Export screen's files: the rules, the dates the rows come from, then what narrowed them.
    slug = C.filter_slug({**{k: v if isinstance(v, list) else [v] for k, v in drill.items()
                             if k not in FLAGS + ('start', 'end')}, **state.filter_values(),
                          **{k: st.session_state.get(k) or [] for k in ('ex_theme', 'ex_sub', 'ex_tag')}})
    s, e = _dates(drill)
    stamp = f'{state.current_rules().version}_{s}_{e}' + (f'_{slug}' if slug else '')
    on = state.example_rules()
    # Built on click: the scrubbed CSV of every filtered row took most of each rerun while nobody downloaded it.
    st.download_button('Download filtered rows as CSV', lambda: state.csv_bytes(_csv_rows(df, scrub_on), on),
                       EX.file_name(f'ticket_rows_{stamp}{"" if scrub_on else "_UNSCRUBBED"}.csv', on), 'text/csv')


def _dates(drill: dict) -> tuple:
    """The first and last day the rows can come from: the drill's dates, all loaded data, or the window."""
    if drill.get('start'):
        return drill['start'], drill.get('end', drill['start'])
    full = state.require_data()
    if drill.get('all_loaded') or not st.session_state.get('window'):
        return full['Created'].min().date(), full['Created'].max().date()
    return st.session_state['window']


def _basis(r) -> str:
    """How the theme was matched, with the keyword rule's number when one decided it."""
    return L.basis(r['theme_basis']) + (f', keyword rule {r["theme_rule"]}' if r.get('theme_rule') else '')


def _ticket(r, labels: pd.Index, pos: int) -> None:
    # Above the buttons: beside them it wrapped under Previous at 800 px.
    st.caption(f'Ticket {pos + 1:,} of {len(labels):,}, newest first.')
    nav = st.container(horizontal=True, vertical_alignment='center')
    # Alt and an arrow: a plain key would fire while typing in the search box.
    nav.button('Previous', icon=':material/arrow_upward:', on_click=_go, args=(labels[pos - 1] if pos else None,),
               disabled=pos == 0, shortcut='Alt+Up', key='ex_prev')
    nav.button('Next', icon=':material/arrow_downward:', disabled=pos >= len(labels) - 1, shortcut='Alt+Down',
               on_click=_go, args=(labels[pos + 1] if pos < len(labels) - 1 else None,), key='ex_next')
    nav.button('Close', icon=':material/close:', on_click=_go, args=(None,), key='ex_close')
    st.subheader(state.md(f'{r["Number"]}: {r["Short description"]}'))
    meta = [str(r['Created']), r['Location'], r['Assignment Group'], r['Asset'],
            r['State'] + (f' ({r["State reason"]})' if r['State reason'] else ''), f'source {r["source_file"]}']
    st.caption(state.md(' · '.join(meta)))
    st.write(f'**Platform** {L.PLATFORMS.get(r["platform"], r["platform"])} · **Theme** {state.md(r["theme"])} ({_basis(r)}) · '
             f'**Sub-theme** {state.md(r["subtheme"])} · **Tags** '
             f'{state.md(", ".join(map(L.tag_name, r["tags"]))) or "none"}'
             + (' · **no usable close note**' if r['low_info'] else ''))
    ev = tag_evidence(r.to_frame().T, state.current_rules())[0] if r['tags'] else {}
    if ev:
        lines = [f'- **{state.md(L.tag_name(k))}**: {state.md(v)}' for k, v in ev.items()]
        st.markdown('**Tag evidence**\n' + '\n'.join(lines))
    for col in ('Description', 'Close notes', 'Work notes', 'Additional comments'):
        with st.expander(col, expanded=col in ('Description', 'Close notes')):
            st.text(r[col] or '(empty)')
    with st.expander('Notes after template cleaning'):
        st.caption('The tag rules read: ' + ', '.join(state.current_rules().tag_fields)
                   + '. Template lines are removed first from the fields the rules list for cleaning.')
        st.text(f"Work notes:\n{r['clean_work_notes'] or '(empty)'}\n\n"
                f"Additional comments:\n{r['clean_comments'] or '(empty)'}")
    st.divider()


FULL_COLUMNS = SHOW + ['Description', 'Close notes', 'clean_work_notes', 'clean_comments']


def _csv_rows(df: pd.DataFrame, scrub_on: bool) -> pd.DataFrame:
    out = df[FULL_COLUMNS].copy()
    out['tags'] = out['tags'].map(';'.join)
    return scrub_frame(out, keep=IDENTIFIER_COLUMNS) if scrub_on else out
