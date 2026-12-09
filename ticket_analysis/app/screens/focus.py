"""Focus: the Mac themes or sub-themes to work on first, why they rank there, and what to do about them."""
from __future__ import annotations

import datetime as dt

import pandas as pd
import streamlit as st

from ... import labels as L
from ... import settings
from ...export.common import safe_filters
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
    """The earlier list Focus compares with, in days back (0: none), as last chosen; the Export screen reads it.
    Never chosen, it is last month's list whenever the loaded files or a kept list reach it."""
    v = st.session_state.get('focus_cmp')
    if v is None:
        # Not stored: a default is no choice to keep, and next month's files may not reach it.
        v = DEFAULT_COMPARE if _reachable(DEFAULT_COMPARE) else 0
    return v if v in F.COMPARE_DAYS else 0


DEFAULT_COMPARE = F.DEFAULT_COMPARE


def _reachable(days: int) -> bool:
    """The list `days` earlier can be ranked from the loaded files or read from a kept list."""
    win = st.session_state.get('window')
    if not win or state.data() is None:
        return False
    s, e = F.earlier_window(*win, days)
    if not F.uncovered_days(s, e, state.coverage()):
        return True
    filters = safe_filters(state.active_filters(), state.require_data())
    level = st.session_state.get('focus_by') or F.DEFAULT_LEVEL
    return F.from_kept(settings.read().get('kept_lists'), level, *win, days, filters,
                       state.current_rules().version)[0] is not None


def _kept(slot: str, by: str, days, fn):
    """fn(), kept in session state until the window, filters, rules, level, comparison or release baseline
    change: every click on this screen (a status, a log form, a card's popover) reruns it, and ranking the list
    and the earlier one were two thirds of a rerun at 50,000 tickets. New data drops the slots
    (state.DERIVED_KEYS)."""
    rules = state.current_rules()
    key = (tuple(st.session_state['window']), repr(sorted(state.filter_values().items())), rules.source,
           rules.version, by, days, release_impact.baseline_days(), repr(state.coverage()))
    hit = st.session_state.get(slot)
    if not (hit and hit[0] == key):
        hit = (key, fn())
        st.session_state[slot] = hit
    return hit[1]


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
                help='The list ranked on the same window moved back, from the loaded tickets with the same filters '
                     'and rules or, when they do not reach back that far, the list a findings report kept for that '
                     'window: each item says where it stood then, and items no longer on the list are named. '
                     + F.COMPARE_HELP)
    by = level()
    p = _kept('fo_ranked', by, None, lambda: F.focus(df, full, rules, end=e, ranges=state.coverage(), top=None,
                                                     by=by, baseline_days=release_impact.baseline_days()))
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
        before, when = _kept('fo_earlier', by, days, lambda: F.earlier(
            full, rules, s, e, days, state.coverage(), baseline_days=release_impact.baseline_days(), by=by))
        kept = ''
        if before is None:
            filters = safe_filters(state.active_filters(), state.require_data())
            before, kept = F.from_kept(settings.read().get('kept_lists'), by, s, e, days, filters, rules.version)
        if before is None:
            st.info(when + ' Or build the findings report on Export each month: its list is kept for this '
                           'comparison.')
        else:
            name = F.earlier_name(s, e, days)
            changes, left = F.compare(shown, p, before, days, kept=bool(kept), name=name)
            st.caption(f'Compared with {name}' + (
                f'. The loaded files do not reach back that far, so this is the list {state.md(kept)}.' if kept else
                f', ranked on {when} from the loaded tickets with the same filters and rules.'))
    if rules.theme_groups:
        lines = F.group_lines(shown, df[df['platform'] == 'macOS'], rules.theme_groups)
        st.caption('**Theme groups**  \n' + '  \n'.join(state.md(x) for x in lines))
    # Focus is the first screen after loading, so the warning Overview gives is repeated here.
    state.unclassified_warning()
    if not rules.playbook:
        st.info(F.NO_PLAYBOOK + ' To add one: open Rule tuning, tab Raw YAML, choose the file playbook, write or '
                'paste the plays (the shipped ticket_analysis/rules/playbook.yaml shows the format), click Apply YAML '
                'to draft, then Save rules.')
    with st.expander(f'How {F.LEVEL_NOUNS[by][1]} are ranked'
                     + (' and where suggestions come from' if rules.playbook else '')):
        st.write(F.SCORE_NOTE)
        st.write('For example, ' + F.score_example(p.iloc[0].to_dict()))
        st.write(F.release_note(release_impact.baseline_days()) + ' The baseline length is set on Release impact.')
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
    loaded = state.require_data()
    spot = F.spot_results(loaded, state.spot_marks())
    # The themes Spot-check can sample: it draws from tickets a keyword rule placed.
    checkable = set(loaded.loc[(loaded['platform'] == 'macOS') & loaded['theme_basis'].str.startswith('keyword'),
                               'theme'])
    rows = shown.to_dict('records')
    mine = {r['rank']: [a for a in logged if A.applies_to(a, r)] for r in rows}
    _glance(rows, changes, mine, left, F.earlier_name(s, e, days) if days else '')
    for r in rows:
        _card(r, bool(rules.playbook), changes.get((r['theme'], r['subtheme'] or '')),
              [(a, A.effect(mac_all, a, state.coverage())['text']) for a in mine[r['rank']]],
              owner=next((a['owner'] for a in reversed(logged) if a['owner']), ''),
              spot=F.spot_line(r['theme'], spot), checkable=r['theme'] in checkable)
    _back_to_card()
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
        state.drill_table(p[cols].assign(growth=pd.to_numeric(p['growth']), top_tag=p['top_tag'].map(L.tag_name)),
                          'fo_all_tbl', by,
                          row_fields=('theme',), pinned=('rank', 'theme', 'subtheme'))


