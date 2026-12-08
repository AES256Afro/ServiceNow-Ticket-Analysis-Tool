"""Screen 2: stat tiles, ranked themes and weekly trend with release markers."""
from __future__ import annotations

import datetime as dt

import streamlit as st

from ...pipeline import metrics as M
from .. import charts, state


def render():
    st.title('Overview')
    df = state.filtered()
    if df.empty:
        st.warning('No tickets match the current filters.')
        st.stop()
    s = M.overview_stats(df)
    dev = s['mobile_by_device']
    c = st.columns(5)
    c[0].metric('Tickets', f'{s["tickets"]:,}')
    c[1].metric('Mac tickets', f'{s["mac_tickets"]:,}')
    c[2].metric('Unique Mac assets', f'{s["unique_mac_assets"]:,}')
    c[3].metric('Mobile tickets', f'{s["mobile_tickets"]:,}',
                help=', '.join(f'{k}: {v}' for k, v in sorted(dev.items())) or None)
    c[4].metric('Share escalated', f'{s["escalated_share"]:.1%}',
                help='Tickets with a value in "Time to first escalation".')
    if dev:
        st.caption('Mobile by device: ' + ' · '.join(f'{k} {v}' for k, v in sorted(dev.items())))

    mac = df[df['platform'] == 'macOS']
    if mac.empty:
        st.info('No Mac tickets match the current filters, so the theme chart and weekly trend are hidden.')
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
            state.drill('explorer', theme=pts[0]['y'])
        with st.expander('Theme table'):
            st.dataframe(tt, hide_index=True, width='stretch',
                         column_config={c: st.column_config.NumberColumn(format='percent')
                                        for c in ('share', 'escalation_rate', 'repeat_share', 'reopen_rate', 'low_info_share')})
    with right:
        wk = M.trend(mac, 'week')
        rel = state.current_rules().releases.get('releases') or []
        markers = [(r['start'] if isinstance(r['start'], dt.date) else dt.date.fromisoformat(str(r['start'])), r['name'])
                   for r in rel]
        lo, hi = wk['week'].min(), wk['week'].max()
        markers = [m for m in markers if lo.date() - dt.timedelta(days=7) <= m[0] <= hi.date() + dt.timedelta(days=7)]
        st.subheader('Weekly trend (Mac)')
        st.caption('Dashed lines mark releases. Weeks at the edges of the window can be partial. '
                   'Click a point to open that week\'s tickets.')
        ev2 = st.plotly_chart(charts.trend(wk, 'week', markers=markers),
                              on_select='rerun', selection_mode='points', key='ov_trend', width='stretch')
        pts = state.selected_points(ev2)
        if pts:
            state.drill('explorer', week=str(pts[0]['x'])[:10], platform='macOS')
        with st.expander('Weekly data'):
            st.dataframe(wk.assign(week=wk['week'].dt.date), hide_index=True, width='stretch')



def _platforms(df):
    st.subheader('Platforms')
    plat = df['platform'].value_counts().rename_axis('platform').rename('tickets').reset_index()
    ev3 = st.plotly_chart(charts.hbar(plat, 'platform', 'tickets'), on_select='rerun', selection_mode='points',
                          key='ov_plat', width='stretch')
    pts = state.selected_points(ev3)
    if pts:
        state.drill('explorer', platform=pts[0]['y'])
