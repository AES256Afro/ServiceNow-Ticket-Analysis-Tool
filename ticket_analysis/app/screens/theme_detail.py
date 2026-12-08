"""Screen 3: one theme in depth."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ...pipeline import metrics as M
from ...pipeline.privacy import scrub
from .. import charts, state


def _keep_theme():
    st.session_state['td_theme_value'] = st.session_state['td_theme']


def render():
    st.title('Theme detail')
    df = state.filtered()
    themes = df['theme'].value_counts().index.tolist()
    if not themes:
        state.no_match()
        st.stop()
    # Options are ordered by count, so a filter change reorders them and Streamlit would rebuild the
    # widget at the first theme. The choice is kept outside the widget and put back on every run.
    drilled = (st.session_state.get('drill') or {}).get('theme')
    seq = st.session_state.get('drill_seq', 0)
    if drilled and seq != st.session_state.get('td_drill_seen'):
        st.session_state['td_drill_seen'] = seq
        st.session_state['td_theme_value'] = drilled
    want = st.session_state.get('td_theme_value')
    st.session_state['td_theme'] = want if want in themes else themes[0]
    theme = st.selectbox('Theme', themes, key='td_theme', on_change=_keep_theme)
    t = df[df['theme'] == theme]
    row = M.theme_table(t).iloc[0]
    c = st.columns(5)
    c[0].metric('Tickets', f'{len(t):,}')
    c[1].metric('Share', f'{len(t) / len(df):.1%}', help='Share of all tickets that match the filters.')
    c[2].metric('Escalated', f'{row["escalation_rate"]:.1%}', help='Tickets with a value in "Time to first escalation".')
    c[3].metric('Repeat 30d', f'{row["repeat_share"]:.1%}', help=state.REPEAT_HELP)
    c[4].metric('Low-info', f'{int(t["low_info"].sum()):,}',
                help='Close notes say nothing and no tag was found; these are not guessed.')
    if st.button(f'Open all {len(t):,} tickets in the explorer'):
        state.drill('explorer', theme=theme)

    left, right = st.columns(2, gap='large')
    with left:
        st.subheader('Sub-themes')
        st.caption('Click a bar to open its tickets.')
        sub = t['subtheme'].value_counts().rename_axis('subtheme').rename('tickets').reset_index()
        ev = st.plotly_chart(charts.hbar(sub, 'subtheme', 'tickets'),
                             on_select='rerun', selection_mode='points', key='td_sub', width='stretch')
        pts = state.selected_points(ev)
        if pts:
            state.drill('explorer', theme=theme, subtheme=state.bar_label(pts[0]))
        with st.expander('Sub-theme table'):
            state.drill_table(sub, 'td_sub_tbl', 'subtheme', theme=theme)
    with right:
        st.subheader('Tag rates')
        st.caption('Share of the theme\'s tickets carrying each tag. Click a bar to open its tickets.')
        tr = M.tag_rates(t, None)
        if tr.empty:
            st.info('No tags in this theme.')
        else:
            ev2 = st.plotly_chart(charts.hbar(tr, 'tag', 'rate', '', '{:.0%}'), on_select='rerun',
                                  selection_mode='points', key='td_tag', width='stretch')
            pts = state.selected_points(ev2)
            if pts:
                state.drill('explorer', theme=theme, tag=state.bar_label(pts[0]))
            with st.expander('Tag table'):
                state.drill_table(tr, 'td_tag_tbl', 'tag', theme=theme)

    st.subheader('Trend')
    # A copy outside the widget, so a drill to the explorer and back keeps the interval.
    intervals = ['week', 'month']
    freq = st.radio('Interval', intervals, horizontal=True, key='td_freq',
                    index=intervals.index(st.session_state.get('td_freq_value', 'week')))
    st.session_state['td_freq_value'] = freq
    tr2 = M.trend(t, freq, start=st.session_state['window'][0], end=st.session_state['window'][1],
                  ranges=state.coverage())
    st.plotly_chart(charts.trend(tr2, freq), width='stretch')

    k1, k2 = st.columns(2)
    with k1:
        st.subheader('Knowledge articles cited')
        state.table(M.kb_table(t))
    with k2:
        st.subheader('Classification basis')
        state.table(t['theme_basis'].value_counts().rename_axis('basis').rename('tickets').reset_index())

    st.subheader('Evidence snippets')
    st.caption('Text around each tag match, personal data scrubbed. Up to 5 per tag.')
    rows = []
    for num, ev in zip(t['Number'], t['tag_evidence']):
        for tag, snip in ev.items():
            rows.append({'tag': tag, 'ticket': num, 'snippet': scrub(snip)})
    if rows:
        evd = pd.DataFrame(rows).groupby('tag').head(5).sort_values('tag')
        state.table(evd)
    else:
        st.info('No evidence: no tags matched in this theme.')
