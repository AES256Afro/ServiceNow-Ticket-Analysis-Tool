"""Screen 6: searchable, filterable ticket table with full text and scrubbed CSV export."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ... import example_notice as EX
from ... import labels as L
from ...pipeline.privacy import IDENTIFIER_COLUMNS, SCRUB_SUMMARY, scrub_frame
from .. import state
from .export import filter_slug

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

    Keys: theme, subtheme, platform, asset, number (exact match); group (a theme of that theme group); tag (ticket
    carries it); week (week start); start and end (Created dates, end inclusive); business_days (weekdays only).
    all_loaded is read by _drill_scope, not here.
    """
    out = df
    for key, col in (('theme', 'theme'), ('subtheme', 'subtheme'), ('platform', 'platform'), ('asset', 'asset_id'),
                     ('number', 'Number')):
        if drill.get(key):
            out = out[out[col] == drill[key]]
    if drill.get('group'):
        out = out[out['theme'].isin(state.current_rules().theme_groups.get(drill['group'], []))]
    if drill.get('tag'):
        out = out[state.carries(out, [drill['tag']])]
    if drill.get('week'):
        out = out[out['week'] == pd.Timestamp(drill['week'])]
    if drill.get('start'):
        out = out[out['Created'] >= pd.Timestamp(drill['start'])]
    if drill.get('end'):
        out = out[out['Created'] < pd.Timestamp(drill['end']) + pd.Timedelta(days=1)]
    if drill.get('business_days'):
        out = out[out['Created'].dt.day_of_week < 5]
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


FLAGS = ('all_loaded', 'business_days')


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
               'asset': 'Asset', 'number': 'Ticket', 'week': 'Week of'}


def drill_text(drill: dict) -> str:
    """What a drill narrows to, in words: "Theme: Backup; Tag: self service fix; created 2031-02-11 to
    2031-02-20, weekdays only"."""
    show = {'tag': L.tag_name, 'platform': lambda v: L.PLATFORMS.get(v, v)}
    parts = [f'{DRILL_NAMES.get(k, k)}: {show.get(k, str)(v)}' for k, v in drill.items()
             if k not in FLAGS + ('start', 'end')]
    if drill.get('start'):
        parts.append(f'created {drill["start"]} to {drill.get("end", drill["start"])}'
                     + (', weekdays only' if drill.get('business_days') else ''))
    return '; '.join(parts)


def render():
    st.title('Ticket explorer')
    drill = st.session_state.get('drill') or {}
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
        where = origin.title if origin else 'another screen'
        if st.session_state.get('drill_stale'):
            st.info(f'Still narrowed by an earlier click on {where}. Showing ' + state.md(shown) + '.' + note
                    + ' Clear this filter to see all tickets.')
        else:
            st.info(f'Opened from {where}. Showing ' + state.md(shown) + '.' + note)
        row = st.container(horizontal=True)
        if row.button('Clear this filter'):
            st.session_state.pop('drill', None)
            st.session_state.pop('drill_stale', None)
            st.rerun()
        if origin:
            row.page_link(origin, label=f'Back to {origin.title}', icon=':material/arrow_back:')
        df = apply_drill(df, drill)

    # Search on a row of its own: four across left each multiselect about 90 px wide on a narrow pane.
    q = st.text_input('Search all text (case-insensitive)', **_kept('ex_q', ''))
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
    if themes:
        df = df[df['theme'].isin(themes)]
    if subs:
        df = df[df['subtheme'].isin(subs)]
    if basis:
        df = df[df['theme_basis'].isin(basis)]
    if tags:
        df = df[state.carries(df, tags)]
    if low != 'any':
        df = df[df['low_info'] == (low == 'only low-information')]
    if q:
        hay = (df['Number'] + ' ' + df['Short description'] + ' ' + df['Description'] + ' ' + df['Close notes']
               + ' ' + df['Work notes'] + ' ' + df['Additional comments'])
        df = df[hay.str.contains(q, case=False, regex=False)]
    df = df.sort_values('Created', ascending=False)

    head = st.container(horizontal=True, horizontal_alignment='distribute', vertical_alignment='center')
    head.write(f'**{len(df):,}** tickets. Select a row to read its full text above the table.')
    head.button('Clear explorer filters', on_click=_clear_own_filters,
              disabled=all(st.session_state.get(k) in (None, '', [], 'any') for k in OWN_FILTERS))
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
    ev = st.dataframe(view, hide_index=True, width='stretch', height=420, on_select='rerun',
                      selection_mode='single-row', key='ex_table',
                      column_config=state.column_config(view, pinned=('Number',)))

    rows = ev.selection.rows if ev and ev.selection else []
    # The selection survives a filter change, so its row number can point past the new table.
    rows = [i for i in rows if i < len(df)]
    if rows:
        with detail:
            _ticket(df.iloc[rows[0]])

    st.divider()
    st.subheader('Export these tickets')
    scrub_on = st.checkbox('Scrub personal data in the CSV export', value=True,
                           help=f'Replaces {SCRUB_SUMMARY} with placeholders. Asset IDs are kept. Names in free '
                                'text are not caught.')
    if not scrub_on:
        st.warning('The CSV will contain names, emails, phone numbers and ticket numbers. Keep it on this machine.')
    # What narrowed the rows goes in the name: two downloads from one sitting would otherwise differ only by minute.
    slug = filter_slug({**{k: [v] for k, v in drill.items() if k not in FLAGS}, **state.filter_values(),
                        **{k: st.session_state.get(k) or [] for k in ('ex_theme', 'ex_sub', 'ex_tag')}})
    stamp = f'{state.current_rules().version}_{pd.Timestamp.now():%Y%m%d-%H%M}' + (f'_{slug}' if slug else '')
    on = state.example_rules()
    # Built on click: the scrubbed CSV of every filtered row took most of each rerun while nobody downloaded it.
    st.download_button('Download filtered rows as CSV', lambda: state.csv_bytes(_csv_rows(df, scrub_on), on),
                       EX.file_name(f'tickets_{stamp}{"" if scrub_on else "_UNSCRUBBED"}.csv', on), 'text/csv')


def _basis(r) -> str:
    """How the theme was matched, with the keyword rule's number when one decided it."""
    return L.basis(r['theme_basis']) + (f', keyword rule {r["theme_rule"]}' if r.get('theme_rule') else '')


def _ticket(r) -> None:
    st.subheader(state.md(f'{r["Number"]}: {r["Short description"]}'))
    meta = [str(r['Created']), r['Location'], r['Assignment Group'], r['Asset'],
            r['State'] + (f' ({r["State reason"]})' if r['State reason'] else ''), f'source {r["source_file"]}']
    st.caption(state.md(' · '.join(meta)))
    st.write(f'**Platform** {L.PLATFORMS.get(r["platform"], r["platform"])} · **Theme** {state.md(r["theme"])} ({_basis(r)}) · '
             f'**Sub-theme** {state.md(r["subtheme"])} · **Tags** '
             f'{state.md(", ".join(map(L.tag_name, r["tags"]))) or "none"}'
             + (' · **no usable close note**' if r['low_info'] else ''))
    if r['tag_evidence']:
        lines = [f'- **{state.md(L.tag_name(k))}**: {state.md(v)}' for k, v in r['tag_evidence'].items()]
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
