"""Screen 2: stat tiles, ranked themes and weekly trend with release markers."""
from __future__ import annotations

import datetime as dt

import streamlit as st

from ...pipeline import metrics as M
from ...pipeline.releases import markers as release_markers
from .. import charts, state


def render():
    st.title('Overview')
    df = state.filtered()
    if df.empty:
        state.no_match()
        st.stop()
    s = M.overview_stats(df)
    dev = s['mobile_by_device']
    c = st.columns(5)
    c[0].metric('Tickets', f'{s["tickets"]:,}')
    c[1].metric('Mac', f'{s["mac_tickets"]:,}')
    c[2].metric('Mac assets', f'{s["unique_mac_assets"]:,}', help='Distinct asset IDs on Mac tickets.')
    c[3].metric('Mobile', f'{s["mobile_tickets"]:,}',
                help=', '.join(f'{k}: {v}' for k, v in sorted(dev.items())) or None)
    c[4].metric('Escalated', f'{s["escalated_share"]:.1%}',
                help='Tickets with a value in "Time to first escalation".')
    if dev:
        st.caption('Mobile by device: ' + ' · '.join(f'{k} {v}' for k, v in sorted(dev.items())))
    state.unclassified_warning(df)

    mac = df[df['platform'] == 'macOS']
    if mac.empty:
        state.no_match('Mac tickets', 'The theme chart and weekly trend need Mac tickets.')
    else:
        _mac_charts(mac)
    _platforms(df)


def _mac_charts(mac):
    left, right = st.columns(2, gap='large')
    with left:
        st.subheader('Mac themes')
        st.caption('Click a bar to open its tickets.')
        tt = M.theme_table(mac)
        ev = st.plotly_chart(charts.hbar(tt, 'theme', 'tickets'),
                             on_select='rerun', selection_mode='points', key='ov_theme', width='stretch')
        pts = state.selected_points(ev)
        if pts:
            state.drill('explorer', theme=state.bar_label(pts[0]))
        with st.expander('Theme table'):
            state.drill_table(tt, 'ov_theme_tbl', 'theme')
    with right:
        wk = M.trend(mac, 'week', start=st.session_state['window'][0], end=st.session_state['window'][1],
                     ranges=state.coverage())
        rel = state.current_rules().release_list
        markers = release_markers(rel)
        lo, hi = wk['week'].min(), wk['week'].max()
        markers = [m for m in markers if lo.date() - dt.timedelta(days=7) <= m[0] <= hi.date() + dt.timedelta(days=7)]
        st.subheader('Weekly trend (Mac)')
        st.caption('Dashed lines mark releases. Open circles are weeks the window or the loaded files only '
                   'partly cover; the line breaks where no file covers a week. '
                   'Click a point to open that week\'s tickets.')
        ev2 = st.plotly_chart(charts.trend(wk, 'week', markers=markers),
                              on_select='rerun', selection_mode='points', key='ov_trend', width='stretch')
        pts = state.selected_points(ev2)
        if pts:
            state.drill('explorer', week=str(pts[0]['x'])[:10], platform='macOS')
        with st.expander('Weekly data'):
            state.drill_table(wk.assign(week=wk['week'].dt.date), 'ov_week_tbl', 'week', platform='macOS')


def _platforms(df):
    st.subheader('Platforms')
    plat = df['platform'].value_counts().rename_axis('platform').rename('tickets').reset_index()
    ev3 = st.plotly_chart(charts.hbar(plat, 'platform', 'tickets'), on_select='rerun', selection_mode='points',
                          key='ov_plat', width='stretch')
    pts = state.selected_points(ev3)
    if pts:
        state.drill('explorer', platform=state.bar_label(pts[0]))
    with st.expander('Platform table'):
        state.drill_table(plat, 'ov_plat_tbl', 'platform')
