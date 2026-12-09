"""Screen 3: one theme in depth."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ... import labels as L
from ...pipeline import metrics as M
from ...pipeline.privacy import scrub
from .. import charts, state


def open_theme(theme: str, subtheme: str | None = None) -> None:
    """Open this screen at a theme. Not through state.drill: the explorer applies any stored drill on its next
    visit, and this one is not meant for it. The screen names the sub-theme and links back to where it came from."""
    st.session_state['td_theme_value'] = theme
    st.session_state['td_from'] = (st.session_state.get('page'), theme, subtheme)
    # An earlier drill not yet seen here would otherwise replace the theme asked for.
    st.session_state['td_drill_seen'] = st.session_state.get('drill_seq', 0)
    st.switch_page(st.session_state['pages']['theme'])


def render():
    st.title('Theme detail')
    df = state.filtered()
    themes = df['theme'].value_counts().index.tolist()
    if not themes:
        state.no_match()
        st.stop()
    # Keyed and refilled from td_theme_value (see state.VIEW_KEYS), so a drill here can move it.
    drilled = (st.session_state.get('drill') or {}).get('theme')
    seq = st.session_state.get('drill_seq', 0)
    if drilled and seq != st.session_state.get('td_drill_seen'):
        st.session_state['td_drill_seen'] = seq
        st.session_state['td_theme_value'] = drilled
    want = st.session_state.get('td_theme_value')
    st.session_state['td_theme'] = want if want in themes else themes[0]
    theme = st.selectbox('Theme', themes, key='td_theme', on_change=state.copy_back,
                         args=('td_theme_value', 'td_theme'))
    came = st.session_state.get('td_from')
    origin = (st.session_state.get('pages') or {}).get(came[0]) if came and came[1] == theme else None
    if origin:
        row = st.container(horizontal=True, vertical_alignment='center')
        if came[2]:
            sub_n = int(((df['theme'] == theme) & (df['subtheme'] == came[2])).sum())
            row.caption(f'Opened from {origin.title} for the sub-theme {state.md(came[2])} ({sub_n:,} tickets here); '
                        'its bar is in Sub-themes below.')
        row.page_link(origin, label=f'Back to {origin.title}', icon=':material/arrow_back:')
    t = df[df['theme'] == theme]
    row = M.theme_table(t).iloc[0]
    # Two rows of two, the share under the ticket count: in five columns "Repeats (30 days before)" was cut on a
    # 1280 px laptop, and in thirds "Share of Mac tickets" was cut at 800 px.
    c = st.columns(2) + st.columns(2)
    # A Mac theme's share is of Mac tickets, as on Focus and Overview, so the two screens give the same figure.
    mac = (t['platform'] == 'macOS').all()
    base = df[df['platform'] == 'macOS'] if mac else df
    c[0].metric('Tickets', f'{len(t):,}', f'{len(t) / len(base):.1%} of {"Mac" if mac else "all"} tickets',
                delta_color='off', delta_arrow='off',
                help=('Share of the Mac tickets' if mac else 'Share of all tickets') + ' that match the filters.')
    c[1].metric('Escalated', f'{row["escalation_rate"]:.1%}', help=state.ESCALATED_HELP)
    c[2].metric('Repeats (30 days before)', f'{row["repeat_share"]:.1%}', help=state.REPEAT_HELP)
    low = int(t['low_info'].sum())
    # A share, as the other measures in this row: a count beside four percentages read as one more percentage.
    c[3].metric('No usable close note', f'{low / len(t):.1%}',
                help=f'{low:,} of the {len(t):,} tickets: their close notes say nothing ("Resolved.") and they carry '
                     'no tag. Their cause is not guessed.')
    if st.button(f'Open all {len(t):,} tickets in the explorer'):
        state.drill(theme=theme)

    # One under the other: in half columns both charts cut their names at an 800 px pane.
    st.subheader('Sub-themes')
    st.caption('Click a bar to open its tickets.')
    sub = t['subtheme'].value_counts().rename_axis('subtheme').rename('tickets').reset_index()
    state.drill_bars(charts.hbar(sub, 'subtheme', 'tickets'), 'td_sub', 'subtheme', theme=theme)
    with st.expander('Sub-theme table'):
        state.drill_table(sub, 'td_sub_tbl', 'subtheme', pinned=('subtheme',), theme=theme)
    st.subheader('Tag rates')
    st.caption('Share of the theme\'s tickets carrying each tag. Click a bar to open its tickets.')
    tr = M.tag_rates(t, 'theme').drop(columns='theme')
    if tr.empty:
        st.info('No tags in this theme.')
    else:
        # One decimal, as the table under it: at whole percents 6% and 5.7% read as equal bars.
        state.drill_bars(charts.hbar(tr, 'tag', 'rate', '', '{:.1%}', show=L.tag_name), 'td_tag', 'tag',
                         theme=theme)
        with st.expander('Tag table'):
            state.drill_table(tr, 'td_tag_tbl', 'tag', pinned=('tag',), show={'tag': L.tag_name}, theme=theme)

    st.subheader('Trend')
    # Seeded from a copy (see state.VIEW_KEYS), so a drill to the explorer and back keeps the interval.
    intervals = ['week', 'month']
    freq = st.radio('Interval', intervals, horizontal=True, key='td_freq',
                    index=intervals.index(st.session_state.get('td_freq_value', 'week')))
    st.session_state['td_freq_value'] = freq
    start, end = st.session_state['window']
    tr2 = M.trend(t, freq, start=start, end=end, ranges=state.coverage())
    st.plotly_chart(charts.trend(tr2, freq), width='stretch')

    k1, k2 = st.columns(2, gap='large')
    with k1:
        st.subheader('Knowledge articles cited')
        kb = M.kb_table(t)
        if kb.empty:
            st.info('No knowledge article (KB number) is cited in the notes of this theme\'s tickets.')
        else:
            state.table(kb)
    with k2:
        st.subheader('How tickets were matched')
        state.table(t['theme_basis'].map(L.basis).value_counts().rename_axis('basis').rename('tickets')
                    .reset_index())

    st.subheader('Evidence snippets')
    st.caption('Text around each tag match, personal data scrubbed. Up to 5 per tag.')
    rows = []
    for num, ev in zip(t['Number'], t['tag_evidence']):
        for tag, snip in ev.items():
            rows.append({'tag': tag, 'ticket': num, 'snippet': snip})
    if rows:
        # Scrubbed after the cut to five per tag: a large theme has thousands of snippets and shows a few dozen.
        evd = pd.DataFrame(rows).groupby('tag').head(5).sort_values('tag')
        evd['snippet'] = evd['snippet'].map(scrub)
        evd['tag'] = evd['tag'].map(L.tag_name)
        # Equal widths cut every snippet while the tag and ticket columns stood half empty.
        state.drill_table(evd, 'td_ev_tbl', 'number', column='ticket',
                          column_config={'tag': st.column_config.TextColumn('Tag', width='small'),
                                         'ticket': st.column_config.TextColumn('Ticket', width='small'),
                                         'snippet': st.column_config.TextColumn('Snippet', width='large')})
    else:
        st.info('No evidence: no tags matched in this theme.')
