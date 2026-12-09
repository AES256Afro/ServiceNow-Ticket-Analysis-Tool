"""Screen 5: repeat devices and 30-day follow-up chains."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ...pipeline import metrics as M
from ...pipeline.load import split_asset
from .. import charts, state


def _picked_in_box() -> None:
    # A pick in the box replaces a typed ID, which would otherwise keep deciding the timeline under the new pick.
    state.copy_back('rd_asset_value', 'rd_asset')
    st.session_state['rd_typed_value'] = st.session_state['rd_typed'] = ''


def render():
    st.title('Repeat devices')
    st.caption('The asset ID stands in for the user, because exports have no caller column.')
    df = state.filtered()
    # Choices here are seeded from copies or refilled from them (see state.VIEW_KEYS), so a drill to the explorer
    # and back keeps them.
    choices = ['macOS', 'All']
    platform = st.radio('Platform', choices, horizontal=True, key='rd_plat',
                        index=choices.index(st.session_state.get('rd_plat_value', 'macOS')))
    st.session_state['rd_plat_value'] = platform
    d = df if platform == 'All' else df[df['platform'] == 'macOS']
    if d.empty:
        if platform == 'macOS' and not df.empty:
            state.no_match('Mac tickets', 'Choose All above for other platforms.')
        else:
            state.no_match()
        st.stop()

    dist = M.tickets_per_asset(d)
    n_assets = int(dist['assets'].sum())
    multi = int((dist.loc[dist['tickets_per_asset'] > 1, 'assets']).sum())
    # Figures above the chart: beside it, the chart had a third of an 800 px pane and its ticks turned on their
    # side. Two and one, since in thirds the labels with a help icon were cut.
    c = st.columns(2) + st.columns(2)[:1]
    c[0].metric('Assets with tickets', f'{n_assets:,}')
    c[1].metric('More than one ticket', f'{multi:,}', f'{multi / max(n_assets, 1):.1%} of them',
                delta_color='off', delta_arrow='off')
    c[2].metric('Repeats (30 days before)', f'{d["repeat_30d"].mean():.1%}', help=state.REPEAT_HELP)
    # A long tail of single assets at 15, 22, 30 tickets made the axis unreadable; bucket it.
    bucket = pd.cut(dist['tickets_per_asset'], [0, 1, 2, 3, 4, 5, 9, float('inf')],
                    labels=['1', '2', '3', '4', '5', '6-9', '10+'])
    bd = dist.groupby(bucket, observed=False)['assets'].sum().rename_axis('tickets per asset').reset_index()
    st.caption('Assets by number of tickets.')
    fig = px.bar(bd, x='tickets per asset', y='assets', text='assets')
    fig.update_traces(marker_color=charts.BAR, textposition='outside', cliponaxis=False,
                      hovertemplate='Tickets per asset: %{x}<br>Assets: %{y:,}<extra></extra>')
    fig.update_xaxes(type='category', tickangle=0, title='Tickets per asset')
    fig.update_yaxes(title=None, showticklabels=False, showgrid=False)
    charts.layout(fig, 280)
    st.plotly_chart(fig, width='stretch')
    with st.expander('Exact counts'):
        state.table(dist)

    st.subheader('Top assets')
    top = M.top_assets(d, 50)
    ev = state.table(top, pinned=('asset_id',), on_select='rerun', selection_mode='single-row', key='rd_top')
    rows = ev.selection.rows if ev and ev.selection else []
    row_asset = top.iloc[rows[0]]['asset_id'] if rows and rows[0] < len(top) else None

    # Right under the table whose rows pick the asset: further down, a selection changed nothing in view.
    st.subheader('Ticket timeline for one asset')
    assets = top['asset_id'].tolist()
    # A newly selected table row moves the box once; a row that stays selected does not undo later picks in it.
    if row_asset is not None and row_asset != st.session_state.get('rd_row_asset'):
        st.session_state['rd_asset_value'] = row_asset
        st.session_state['rd_typed_value'] = st.session_state['rd_typed'] = ''
    st.session_state['rd_row_asset'] = row_asset
    asset = None
    if assets:
        want = st.session_state.get('rd_asset_value')
        st.session_state['rd_asset'] = want if want in assets else assets[0]
        asset = st.selectbox('Asset (top assets; select a row above to pick one)', assets, key='rd_asset',
                             on_change=_picked_in_box)
    typed = st.text_input('…or type any asset ID', value=st.session_state.get('rd_typed_value', ''), key='rd_typed',
                          help='Not case-sensitive; a model suffix such as " - Standard Laptop" is ignored.')
    st.session_state['rd_typed_value'] = typed
    if typed.strip():
        # A placeholder such as "unknown" is kept as typed, so it finds no tickets rather than none chosen.
        asset = split_asset(typed)[0] or typed.strip().upper()
    if asset and typed.strip():
        st.caption(f'Showing {state.md(asset)}, the typed ID. Clear the box to go back to the list.')
    if asset:
        tl = d[d['asset_id'] == asset].sort_values('Created')
        loaded = int((state.data()['asset_id'] == asset).sum()) if tl.empty else 0
        if tl.empty and not loaded:
            st.info(f'No loaded ticket has asset {state.md(asset)}.')
        elif tl.empty and platform == 'macOS' and (df['asset_id'] == asset).any():
            st.info(f'{state.md(asset)} has no Mac tickets in the selection. Choose All above to see its other '
                    'tickets.')
        elif tl.empty:
            state.no_match(f'tickets for {state.md(asset)}',
                           f'It has {loaded:,} loaded ticket{"s" if loaded != 1 else ""}, all outside the window or '
                           'the filters.')
        else:
            # Sub-themes in the hover and the table below, not as point labels: near tickets printed over each other
            # and labels at the left edge lost their start.
            fig = px.scatter(tl.assign(row=tl['theme'].map(lambda t: charts.wrap(t, 22))), x='Created', y='row',
                             hover_data={'row': False, 'theme': True, 'Number': True, 'subtheme': True,
                                         'Short description': True},
                             labels={'theme': 'Theme', 'subtheme': 'Sub-theme'})
            fig.update_traces(marker=dict(size=11, color=charts.BAR))
            # Names wrapped and no axis titles: at 800 px the names took over half the width and the dates slanted.
            fig.update_yaxes(title=None)
            fig.update_xaxes(title=None, nticks=5, tickangle=0)
            charts.layout(fig, max(260, 50 * tl['theme'].nunique() + 120))
            st.plotly_chart(fig, width='stretch')
            state.table(tl[['Number', 'Created', 'theme', 'subtheme', 'Short description', 'State']])
            if st.button('Open these tickets in the explorer'):
                # Same tickets as the timeline: the window and the platform choice carry over.
                state.drill(asset=asset, platform=None if platform == 'All' else 'macOS')

    st.subheader('Which theme follows which within 30 days')
    pairs = M.followup_pairs(d)
    fm = M.followup_matrix(pairs)
    if fm.empty:
        st.info('No follow-up pairs in the current selection.')
    else:
        # A caption, not a Plotly title: titles do not wrap and this one was cut at 800 px.
        st.caption('Rows: the theme of a ticket. Columns: the theme of the same asset\'s next ticket within 30 days. '
                   'Each cell counts those pairs; names are shortened, hover a cell for the full names.')
        st.plotly_chart(charts.heatmap(fm), width='stretch')
        # Plotly heatmaps send no click selection to Streamlit, so the pairs are picked from a list instead.
        counts = pairs.groupby(['from', 'to']).size().sort_values(ascending=False)
        options = [None] + list(counts.index)
        saved = st.session_state.get('rd_pair_value')
        pick = st.selectbox('Show the pairs for', options, key='rd_pair',
                            index=options.index(saved) if saved in options else 0,
                            format_func=lambda k: 'Choose a pair…' if k is None else f'{k[0]} → {k[1]} ({counts[k]:,})')
        st.session_state['rd_pair_value'] = pick
        if pick:
            state.table(pairs[(pairs['from'] == pick[0]) & (pairs['to'] == pick[1])])
        with st.expander('Matrix as a table'):
            st.dataframe(fm, width='stretch')
