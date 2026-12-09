"""Screen 4: tickets per business day before, during and after a release."""
from __future__ import annotations

import datetime as dt

import pandas as pd
import streamlit as st

from ...pipeline.releases import (DEFAULT_BASELINE_DAYS, breakdown, daily_series, markers, phase_days,
                                  rank_releases, release_impact, round1, windows_for)
from ...pipeline.rules import MAX_ROLLOUT_DAYS
from .. import charts, state


def baseline_days() -> int:
    """The baseline length set here. Focus and the exports measure releases with it too, so all three agree."""
    return st.session_state.get('ri_base_value', DEFAULT_BASELINE_DAYS)


def _default_date(cov: list) -> dt.date:
    """60 days before the end of the latest file range that leaves a month before that for a baseline. With
    files months apart, a date counted back from the last day can land in the gap, with nothing to compare."""
    for a, b in reversed(cov):
        if (b - a).days >= 90:
            return b - dt.timedelta(days=60)
    a, b = cov[-1]
    return max(a, b - dt.timedelta(days=60))


def latest_inside(configured: list, cov) -> str | None:
    """The latest release that starts inside the loaded files: the first in releases.yaml is usually the oldest,
    and opened on next month's export it had no baseline day and showed no change."""
    if not cov:
        return None
    lo, hi = cov[0][0], cov[-1][1]
    inside = [r for r in configured if lo <= pd.Timestamp(r['start']).date() <= hi]
    return max(inside, key=lambda r: pd.Timestamp(r['start']))['name'] if inside else None


