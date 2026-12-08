"""Focus: the Mac problems to work on first, why they rank there, and what to do about them."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ...pipeline import focus as F
from ...pipeline.releases import DEFAULT_BASELINE_DAYS
from .. import state
from . import theme_detail


def level() -> str:
    """Theme or sub-theme ranking, as last chosen on this screen (the Export screen reads it too)."""
    v = st.session_state.get('focus_by')
    return v if v in F.LEVELS else F.DEFAULT_LEVEL


def top_n() -> int:
    v = st.session_state.get('focus_top')
    return v if isinstance(v, int) and 3 <= v <= 30 else F.TOP


def _keep(name: str) -> None:
    st.session_state[name] = st.session_state[f'w_{name}']


def render():
    st.title('Focus')
    st.caption('The Mac problems to work on first in the analysis window, with suggested actions and settings of '
               'our own to check, from playbook.yaml in the rules folder. Sidebar filters apply.')
    df = state.filtered()
    if df.empty:
        state.no_match()
        st.stop()
    rules = state.current_rules()
    full = state.filtered(use_window=False)
    # The choices live in focus_by / focus_top and the widgets are refilled from them: a widget that is not
    # drawn loses its value, and the Export screen builds its files from the same choices.
    st.session_state['w_focus_by'], st.session_state['w_focus_top'] = level(), top_n()
    c = st.container(horizontal=True, vertical_alignment='bottom')
    c.segmented_control('Rank by', list(F.LEVELS), format_func=F.LEVEL_LABELS.get, key='w_focus_by',
                        on_change=_keep, args=('focus_by',), required=True,
                        help='Themes cover more tickets per item. Sub-themes are narrower.')
    c.number_input('Problems to show', min_value=3, max_value=30, step=1, key='w_focus_top',
                   on_change=_keep, args=('focus_top',), width=180)
    by = level()
    # The baseline set on Release impact, which the Export screen also passes on: the release reasons and plays
    # here then match the files built from this screen.
    p = F.focus(df, full, rules, end=st.session_state['window'][1], ranges=state.coverage(), top=None, by=by,
                baseline_days=st.session_state.get('ri_base_value', DEFAULT_BASELINE_DAYS))
    if p.empty:
        state.no_match('Mac ' + F.LEVEL_LABELS[by].lower(),
                       f'Focus ranks Mac {F.LEVEL_LABELS[by].lower()} with at least {F.MIN_TICKETS} tickets in '
                       'the window.')
        st.stop()
    shown = p.head(top_n())
    st.caption(f'The {len(shown)} shown hold {shown["share"].sum():.0%} of Mac tickets in the window.')
    # Focus is the first screen after loading, so the warning Overview gives is repeated here.
    state.unclassified_warning()
    if not rules.playbook:
        st.info('No playbook.yaml in the rules folder, so problems are ranked without suggestions. '
                'Add one in Rule tuning (Raw YAML, file playbook) or copy the shipped '
                'ticket_analysis/rules/playbook.yaml.')
    with st.expander('How problems are ranked and where suggestions come from'):
        st.write(F.SCORE_NOTE)
        st.write(F.PLAYS_NOTE + ' Edit or add plays in Rule tuning; they are versioned with the other rule files.')
        st.write(F.REFERENCE_NOTE)
    for r in shown.to_dict('records'):
        _card(r)
    with st.expander(f'All {len(p)} ranked {F.LEVEL_LABELS[by].lower()}'):
        cols = ['rank', 'theme', 'subtheme', 'tickets', 'share', 'score', 'escalation_rate', 'repeat_share', 'growth',
                'top_tag', 'top_tag_rate', 'release', 'release_excess']
        if by == 'theme':
            cols.remove('subtheme')
        # None (no growth figure) as a missing number, so the column still formats as a percent.
        state.drill_table(p[cols].assign(growth=pd.to_numeric(p['growth'])), 'fo_all_tbl', by,
                          row_fields=('theme',))


def _suggestion(s: dict) -> str:
    out = f'- **{state.md(s["source"])}.** {state.md(s["text"])}' if s['source'] else f'- {state.md(s["text"])}'
    if s['keeps']:
        out += f'\n    - **Must keep:** {state.md(s["keeps"])}'
    if s['guidance']:
        out += f'\n    - **Reference:** {state.md("; ".join(s["guidance"]))}'
    return out


def _card(r: dict) -> None:
    actions, checks = F.split(r['suggestions'])
    with st.container(border=True):
        head, score = st.columns([5, 1])
        head.markdown(f'#### {r["rank"]}. {state.md(F.item(r))}')
        if r['subtheme']:
            head.caption(state.md(r['theme']))
        score.metric('Score', f'{r["score"]:,.0f}', help='Weighted tickets; see "How problems are ranked".')
        st.markdown(state.md(r['why'][:1].upper() + r['why'][1:]) + '.')
        if r['drivers']:
            st.caption('Largest sub-themes: ' + state.md(
                ', '.join(f'{d["subtheme"]} {d["tickets"]} ({d["share"]:.0%})' for d in r['drivers'])))
        if actions:
            st.markdown('**Suggested actions**\n\n' + '\n'.join(_suggestion(s) for s in actions))
        if checks:
            st.markdown('**Our own setup to check**\n\n' + '\n'.join(_suggestion(s) for s in checks))
        if not r['suggestions']:
            st.caption('No play in playbook.yaml matches this problem.')
        # A horizontal container sizes each button to its label; equal columns cut the labels on a narrow pane.
        with st.container(horizontal=True):
            if st.button('Open tickets', key=f'fo_open_{r["rank"]}'):
                state.drill('explorer', theme=r['theme'], subtheme=r['subtheme'] or None)
            if st.button('Theme detail', key=f'fo_theme_{r["rank"]}'):
                theme_detail.open_theme(r['theme'])