def _suggestion(s: dict) -> str:
    out = (f'- **{state.md(s["source"])}** ({s["tickets"]:,} tickets). {state.md(s["text"])}' if s['source']
           else f'- {state.md(s["text"])}')
    return out + ''.join(f'\n    - **{name}:** {state.md(text)}' for name, text in F.details(s))


def _spot_check(theme: str) -> None:
    """Open Rule tuning's Spot-check with its sample drawn from this theme."""
    from . import rule_tuning
    st.session_state['spot_theme_value'] = theme
    st.session_state['spot_from'] = (st.session_state.get('page'), theme)
    st.session_state['rt_tab_value'] = rule_tuning.TABS[3]
    st.switch_page(st.session_state['pages']['rules'])


def _glance(rows: list[dict], changes: dict, logged: dict, left: list[str], name: str) -> None:
    """The list in a few lines above the cards, each linking to its card: ten cards run about 12,000 px, and the
    change since the earlier list (called name) and the items that left it were at the bottom."""
    lines = []
    for r in rows:
        word = F.change_word(changes.get((r['theme'], r['subtheme'] or '')))
        acts = [a['status'] for a in logged.get(r['rank']) or []]
        lines.append(f'{r["rank"]}. [{state.md(F.item(r))}](#fo-card-{r["rank"]}) · {r["tickets"]:,} tickets'
                     + (f' · {word}' if word else '')
                     + (f' · action: {acts[0]}' if len(acts) == 1 else
                        f' · {len(acts)} actions: {", ".join(acts)}' if acts else ''))
    with st.expander('The list at a glance', expanded=True):
        st.markdown('\n'.join(lines))
        if left:
            st.markdown(f'**No longer on the list** (on {name})\n\n'
                        + '\n'.join(f'- {state.md(x)}' for x in left))


def _set_status(action_id: int, key: str, title: str) -> None:
    try:
        A.set_status(action_id, st.session_state[key])
    except A.ActionError as e:
        st.session_state['fo_action_flash'] = f'Not saved: {e}'
        return
    # The table below shows the file as it was; a new key draws it again from the file.
    st.session_state['fo_actions_gen'] = st.session_state.get('fo_actions_gen', 0) + 1
    st.session_state['fo_action_flash'] = f'{state.md(title)}: status set to {st.session_state[key]}.'


def _from_card(rank: int) -> None:
    """Remember the card a drill leaves from, so the way back lands on it, not at the top of ten cards."""
    st.session_state['fo_return'] = rank


def _back_to_card() -> None:
    rank = st.session_state.pop('fo_return', None)
    if rank is None:
        return
    # The card may not be laid out yet, and Streamlit puts a page it switched to back at the top once the run
    # ends: look for the card for up to 4 s, then scroll to it again twice in the next second. No "<" in the
    # script: the HTML sanitizer drops a script whose text has "<" before a letter or digit.
    st.html(f'''<script>(function(){{let n=0;const go=()=>{{const el=document.getElementById('fo-card-{int(rank)}');
if(el){{const s=()=>el.scrollIntoView({{block:'start'}});s();setTimeout(s,300);setTimeout(s,900);}}
else if(40>n++){{setTimeout(go,100);}}}};go();}})();</script>''', unsafe_allow_javascript=True, width=1)


