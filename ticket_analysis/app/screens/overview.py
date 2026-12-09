"""Screen 2: stat tiles, ranked themes and weekly trend with release markers."""
from __future__ import annotations

import datetime as dt

import pandas as pd
import streamlit as st

from ... import labels as L
from ...pipeline import metrics as M
from ...pipeline.releases import markers as release_markers
from .. import charts, state
from . import theme_detail


def render():
    st.title('Overview')
    df = state.filtered()
    if df.empty:
        state.no_match()
        st.stop()
    s = M.overview_stats(df)
    dev = s['mobile_by_device']
    # The names the snapshot and workbook use; two rows, so the longer names are not cut on a laptop.
    c = st.columns(3) + st.columns(2)
    c[0].metric('Tickets', f'{s["tickets"]:,}')
    c[1].metric('Mac tickets', f'{s["mac_tickets"]:,}')
    c[2].metric('Unique Mac assets', f'{s["unique_mac_assets"]:,}', help='Distinct asset IDs on Mac tickets.')
    c[3].metric('Mobile tickets', f'{s["mobile_tickets"]:,}')
    c[4].metric('Escalated (all platforms)', f'{s["escalated_share"]:.1%}',
                help='Share of all tickets in the window, every platform, with a value in "Time to first escalation".')
    if dev:
        st.caption('Mobile by device: ' + ' · '.join(f'{k} {v}' for k, v in sorted(dev.items())))
    state.unclassified_warning()

    mac = df[df['platform'] == 'macOS']
    if mac.empty:
        state.no_match('Mac tickets', 'The theme chart and weekly trend need Mac tickets.')
    else:
        _mac_charts(mac)
        _doc_gaps(mac)
    _platforms(df)


def _mac_charts(mac):
    # One under the other: side by side, a half column cut the theme names and the release labels on a laptop
    # pane of 800 px.
    st.subheader('Mac themes')
    st.caption('Click a bar to open its tickets.')
    tt = M.theme_table(mac)
    state.drill_bars(charts.hbar(tt, 'theme', 'tickets'), 'ov_theme', 'theme')
    with st.expander('Theme table'):
        state.drill_table(tt, 'ov_theme_tbl', 'theme', pinned=('theme',))
    groups = state.current_rules().theme_groups
    if groups:
        st.markdown('**Theme groups**', help='Sets of themes counted together as well as one by one. They '
                    'are set in themes.yaml under theme_groups (Rule tuning, Raw YAML).')
        state.drill_table(M.group_table(mac, groups), 'ov_group_tbl', 'group', pinned=('group',))
    start, end = st.session_state['window']
    wk = M.trend(mac, 'week', start=start, end=end, ranges=state.coverage())
    rel = state.current_rules().release_list
    markers = release_markers(rel)
    lo, hi = wk['week'].min(), wk['week'].max()
    markers = [m for m in markers if lo.date() - dt.timedelta(days=7) <= m[0] <= hi.date() + dt.timedelta(days=7)]
    st.subheader('Weekly trend (Mac)')
    st.caption('Dashed lines mark releases. Open circles are weeks the window or the loaded files only '
               'partly cover; the line breaks where no file covers a week. '
               'Click a point to open that week\'s tickets.' + state.partial_day_caption())
    ev2 = st.plotly_chart(charts.trend(wk, 'week', markers=markers),
                          on_select='rerun', selection_mode='points', key='ov_trend', width='stretch')
    pts = state.selected_points(ev2)
    if pts:
        state.drill(week=str(pts[0]['x'])[:10], platform='macOS')
    with st.expander('Weekly data'):
        # Partial weeks as a word: a second checkbox beside the row-select box read as a selection.
        wt = wk.assign(week=wk['week'].dt.date)
        if 'partial' in wt:
            wt['partial'] = wt['partial'].map({True: 'partial', False: ''})
        state.drill_table(wt, 'ov_week_tbl', 'week', platform='macOS')


def _doc_gaps(mac):
    st.subheader('Documentation gaps')
    exp = state.current_rules().expected_tags
    st.caption('The share of each Mac theme\'s tickets that have no usable close note or lack a tag the theme '
               'expects (tags.yaml expected_tags): the themes whose notes record least come first. '
               + ('' if exp else 'No theme expects a tag yet, so the close notes alone rank them. ')
               + 'Select a row to open the theme on Theme detail.')
    gaps = M.documentation_gaps(mac, exp)
    # The count and the gap next to the name, which stays pinned while the rest scrolls on a narrow pane; the most
    # missed tag with its share in one cell, at the precision of the gap beside it. Short headers with help: at
    # 800 px "No usable close note" was cut after two words.
    cols = ['theme', 'tickets', 'documentation_gap', 'low_info_share'] \
        + (['lacking_expected', 'most_missed'] if exp else [])
    missed = [f'{L.tag_name(t)} ({s:.1%})' if t else '' for t, s in zip(gaps['most_missed'], gaps['most_missed_share'])]
    # Text, so a theme that expects no tag shows a blank cell rather than "None".
    lacking = ['' if pd.isna(v) else f'{v:.1%}' for v in gaps['lacking_expected']]
    shown = gaps.assign(most_missed=missed, lacking_expected=lacking)[cols]
    ev = state.table(shown, ('theme',), on_select='rerun', selection_mode='single-row', key='ov_gap_tbl',
                     column_config={
                         'low_info_share': st.column_config.NumberColumn(
                             'No usable note', format='percent',
                             help='Share with no usable close note: empty, or only a word such as "Resolved." '
                                  '(low_information_pattern in tags.yaml), and no tag found.'),
                         'lacking_expected': st.column_config.TextColumn(
                             'Lacks expected tag', alignment='right',
                             help='Share lacking at least one expected tag; blank when the theme expects none.'),
                         'most_missed': st.column_config.TextColumn(
                             'Most missed tag', help='The expected tag lacked most, with the share lacking it.')})
    rows = ev.selection.rows if ev and ev.selection else []
    if rows and rows[0] < len(gaps):
        theme_detail.open_theme(gaps.iloc[rows[0]]['theme'])


def _platforms(df):
    st.subheader('Platforms')
    plat = df['platform'].value_counts().rename_axis('platform').rename('tickets').reset_index()
    name = {'platform': lambda v: L.PLATFORMS.get(v, v)}
    state.drill_bars(charts.hbar(plat, 'platform', 'tickets', show=name['platform']), 'ov_plat', 'platform')
    with st.expander('Platform table'):
        state.drill_table(plat, 'ov_plat_tbl', 'platform', show=name)
