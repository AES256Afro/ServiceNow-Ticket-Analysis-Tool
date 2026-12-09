"""Focus: the Mac themes or sub-themes to work on first, why they rank there, and what to do about them."""
from __future__ import annotations

import datetime as dt

import pandas as pd
import streamlit as st

from ...pipeline import actions as A
from ...pipeline import focus as F
from .. import state
from . import release_impact, theme_detail

# How many items the screen offers to show; the CLI's --top allows more for a file.
SHOWN = (3, 30)


def level() -> str:
    """Theme or sub-theme ranking, as last chosen on this screen (the Export screen reads it too)."""
    v = st.session_state.get('focus_by')
    return v if v in F.LEVELS else F.DEFAULT_LEVEL


def top_n() -> int:
    v = st.session_state.get('focus_top')
    return v if isinstance(v, int) and SHOWN[0] <= v <= SHOWN[1] else F.TOP


def compare_days() -> int:
    """The earlier list Focus compares with, in days back (0: none), as last chosen; the Export screen reads it."""
    v = st.session_state.get('focus_cmp')
    return v if v in F.COMPARE_DAYS else 0


def render():
    st.title('Focus')
    st.caption('The Mac themes or sub-themes to work on first in the analysis window, with suggested actions and '
               'settings of our own to check, from playbook.yaml in the rules folder. Sidebar filters apply.')
    df = state.filtered()
    if df.empty:
        state.no_match()
        st.stop()
    s, e = st.session_state['window']
    # The sidebar starts collapsed on a narrow pane, so the filters the list is ranked under are named here too.
    st.caption(f'Ranked on {s} to {e}. Filters: ' + (state.md('; '.join(state.active_filters())) or 'none') + '.')
    rules = state.current_rules()
    full = state.filtered(use_window=False)
    # Refilled from focus_by, focus_top and focus_cmp (see state.VIEW_KEYS); the Export screen reads them too.
    st.session_state['w_focus_by'], st.session_state['w_focus_top'] = level(), top_n()
    st.session_state['w_focus_cmp'] = compare_days()
    c = st.container(horizontal=True, vertical_alignment='bottom')
    c.segmented_control('Rank by', list(F.LEVELS), format_func=F.LEVEL_LABELS.get, key='w_focus_by',
                        on_change=state.copy_back, args=('focus_by', 'w_focus_by'), required=True,
                        help='Themes cover more tickets per item. Sub-themes are narrower.')
    c.number_input(f'{F.LEVEL_NOUNS[level()][1].capitalize()} to show', min_value=SHOWN[0], max_value=SHOWN[1],
                   step=1, key='w_focus_top',
                   on_change=state.copy_back, args=('focus_top', 'w_focus_top'), width=180)
    c.selectbox('Compare with', list(F.COMPARE_DAYS), format_func=F.COMPARE_DAYS.get, key='w_focus_cmp',
                on_change=state.copy_back, args=('focus_cmp', 'w_focus_cmp'), width=300,
                help='The list ranked on the same window moved back, from the loaded tickets, with the same filters '
                     'and rules: each item says where it stood then, and items no longer on the list are named.')
    by = level()
    p = F.focus(df, full, rules, end=st.session_state['window'][1], ranges=state.coverage(), top=None, by=by,
                baseline_days=release_impact.baseline_days())
    if p.empty:
        state.no_match('Mac ' + F.LEVEL_NOUNS[by][1],
                       f'Focus ranks Mac {F.LEVEL_NOUNS[by][1]} with at least {F.MIN_TICKETS} tickets in '
                       'the window.')
        st.stop()
    shown = p.head(top_n())
    held = f'The {F.level_noun(by, 1)} shown holds' if len(shown) == 1 else f'The {len(shown)} shown hold'
    st.caption(f'{held} {shown["share"].sum():.0%} of Mac tickets in the window.')
    changes, left, days = {}, [], compare_days()
    if days:
        before, when = F.earlier(full, rules, s, e, days, state.coverage(),
                                 baseline_days=release_impact.baseline_days(), by=by)
        if before is None:
            st.info(when)
        else:
            changes, left = F.compare(shown, p, before, days)
            st.caption(f'Compared with the list {days} days earlier, ranked on {when} from the loaded tickets with '
                       'the same filters and rules.')
    if rules.theme_groups:
        lines = F.group_lines(shown, df[df['platform'] == 'macOS'], rules.theme_groups)
        st.caption('**Theme groups**  \n' + '  \n'.join(state.md(x) for x in lines))
    # Focus is the first screen after loading, so the warning Overview gives is repeated here.
    state.unclassified_warning()
    if not rules.playbook:
        st.info(F.NO_PLAYBOOK + ' Add one in Rule tuning (Raw YAML, file playbook) or copy the shipped '
                'ticket_analysis/rules/playbook.yaml.')
    with st.expander(f'How {F.LEVEL_NOUNS[by][1]} are ranked'
                     + (' and where suggestions come from' if rules.playbook else '')):
        st.write(F.SCORE_NOTE)
        st.write('For example, ' + F.score_example(p.iloc[0].to_dict()))
        st.write(f'A release is linked when a {F.level_noun(by, 1)} had at least {F.MIN_RELEASE_EXCESS} more tickets '
                 'during the rollout than its baseline predicts. The baseline is the '
                 f'{release_impact.baseline_days()} business days before the rollout, set on Release impact. '
                 f'The evidence line names the release from {F.EVIDENCE_RELEASE_EXCESS} extra tickets.')
        if rules.playbook:
            st.write(F.suggestions_note(rules.playbook) + ' Edit or add plays in Rule tuning; they are versioned '
                     'with the other rule files.')
            st.write(F.REFERENCE_NOTE)
    try:
        logged = A.read()
    except A.ActionError as err:
        st.warning(f'{err}. Actions are not shown until the file is fixed.')
        logged = []
    mac_all = full[full['platform'] == 'macOS']
    if flash := st.session_state.pop('fo_action_flash', None):
        # A toast, not a message above the cards: an element added there shifts every card, and the popover that
        # was open moves to the card above.
        st.toast(flash, icon=':material/task_alt:')
    for r in shown.to_dict('records'):
        mine = [(a, A.effect(mac_all, a, state.coverage())['text']) for a in logged if A.applies_to(a, r)]
        _card(r, bool(rules.playbook), changes.get((r['theme'], r['subtheme'] or '')), mine)
    if left:
        st.markdown(f'**No longer on the list** (on it {days} days earlier)\n\n'
                    + '\n'.join(f'- {state.md(x)}' for x in left))
    if logged:
        _action_log(logged, mac_all, df[df['platform'] == 'macOS'])
    with st.expander(f'All {len(p)} ranked {F.level_noun(by, len(p))}' if len(p) > 1
                     else f'The one ranked {F.level_noun(by, 1)}'):
        cols = ['rank', 'theme', 'subtheme', 'tickets', 'share', 'score', 'escalation_rate', 'repeat_share', 'growth',
                'top_tag', 'top_tag_rate', 'release', 'release_excess']
        if by == 'theme':
            cols.remove('subtheme')
        # None (no growth figure) as a missing number, so the column still formats as a percent.
        # Rank and name stay in view while the dozen measures scroll sideways on a narrow pane.
        state.drill_table(p[cols].assign(growth=pd.to_numeric(p['growth'])), 'fo_all_tbl', by,
                          row_fields=('theme',), pinned=('rank', 'theme', 'subtheme'))