def render():
    st.title('Release impact')
    df = state.require_data()
    # All loaded data, not only the analysis window: baselines reach back before the window.
    mac = state.filtered(df, use_window=False)
    mac = mac[mac['platform'] == 'macOS']
    # Phases are trimmed to the loaded export, not to the first and last ticket the filters leave.
    cov = state.coverage()
    if mac.empty:
        state.no_match('Mac tickets', 'Release impact counts Mac tickets only.', use_window=False)
        st.stop()
    st.caption('Rates are Mac tickets per business day (Monday to Friday). Uses all loaded dates, not only the '
               'analysis window; the site, group, model and tag filters apply.')
    rules = state.current_rules()
    configured = list(rules.release_list)

    # The release, then the custom date row, then the lengths: in one row the lengths sat level with the Add
    # button three widgets down, and at 800 px their columns were too narrow for the +/- buttons.
    c1, _ = st.columns([2, 1])
    names = [r['name'] for r in configured] + ['Custom date…']
    # Streamlit drops the state of widgets a screen does not draw, so a drill to the explorer and back would
    # reset every choice here. Each one keeps a copy that seeds the widget when it is drawn again: ri_*_value,
    # and ri_win_values for the window length of each release. Focus and the export read ri_base_value (through
    # baseline_days), the export ri_after_value; state.VIEW_KEYS lists the copies that go with the loaded data.
    if (linked := state.from_address('release')) in names:
        st.session_state['ri_pick_value'] = linked
    saved = st.session_state.get('ri_pick_value')
    if saved not in names:
        saved = latest_inside(configured, cov)
    pick = c1.selectbox('Release', names, index=names.index(saved) if saved in names else 0, key='ri_pick')
    st.session_state['ri_pick_value'] = pick
    state.to_address('release', pick if pick != 'Custom date…' else None)
    if pick == 'Custom date…':
        # From the loaded files, not the filtered tickets, so a filter never moves the limits or the saved date.
        lo, hi = cov[0][0], cov[-1][1]
        # A date saved against other data is not clamped onto this data's edge, which would leave no baseline.
        saved_date = st.session_state.get('ri_date_value')
        d0 = saved_date if saved_date and lo <= saved_date <= hi else _default_date(cov)
        d1, d2, add_col = st.columns(3, vertical_alignment='bottom')
        d = d1.date_input('Release or change date', value=d0, min_value=lo, max_value=hi, key='ri_date')
        st.session_state['ri_date_value'] = d
        label = d2.text_input('Label', value=st.session_state.get('ri_label_value', 'Custom change'), key='ri_label')
        st.session_state['ri_label_value'] = label
        cname = label.strip() or 'Custom change'
        # Releases are told apart by name below; a configured one with this name would be left out.
        if cname in names:
            cname += ' (custom)'
        rel = {'name': cname, 'start': d, 'rollout_business_days': 5}
    else:
        rel = next(r for r in configured if r['name'] == pick)
    c2, c3, c4 = st.columns(3, vertical_alignment='bottom')
    base_days = c2.number_input('Baseline business days', 5, 60, baseline_days(), key='ri_base',
                                help='Business days before each rollout that set its expected rate. Focus and the '
                                     'exports use the same length to link themes to releases.')
    st.session_state['ri_base_value'] = base_days
    # Keyed per release and its configured length: one shared key kept the previous release's length after
    # switching, and a length saved before a rules save would hide the new one from releases.yaml.
    configured_days = rel['rollout_business_days']
    win_key = (pick, configured_days)
    win_values = st.session_state.setdefault('ri_win_values', {})
    window_days = c3.number_input('Rollout business days', 1, MAX_ROLLOUT_DAYS, win_values.get(win_key, configured_days),
                                  key=f'ri_win_{pick}_{configured_days}')
    win_values[win_key] = window_days
    after_days = c4.number_input('After business days', 0, 60,
                                 st.session_state.get('ri_after_value', base_days), key='ri_after')
    st.session_state['ri_after_value'] = after_days

    rel = {**rel, 'rollout_business_days': window_days}
    if pick == 'Custom date…' and add_col.button('Add to releases.yaml in the draft',
                                            help='Keeps this date as a release: Focus and the exports measure it '
                                                 'too once the rules are saved. Opens Rule tuning to preview and '
                                                 'save.'):
        from . import rule_tuning
        problem = rule_tuning.add_release(rel)
        if problem:
            st.error(state.md(problem))
        else:
            st.switch_page(st.session_state['pages']['rules'])
    all_rel = [r for r in configured if r['name'] != rel['name']] + [rel]
    imp = release_impact(mac, all_rel, base_days, None, after_days, data_range=cov)
    me = imp[imp['name'] == rel['name']].iloc[0]

    st.subheader('Phase comparison')
    wins = windows_for(all_rel)
    ph = phase_days(rel, wins, base_days, after_days, ranges=cov)
    if len(ph['baseline']) < base_days:
        st.warning(f'Only {len(ph["baseline"])} of {base_days} baseline business days fall inside the '
                   'loaded data, so the baseline is short' + (' and the comparison is not possible.'
                                                               if not ph['baseline'] else '.'))
    daily = daily_series(mac)
    phase_rows = []
    for name, days in (('Before (baseline)', ph['baseline']), ('During rollout', ph['window']), ('After', ph['after'])):
        n = sum(int(daily.get(d, 0)) for d in days)
        phase_rows.append({'phase': name, 'first_day': days[0] if days else None,
                           'last_day': days[-1] if days else None, 'business_days': len(days), 'tickets': n,
                           'tickets_per_business_day': round1(n / len(days)) if days else None})
    state.table(pd.DataFrame(phase_rows))
    # Two and one: in thirds of an 800 px pane "Excess tickets during rollout" and "+0.0 tickets/day" were cut.
    m = st.columns(2) + st.columns(2)[:1]
    # Missing values arrive as None or, once another release has a number, as NaN.
    m[0].metric('Change vs baseline', f'{me["pct_change"]:+.1f}%' if pd.notna(me['pct_change']) else 'n/a')
    m[1].metric('Excess tickets during rollout',
                f'{int(me["excess_tickets"]):+,}' if pd.notna(me['excess_tickets']) else 'n/a')
    after = (me['after_per_day'] - me['baseline_per_day']
             if pd.notna(me['after_per_day']) and pd.notna(me['baseline_per_day']) else None)
    m[2].metric('After phase vs baseline', 'n/a' if after is None else f'{after:+.1f}',
                None if after is None else 'tickets per business day', delta_color='off', delta_arrow='off',
                help='Tickets per business day after the rollout, minus the baseline rate.')

    span = ph['baseline'] + ph['window'] + ph['after']
    if ph['window']:
        dd = pd.DataFrame({'day': pd.to_datetime(span)})
        dd['tickets'] = [int(daily.get(d, 0)) for d in span]
        # Other releases inside the span are marked too: their rollout days are left out of this
        # release's baseline and after phase, which is where the line breaks.
        others = [m for m in markers(all_rel) if m[1] != rel['name'] and span[0] <= m[0] <= span[-1]]
        st.caption('Mac tickets per business day.')
        fig = charts.trend(dd, 'day', markers=markers([rel]) + others)
        fig.add_vrect(x0=pd.Timestamp(ph['window'][0]), x1=pd.Timestamp(ph['window'][-1]), fillcolor=charts.MARK,
                      opacity=0.08, line_width=0, annotation_text='rollout', annotation_position='bottom left')
        st.plotly_chart(fig, width='stretch')
        st.caption('The line breaks where days are left out: another release\'s rollout (marked) or days no '
                   'loaded file covers.')
        # The chart's numbers as text: a screen reader gets nothing from the plot.
        with st.expander('Daily data'):
            in_window = set(ph['window'])
            state.table(dd.assign(day=dd['day'].dt.date,
                                  phase=[('rollout' if d.date() in in_window else '') for d in dd['day']]), ('day',))

    st.subheader('Change by theme')
    if not ph['window'] or not ph['baseline']:
        # A release dated before or after the data, or inside a gap between files, still belongs in releases.yaml.
        missing = 'rollout' if not ph['window'] else 'baseline'
        st.info(f'No day of this release\'s {missing} falls inside the loaded data, so there is no change by theme.')
    else:
        bt = breakdown(mac, rel, all_rel, 'theme', base_days, data_range=cov)
        # Weekends inside the window are not counted in the excess, so the drill leaves them out too.
        window = {'start': str(ph['window'][0]), 'end': str(ph['window'][-1]), 'platform': 'macOS',
                  'business_days': True}
        st.caption('Excess tickets by theme. Click a bar to open its tickets.')
        state.drill_bars(charts.hbar(bt.head(15), 'theme', 'excess_tickets', '', '{:+,.0f}', diverging=True,
                                     unit='Excess tickets'),
                         'ri_theme', 'theme', **window)
        # The measures the chart plots sit next to the name, which stays in view on a narrow pane. The rows drill
        # like the bars: the chart shows 15 themes, the table all of them.
        lead = ['theme', 'excess_tickets', 'pct_change']
        state.drill_table(bt[lead + [c for c in bt.columns if c not in lead]], 'ri_theme_rows', 'theme',
                          pinned=('theme',), **window)
        with st.expander('Change by sub-theme'):
            state.drill_table(breakdown(mac, rel, all_rel, ['theme', 'subtheme'], base_days, data_range=cov),
                              'ri_sub_rows', 'subtheme', row_fields=('theme',), pinned=('theme', 'subtheme'),
                              **window)

    st.subheader('Rollout ranking')
    st.caption('All configured releases with the baseline and after lengths above and each release\'s own rollout '
               'length, ranked by excess tickets. Equal excess shares a rank. A release whose baseline or rollout has '
               'no days in the loaded data has no excess and is listed last without a rank.')
    rank = (rank_releases(release_impact(mac, configured, base_days, None, after_days,
                                         data_range=cov))
            if configured else pd.DataFrame())
    if rank.empty:
        state.table(rank)
        return
    st.caption('Select a row to show that release above.')
    # business_days here is the rollout's length; the raw name stays for the workbook and scripts.
    ev = state.table(rank, pinned=('rank', 'name'), on_select='rerun', selection_mode='single-row', key='ri_rank_rows',
                     column_config={'business_days': 'Rollout days'})
    rows = ev.selection.rows if ev and ev.selection else []
    chosen = rank.iloc[rows[0]]['name'] if rows and rows[0] < len(rank) else None
    # A newly selected row moves the picker once; a row left selected does not undo a later pick in it.
    if chosen is not None and chosen != st.session_state.get('ri_rank_row'):
        st.session_state['ri_rank_row'] = chosen
        st.session_state['ri_pick_value'] = chosen
        st.session_state.pop('ri_pick', None)
        st.toast(f'Showing {chosen} above.')
        st.rerun()
    st.session_state['ri_rank_row'] = chosen