def _card(r: dict, has_playbook: bool, change: str | None = None, logged: list | None = None,
          owner: str = '', spot: str = '', checkable: bool = False) -> None:
    actions, checks = F.split(r['suggestions'])
    with st.container(border=True):
        # Where the list at the top links to and a way back from a drill scrolls to.
        st.html(f'<div id="fo-card-{int(r["rank"])}"></div>')
        # The score in a caption, not a column: a metric column cut a four-digit score on a narrow pane, and
        # stacked below 640 px it took a row of its own on every card.
        st.markdown(f'#### {r["rank"]}. {state.md(F.item(r))}')
        st.caption(f'Score {r["score"]:,.0f}' + (f' · {state.md(r["theme"])}' if r['subtheme'] else ''),
                   help=f'Tickets weighted by escalation, repeats and trend; see "How {F.LEVEL_NOUNS[level()][1]} '
                        'are ranked" above.')
        if change:
            st.markdown(':material/history: ' + state.md(change))
        st.markdown(state.md(r['why']) + '.')
        for i, (x, extra) in enumerate(zip(r['evidence'], r.get('evidence_open') or [{}] * len(r['evidence']))):
            if not extra:
                st.markdown(state.md(x) + '.')
                continue
            # A line on several missing tags opens those lacking the one lacked most, and says so.
            hint = (f'Opens the tickets that lack {L.tag_name(extra["lacks"])}, the expected tag lacked most, in the '
                    'explorer.' if 'lacks' in extra else 'Opens the tickets this line counts in the explorer.')
            # The figure's own tickets: the explorer drill adds the platform, as Focus counts Mac tickets only.
            if state.line_with_open(state.md(x) + '.', f'fo_ev_{r["rank"]}_{i}', hint):
                _from_card(r['rank'])
                state.drill(theme=r['theme'], subtheme=r['subtheme'] or None, platform='macOS', **extra)
        if spot:
            st.markdown(state.md(spot) + '.', help=F.SPOT_NOTE + '.')
        if r['drivers']:
            st.caption(f'{F.DRIVERS_LABEL}: ' + state.md(F.drivers_text(r['drivers'])))
        if actions:
            st.markdown('**Suggested actions**\n\n' + '\n'.join(_suggestion(s) for s in actions))
        if checks:
            st.markdown('**Our own setup to check**\n\n' + '\n'.join(_suggestion(s) for s in checks))
        if not r['suggestions'] and has_playbook:
            st.caption(F.NO_PLAY)
        for a, effect in logged or []:
            who = ', '.join(x for x in (a['owner'], f'live {a["date"]}' if a['date'] else '') if x)
            # The status beside its action, saved on change: marking an action done took a trip to the table at
            # the bottom of the page.
            with st.container(horizontal=True, vertical_alignment='center', gap='small', wrap=False):
                st.markdown(f':material/task_alt: **Action logged:** {state.md(a["title"])}'
                            + (f' ({state.md(who)})' if who else '') + '. ' + state.md(effect), width='stretch')
                key = f'fo_status_{r["rank"]}_{a["id"]}'
                st.session_state[key] = a['status']
                # A collapsed label is still the screen reader's name: "Status" alone did not say whose.
                st.selectbox(f'Status of {a["title"]}', list(A.STATUSES), key=key, label_visibility='collapsed',
                             width=140,
                             on_change=_set_status, args=(a['id'], key, a['title']),
                             help='Saved to local/actions.yaml when changed.')
        # A horizontal container sizes each button to its label; equal columns cut the labels on a narrow pane.
        # The two that go to another screen are tertiary, with a small gap: four bordered buttons needed 463 px in
        # a 436 px card at 800 px, and "Log action" wrapped alone.
        with st.container(horizontal=True, gap='xsmall', vertical_alignment='center'):
            if st.button(f'Open {r["tickets"]:,} tickets', key=f'fo_open_{r["rank"]}', icon=state.OPEN_ICON):
                _from_card(r['rank'])
                state.drill(theme=r['theme'], subtheme=r['subtheme'] or None)
            if st.button('Theme detail', key=f'fo_theme_{r["rank"]}', type='tertiary'):
                _from_card(r['rank'])
                theme_detail.open_theme(r['theme'], r['subtheme'] or None)
            # "theme" on a sub-theme's card: the sample is drawn from the whole theme.
            if checkable and st.button('Spot-check theme' if r['subtheme'] else 'Spot-check',
                                       key=f'fo_spot_{r["rank"]}', type='tertiary',
                                       help='Opens Rule tuning, Spot-check, with up to 30 of this theme\'s tickets '
                                            'that a keyword rule placed. Mark each right or wrong; the result shows '
                                            'here and in the findings report, snapshot and workbook.'):
                _from_card(r['rank'])
                _spot_check(r['theme'])
            with st.popover('Log action'):
                _log_form(r, owner)