def _suggestion(s: dict) -> str:
    out = (f'- **{state.md(s["source"])}** ({s["tickets"]:,} tickets). {state.md(s["text"])}' if s['source']
           else f'- {state.md(s["text"])}')
    return out + ''.join(f'\n    - **{name}:** {state.md(text)}' for name, text in F.details(s))


def _card(r: dict, has_playbook: bool, change: str | None = None, logged: list | None = None) -> None:
    actions, checks = F.split(r['suggestions'])
    with st.container(border=True):
        # The score in a caption, not a column: a metric column cut a four-digit score on a narrow pane, and
        # stacked below 640 px it took a row of its own on every card.
        st.markdown(f'#### {r["rank"]}. {state.md(F.item(r))}')
        st.caption(f'Score {r["score"]:,.0f}' + (f' · {state.md(r["theme"])}' if r['subtheme'] else ''),
                   help=f'Tickets weighted by escalation, repeats and trend; see "How {F.LEVEL_NOUNS[level()][1]} '
                        'are ranked" above.')
        if change:
            st.markdown(':material/history: ' + state.md(change))
        st.markdown(state.md(r['why']) + '.')
        if r['drivers']:
            st.caption(f'{F.DRIVERS_LABEL}: ' + state.md(F.drivers_text(r['drivers'])))
        if actions:
            st.markdown('**Suggested actions**\n\n' + '\n'.join(_suggestion(s) for s in actions))
        if checks:
            st.markdown('**Our own setup to check**\n\n' + '\n'.join(_suggestion(s) for s in checks))
        if not r['suggestions'] and has_playbook:
            st.caption(F.NO_PLAY)
        for a, effect in logged or []:
            who = ', '.join(x for x in (a['status'], a['owner'], f'live {a["date"]}' if a['date'] else '') if x)
            st.markdown(f':material/task_alt: **Action logged:** {state.md(a["title"])} ({state.md(who)}). '
                        + state.md(effect))
        # A horizontal container sizes each button to its label; equal columns cut the labels on a narrow pane.
        with st.container(horizontal=True):
            if st.button('Open tickets', key=f'fo_open_{r["rank"]}'):
                state.drill(theme=r['theme'], subtheme=r['subtheme'] or None)
            if st.button('Theme detail', key=f'fo_theme_{r["rank"]}'):
                theme_detail.open_theme(r['theme'], r['subtheme'] or None)
            with st.popover('Log an action'):
                _log_form(r)


