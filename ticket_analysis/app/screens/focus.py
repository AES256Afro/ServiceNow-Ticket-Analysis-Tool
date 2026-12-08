"""Focus: the Mac problems to work on first, why they rank there, and what to do about them."""
from __future__ import annotations

import streamlit as st

from ...pipeline import focus as F
from .. import state


def render():
    st.title('Focus')
    st.caption('The Mac sub-themes to work on first in the analysis window, with suggested actions from '
               'playbook.yaml in the rules folder. Sidebar filters apply.')
    df = state.filtered()
    if df.empty:
        state.no_match()
        st.stop()
    rules = state.current_rules()
    full = state.filtered(use_window=False)
    top = st.number_input('Problems to show', min_value=3, max_value=30, value=F.TOP, step=1, key='fo_top',
                          width=220)
    p = F.problems(df, full, rules.release_list, end=st.session_state['window'][1], ranges=state.coverage())
    if p.empty:
        state.no_match('Mac sub-themes',
                       f'Focus ranks Mac sub-themes with at least {F.MIN_TICKETS} tickets in the window.')
        st.stop()
    if not rules.playbook:
        st.info('No playbook.yaml in the rules folder, so problems are ranked without suggested actions. '
                'Add one in Rule tuning (Raw YAML) or copy the shipped ticket_analysis/rules/playbook.yaml.')
    with st.expander('How problems are ranked'):
        st.write(F.SCORE_NOTE)
        st.write('Suggestions are the first three plays in playbook.yaml whose conditions the problem meets. '
                 'Edit or add plays in Rule tuning; they are versioned with the other rule files.')
    for r in p.head(int(top)).to_dict('records'):
        _card(r, F.suggestions(r, rules.playbook))
    with st.expander(f'All {len(p)} ranked sub-themes'):
        cols = ['rank', 'theme', 'subtheme', 'tickets', 'score', 'escalation_rate', 'repeat_share', 'growth',
                'top_tag', 'top_tag_rate', 'release', 'release_excess']
        state.drill_table(p[cols], 'fo_all_tbl', 'subtheme')


def _card(r: dict, plays: list[str]) -> None:
    with st.container(border=True):
        head, score = st.columns([5, 1])
        head.markdown(f'#### {r["rank"]}. {state.md(r["subtheme"])}')
        head.caption(state.md(r['theme']))
        score.metric('Score', f'{r["score"]:,.0f}', help='Weighted tickets; see "How problems are ranked".')
        st.markdown(state.md(r['why'][:1].upper() + r['why'][1:]) + '.')
        if plays:
            st.markdown('\n'.join(f'- {state.md(s)}' for s in plays))
        else:
            st.caption('No play in playbook.yaml matches this problem.')
        # A horizontal container sizes each button to its label; equal columns cut the labels on a narrow pane.
        with st.container(horizontal=True):
            if st.button('Open tickets', key=f'fo_open_{r["rank"]}'):
                state.drill('explorer', theme=r['theme'], subtheme=r['subtheme'])
            if st.button('Theme detail', key=f'fo_theme_{r["rank"]}'):
                state.drill('theme', theme=r['theme'])