def _log_form(r: dict, owner: str = '') -> None:
    """Record what was done about an item, so later runs can say whether its tickets fell. owner: the last one
    logged, as one team usually logs them all."""
    # Not clear_on_submit: a refused entry (no title, say) would come back empty. A new key empties it after a save.
    k = f'fo_act_{r["rank"]}_{st.session_state.get("fo_act_gen", 0)}'
    with st.form(k, border=False):
        st.caption(f'Logged for {state.md(F.item(r))}, in local/actions.yaml on this machine. Titles, owners and '
                   'notes go into the findings report and the workbook.')
        title = st.text_input('What was done', placeholder='Self Service item linked from the FileVault notice',
                              key=f'{k}_title')
        c = st.columns(2)
        when = c[0].date_input('Live on (or planned for)', value=dt.date.today(), format='YYYY-MM-DD',
                               key=f'{k}_date')
        status = c[1].selectbox('Status', A.STATUSES, index=0, key=f'{k}_status')
        owner = st.text_input('Owner (team)', value=owner, placeholder='Mac engineering', key=f'{k}_owner')
        note = st.text_area('Note', height=68, key=f'{k}_note')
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
            st.session_state['fo_act_gen'] = st.session_state.get('fo_act_gen', 0) + 1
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
        # A row can be deleted: an action logged twice or on the wrong item.
        st.caption('To delete an action, select its row, click the bin icon, then Save changes to the actions.')
        edited = st.data_editor(
            t, hide_index=True, key=f'fo_actions_{gen}', disabled=['id', 'target', 'effect'], num_rows='delete',
            column_config={'status': st.column_config.SelectboxColumn('Status', options=list(A.STATUSES),
                                                                      required=True),
                           'live': st.column_config.DateColumn('Live', format='YYYY-MM-DD', required=True),
                           'action': st.column_config.TextColumn('Action', required=True),
                           'id': st.column_config.NumberColumn('ID'), 'target': 'Target', 'owner': 'Owner',
                           'note': 'Note', 'effect': 'Effect'})
        cols = ['action', 'status', 'owner', 'live', 'note']
        # Matched by ID, not position: a deleted row moves every later one up.
        by_id = dict(zip(t['id'], logged))
        removed = [a for i, a in by_id.items() if i not in set(edited['id'])]
        same = t[t['id'].isin(edited['id'])][cols].reset_index(drop=True)
        changed = bool(removed) or not edited[cols].reset_index(drop=True).equals(same)
        if removed:
            with st.popover('Save changes to the actions', type='primary'):
                st.write(f'This deletes {len(removed)} logged action{"s" if len(removed) != 1 else ""} from '
                         'local/actions.yaml, and from the findings report and workbook: '
                         + state.md('; '.join(a['title'] for a in removed)) + '.')
                go = st.button('Delete and save', key='fo_actions_del')
        else:
            go = st.button('Save changes to the actions', disabled=not changed, key='fo_actions_save')
        if changed:
            st.caption(':material/edit_note: Not saved yet. Leaving Focus drops these edits; the status of an action '
                       'can also be set on its card, where it is saved at once.')
        if go:
            merged = [{**by_id[row['id']], 'title': row['action'], 'status': row['status'],
                       'owner': row['owner'] or '', 'date': row['live'], 'note': row['note'] or ''}
                      for row in edited.to_dict('records') if row['id'] in by_id]
            try:
                A.write(merged)
            except A.ActionError as e:
                st.error(str(e))
            else:
                st.session_state['fo_actions_gen'] = gen + 1
                st.session_state['fo_action_flash'] = 'Actions saved.'
                st.rerun()
        # Below Save, which belongs under the table it saves. The target first: a long title cut it off, and the
        # target is what opens.
        pick = st.container(horizontal=True, vertical_alignment='bottom')
        which = pick.selectbox('Open the tickets an action targets', range(len(logged)), key='fo_act_target',
                               format_func=lambda i: f'{t["id"].iloc[i]}. {t["target"].iloc[i]}: '
                                                     + _cut(logged[i]['title'], 40))
        if pick.button('Open its tickets', key='fo_act_open', icon=state.OPEN_ICON, disabled=changed,
                       help='Save or undo the edits in the table first: opening the explorer would drop them.'
                       if changed else None) and which is not None:
            a = logged[which]
            # The tag too, as A.targets counts them: without it the explorer listed every ticket of the theme.
            state.drill(theme=a['theme'], subtheme=a['subtheme'] or None, tag=a['tag'] or None, platform='macOS')


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n - 1].rstrip() + '…'