def _log_form(r: dict) -> None:
    """Record what was done about an item, so later runs can say whether its tickets fell."""
    with st.form(f'fo_act_{r["rank"]}', border=False, clear_on_submit=True):
        st.caption(f'Logged for {state.md(F.item(r))}, in local/actions.yaml on this machine. Titles, owners and '
                   'notes go into the findings report and the workbook.')
        title = st.text_input('What was done', placeholder='Self Service item linked from the FileVault notice')
        c = st.columns(2)
        when = c[0].date_input('Live on (or planned for)', value=dt.date.today(), format='YYYY-MM-DD')
        status = c[1].selectbox('Status', A.STATUSES, index=0)
        owner = st.text_input('Owner (team)', placeholder='Mac engineering')
        note = st.text_area('Note', height=68)
        if st.form_submit_button('Log action', type='primary'):
            entry = {'title': title, 'theme': r['theme'], 'subtheme': r['subtheme'] or '', 'date': when,
                     'status': status, 'owner': owner, 'note': note}
            try:
                A.add(entry)
            except A.ActionError as e:
                st.error(str(e))
                return
            st.session_state['fo_action_flash'] = (f'Action logged for {F.item(r)}. Its effect is measured once its '
                                                   'status is done and enough days of tickets follow its go-live.')
            st.rerun()


def _action_log(logged: list[dict], mac_all: pd.DataFrame, mac: pd.DataFrame) -> None:
    """Every logged action with its effect; status, owner, dates and notes can be changed here."""
    with st.expander(f'Actions logged ({len(logged)})'):
        if note := A.coverage_note(mac, logged):
            st.caption(note)
        st.caption(A.METHOD)
        t = A.table(mac_all, logged, state.coverage())
        t['live'] = pd.to_datetime(t['live'], errors='coerce').dt.date
        t['note'] = [a['note'] for a in logged]
        gen = st.session_state.get('fo_actions_gen', 0)
        edited = st.data_editor(
            t, hide_index=True, key=f'fo_actions_{gen}', disabled=['id', 'target', 'effect'],
            column_config={'status': st.column_config.SelectboxColumn('Status', options=list(A.STATUSES),
                                                                      required=True),
                           'live': st.column_config.DateColumn('Live', format='YYYY-MM-DD', required=True),
                           'action': st.column_config.TextColumn('Action', required=True),
                           'id': st.column_config.NumberColumn('ID'), 'target': 'Target', 'owner': 'Owner',
                           'note': 'Note', 'effect': 'Effect'})
        changed = not edited[['action', 'status', 'owner', 'live', 'note']].equals(
            t[['action', 'status', 'owner', 'live', 'note']])
        if st.button('Save changes to the actions', disabled=not changed, key='fo_actions_save'):
            merged = [{**a, 'title': row['action'], 'status': row['status'], 'owner': row['owner'] or '',
                       'date': row['live'], 'note': row['note'] or ''}
                      for a, row in zip(logged, edited.to_dict('records'))]
            try:
                A.write(merged)
            except A.ActionError as e:
                st.error(str(e))
                return
            st.session_state['fo_actions_gen'] = gen + 1
            st.session_state['fo_action_flash'] = 'Actions saved.'
            st.rerun()
