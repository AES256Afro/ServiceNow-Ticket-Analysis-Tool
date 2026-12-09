"""Screen 7: edit rules, preview how many tickets move, save a new version, spot-check accuracy."""
from __future__ import annotations

import datetime as dt
import hashlib
import re
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

from ... import DEFAULT_RULES_DIR, settings
from ... import labels as L
from ...pipeline import coverage as CV
from ...pipeline import focus as F
from ...pipeline.rules import (OPTIONAL_FILES, VERSION_LINE, RulesError, append_to_list, comments_in_list,
                               history_notes, history_texts, history_versions, insert_subtheme, replace_list,
                               rules_from_texts, save_rules, set_version)
from ...pipeline.privacy import scrub_frame
from ...pipeline.run import analyze
from .. import state
from . import focus as focus_screen
from . import release_impact

FILES = ['themes', 'subthemes', 'tags', 'releases', 'mobile', 'playbook']
# What the Raw YAML tab offers for an optional file the rules folder does not have yet.
STARTERS = {'mobile': '# Themes for mobile tickets; the shipped ticket_analysis/rules/mobile.yaml shows the format.\n',
            'playbook': '# Plays for the Focus screen; the shipped ticket_analysis/rules/playbook.yaml shows the '
                        'format.\nplays: []\n'}
TABS = ['Keyword rules', 'Raw YAML', 'Preview impact and save', 'Spot-check', 'Coverage']
# What analyze() gives that Preview and Coverage read, kept per draft (_classified).
RULE_COLUMNS = ['platform', 'theme', 'theme_basis', 'theme_rule', 'subtheme', 'tags', 'mobile_theme', 'low_info']


def _draft() -> dict[str, str]:
    if 'draft_texts' not in st.session_state:
        st.session_state['draft_texts'] = dict(state.current_rules().texts)
    return st.session_state['draft_texts']


def _reset_editors() -> None:
    # Editor widgets keep their own edits; a new key makes them start again from the draft.
    st.session_state['editor_gen'] = st.session_state.get('editor_gen', 0) + 1


def forget_unapplied() -> None:
    """Drop editor text not yet applied: a save, a discard or a version loaded replaces the whole draft."""
    st.session_state.pop('raw_texts', None)
    st.session_state.pop('kw_unapplied', None)


def forget_draft() -> None:
    """Drop the draft, the text not applied to it and the copy kept for the next session: after a save, a discard
    or a switch to another rules folder."""
    st.session_state.pop('draft_texts', None)
    st.session_state.pop('kw_visit', None)
    forget_unapplied()
    _reset_editors()
    if st.session_state.pop('rt_draft_kept', None) or (settings.read().get('draft') or {}):
        settings.update(draft=None)


def _base(rules) -> str:
    return hashlib.sha256(repr(sorted(rules.texts.items())).encode()).hexdigest()[:16]


def _keep_draft(rules, draft: dict[str, str], changed: list[str]) -> None:
    """Write a draft that changes something to local/ (settings), so a closed tab or a browser refresh does not
    lose it; a draft back at the saved rules removes the copy this session wrote."""
    if changed:
        entry = {'dir': str(Path(rules.source).resolve()), 'base': _base(rules), 'version': rules.version,
                 'texts': draft, 'changed': changed}
        if st.session_state.get('rt_draft_kept') != entry:
            if settings.update(draft=entry | {'saved': f'{dt.datetime.now():%Y-%m-%d %H:%M}'}):
                st.session_state['rt_draft_kept'] = entry
            else:
                st.warning(state.md(settings.not_kept('The draft, for a refresh or the next session,')))
    elif st.session_state.pop('rt_draft_kept', None):
        settings.update(draft=None)


def _restore_offer(rules) -> None:
    """A draft kept from an earlier session against these same rules, offered until it is restored or dismissed,
    or a draft of this session's own replaces it."""
    if st.session_state.get('rt_restore_seen') or draft_changes():
        return
    kept = settings.read().get('draft')
    if not isinstance(kept, dict):
        return
    usable = (kept.get('dir') == str(Path(rules.source).resolve()) and kept.get('base') == _base(rules)
              and isinstance(kept.get('texts'), dict) and _changed(kept['texts'], rules))
    if not usable:
        # Made against other rules (a save since, or another folder): it would show as changes to them.
        if kept.get('dir') == str(Path(rules.source).resolve()):
            settings.update(draft=None)
        return
    box = st.container(border=True)
    box.write(f'A draft from {state.md(str(kept.get("saved", "an earlier session")))} was not saved. It changes '
              f'{", ".join(_changed(kept["texts"], rules))} in version {state.md(rules.version)}.')
    row = box.container(horizontal=True)
    if row.button('Restore the draft', type='primary', key='rt_restore'):
        st.session_state['draft_texts'] = dict(kept['texts'])
        st.session_state['rt_restore_seen'] = True
        _reset_editors()
        st.session_state['rt_tab_value'] = TABS[2]
        _flash('preview', 'Draft restored. Its impact is below.')
        st.rerun()
    if row.button('Discard it', key='rt_restore_discard'):
        st.session_state['rt_restore_seen'] = True
        settings.update(draft=None)
        st.rerun()


def unapplied() -> list[str]:
    """Files with text typed in an editor and not applied to the draft, as the save and discard messages name
    them."""
    gen = st.session_state.get('editor_gen', 0)
    out = [f'{n}.yaml (Raw YAML)' for n in st.session_state.get('raw_texts') or {}]
    kw = st.session_state.get('kw_unapplied')
    if kw and kw[0] == gen:
        out.insert(0, 'themes.yaml (keyword table)')
    return out


def draft_changes() -> list[str]:
    """Rule files the Rule tuning draft changes, for screens that would replace it."""
    if 'draft_texts' not in st.session_state:
        return []
    try:
        return _changed(st.session_state['draft_texts'], state.current_rules())
    except (RulesError, OSError):
        return []


def _kept_text(key: str, version: str, default: str) -> dict:
    """A text box refilled from its copy (the second way above state.VIEW_KEYS) while the rules version is the
    one it was typed for: a look at the explorer before saving kept neither the version name nor the note."""
    kept = st.session_state.get(f'{key}_value')
    st.session_state[key] = kept[1] if kept and kept[0] == version else default

    def back():
        st.session_state[f'{key}_value'] = (version, st.session_state[key])
    return {'key': key, 'on_change': back}


def _rows(df: pd.DataFrame) -> list[tuple]:
    return [tuple('' if pd.isna(v) else str(v) for v in r) for r in df.itertuples(index=False)]


def _flash(where: str, text: str) -> None:
    st.session_state['rt_flash'] = (where, text)


def _show_flash(where: str) -> None:
    # Under the button that caused it: the tabs are long, and a message above them is off screen.
    f = st.session_state.get('rt_flash')
    if f and f[0] == where:
        st.success(st.session_state.pop('rt_flash')[1])


def _show_problems(e: Exception) -> None:
    """A rules error as one line, or as a list when the check found several problems."""
    lines = [state.md(p) for p in str(e).splitlines() if p.strip()]
    st.error(lines[0] if len(lines) == 1 else
             'The rules check found these problems:\n\n' + '\n'.join(f'- {p}' for p in lines))


def _memo(slot: str, key, fn):
    """fn(), kept in session state under slot until key changes. Every widget on this screen reruns it, and a tab
    switch or a Spot-check mark would otherwise reclassify every ticket again. New data drops the slots
    (state.DERIVED_KEYS)."""
    hit = st.session_state.get(slot)
    if not (hit and hit[0] == key):
        try:
            hit = (key, fn())
        except RulesError as e:
            hit = (key, e)
        st.session_state[slot] = hit
    if isinstance(hit[1], RulesError):
        raise hit[1]
    return hit[1]


def _dropped_tags_note() -> str:
    """The sentence the save message adds when the reclassified data no longer has a tag the tag filter holds; the
    sidebar drops it on the next run."""
    df = state.data()
    if df is None:
        return ''
    left = state.tags_in(df)
    gone = [t for t in st.session_state.get(f'f_{state.TAG_FILTER[0]}') or [] if t not in left]
    if not gone:
        return ''
    return (f' No ticket carries {", ".join(state.md(t) for t in gone)} now, so the tag filter no longer '
            f'includes {"it" if len(gone) == 1 else "them"}.')


def _next_version(v: str) -> str:
    m = re.search(r'(\d+)$', v)
    return v[:m.start()] + str(int(m.group(1)) + 1) if m else f'{v}-1'


def classify(df: pd.DataFrame, draft: dict[str, str]) -> pd.DataFrame:
    """The rule columns of the loaded tickets classified with the draft."""
    # analyze() overwrites every derived column, so the loaded frame can go in as it is. Nothing here reads the
    # evidence snippets, which were three quarters of the time.
    new, _ = analyze(df, rules_from_texts(draft))
    return new[RULE_COLUMNS]


def _classified(df: pd.DataFrame, rules, draft: dict[str, str]) -> pd.DataFrame:
    # Preview and Coverage both read it; one classification per draft serves both.
    return _memo('rt_draft_frame', (rules.source, rules.version, sorted(draft.items())), lambda: classify(df, draft))


def preview(df: pd.DataFrame, draft: dict[str, str], new: pd.DataFrame | None = None):
    if new is None:
        new = classify(df, draft)
    moved = df['theme'] != new['theme']
    sub_moved = (~moved) & (df['subtheme'] != new['subtheme'])
    moves = pd.DataFrame({'from': df.loc[moved, 'theme'], 'to': new.loc[moved, 'theme']})
    flows = moves.value_counts().rename('tickets').reset_index()
    sample = pd.DataFrame({'Number': df.loc[moved, 'Number'], 'Short description': df.loc[moved, 'Short description'],
                           'from': df.loc[moved, 'theme'], 'to': new.loc[moved, 'theme'],
                           'new_basis': new.loc[moved, 'theme_basis']})
    old_tags = pd.Series([t for ts in df['tags'] for t in ts]).value_counts()
    new_tags = pd.Series([t for ts in new['tags'] for t in ts]).value_counts()
    # Per ticket, not only totals: a pattern edit can move a tag to other tickets and keep its count.
    gained, lost = Counter(), Counter()
    for old, new_t in zip(df['tags'], new['tags']):
        gained.update(set(new_t) - set(old))
        lost.update(set(old) - set(new_t))
    tag_delta = pd.DataFrame({'current': old_tags, 'draft': new_tags, 'tickets_gaining': pd.Series(gained, dtype=int),
                              'tickets_losing': pd.Series(lost, dtype=int)}).fillna(0).astype(int)
    tag_delta['change'] = tag_delta['draft'] - tag_delta['current']
    tag_delta = tag_delta[(tag_delta['tickets_gaining'] > 0) | (tag_delta['tickets_losing'] > 0)] \
        .rename_axis('tag').reset_index()
    # Changes the theme/tag summary does not show: a mobile.yaml or low-information edit only moves these.
    other = {'Mobile theme': int((df['mobile_theme'] != new['mobile_theme']).sum()),
             'No usable close note flag': int((df['low_info'] != new['low_info']).sum())}
    return int(moved.sum()), int(sub_moved.sum()), flows, sample, tag_delta, other


def _changed(draft: dict[str, str], rules) -> list[str]:
    """Rule files the draft changes. A version loaded from history differs from the live files in its version
    line alone, which is not a change; a file the draft lacks and the live rules have is one."""
    def norm(texts, n):
        # Both sides, so a live version line written unquoted or with a comment still equals its own copy.
        return set_version(texts[n], rules.version) if n in texts else None
    return [n for n in FILES if norm(draft, n) != norm(rules.texts, n)]


def _apply_draft(candidate: dict[str, str], where: str, flash: str, reset_editors: bool) -> None:
    try:
        rules_from_texts(candidate)
    except RulesError as e:
        _show_problems(e)
        return
    st.session_state['draft_texts'] = candidate
    if reset_editors:
        _reset_editors()
    # The next step is to see what the change does, so the preview tab opens with the message on top.
    st.session_state['rt_tab_value'] = TABS[2]
    _flash('preview', flash)
    st.rerun()


def render():
    st.title('Rule tuning')
    df = state.require_data()
    rules = state.current_rules()
    _restore_offer(rules)
    draft = _draft()
    gen = st.session_state.get('editor_gen', 0)
    changed = _changed(draft, rules)
    _keep_draft(rules, draft, changed)
    st.write(f'Current rules version **{state.md(rules.version)}** in `{rules.source}`. '
             + (f'Draft changes in: **{", ".join(changed)}**.' if changed else 'No draft changes.'))
    # Above the tabs, filled once the editors in them have run: typed text that is not in the draft is easy to
    # forget in a tab not in view, and a save or discard drops it.
    notice = st.container()

    # Keyed and refilled from a copy (the second way above state.VIEW_KEYS), so coming back from another screen
    # opens the same tab. Every tab is still drawn: a tab left undrawn would drop its editors' unapplied edits.
    st.session_state['rt_tab'] = st.session_state.get('rt_tab_value', TABS[0])
    t_kw, t_raw, t_prev, t_spot, t_cov = st.tabs(TABS, key='rt_tab', on_change=state.copy_back,
                                                 args=('rt_tab_value', 'rt_tab'))

    with t_kw:
        _keyword_tab(draft, gen)
    with t_raw:
        _raw_tab(draft, gen)
    with t_prev:
        _preview_tab(df, rules, draft, changed)
    with t_spot:
        _spot_check_tab(df, rules)
    with t_cov:
        _coverage_tab(df, rules, draft, changed)
    waiting = unapplied()
    if waiting:
        notice.caption(':material/edit_note: Typed and not applied to the draft yet: ' + ', '.join(waiting)
                       + '. Preview and Save use the draft without it.')


def _keyword_tab(draft: dict[str, str], gen: int) -> None:
    st.caption('Ordered rules, matched against the short description, then description + close notes. '
               'First match wins, so a specific rule must come before a broad one: a new row goes last unless its '
               'order number says otherwise, and a number already taken places it after that rule (give 2.5 to put '
               'it between 2 and 3). Tickets counts what each rule decides with the saved rules; a rule at 0 never '
               'wins. Applying rewrites only the keyword_rules list in themes.yaml; comments elsewhere stay.')
    try:
        th = yaml.safe_load(draft['themes'])
        # Named columns, so an empty rule list still gives an editor that can take new rows.
        kw = pd.DataFrame(th['keyword_rules'], columns=['theme', 'pattern'])
    except (yaml.YAMLError, KeyError, TypeError) as e:
        st.error(f'themes.yaml in the draft cannot be read: {e}. Fix it in the Raw YAML tab or discard the draft.')
        th, kw = None, pd.DataFrame(columns=['theme', 'pattern'])
    kw.insert(0, 'order', range(1, len(kw) + 1))
    kw['tickets'] = _rule_counts(kw)
    # Edits not applied yet are kept (the first way above state.VIEW_KEYS): the editor's own state goes when
    # another screen opens. Each visit starts a new editor from them, so no edit is applied to them twice.
    visit = st.session_state.get('kw_visit')
    if visit is None or visit[0] != gen or st.session_state.get('page_changed'):
        kept = st.session_state.get('kw_unapplied')
        visit = (gen, visit[1] + 1 if visit else 0, kept[1] if kept and kept[0] == gen else kw)
        st.session_state['kw_visit'] = visit
    ed = st.data_editor(visit[2], num_rows='dynamic', width='stretch', key=f'kw_editor_{gen}_{visit[1]}',
                        disabled=['tickets'],
                        column_config={'order': st.column_config.NumberColumn(step=0.5, format='%g'),
                                       'tickets': st.column_config.NumberColumn(
                                           'Tickets', width='small', help='Tickets whose theme this rule decides with '
                                           'the saved rules. Blank for a rule the saved rules do not have.'),
                                       'theme': st.column_config.TextColumn(width='medium'),
                                       'pattern': st.column_config.TextColumn(width='large')})
    if _rows(ed) != _rows(kw):
        st.session_state['kw_unapplied'] = (gen, ed)
        st.caption('Not applied yet. Click Apply keyword rules to draft to add this to the draft.')
    else:
        st.session_state.pop('kw_unapplied', None)
        # The tickets behind a count, to see what a rule catches that it should not. The saved rules decided them,
        # so only rules of the saved set are offered, numbered as the explorer's Keyword rule filter numbers them.
        saved = state.current_rules().themes.get('keyword_rules') or []
        number = {(r.get('theme'), r.get('pattern')): i for i, r in enumerate(saved, 1)}
        offer = [(number[(t, pt)], t, pt, n) for t, pt, n in zip(kw['theme'], kw['pattern'], kw['tickets'])
                 if (t, pt) in number and n]
        if offer:
            pick = st.container(horizontal=True, vertical_alignment='bottom')
            which = pick.selectbox('Open the tickets a rule decides', range(len(offer)), key='kw_open_pick',
                                   format_func=lambda i: f'rule {offer[i][0]} (saved rules): {offer[i][1]}, '
                                                         f'{offer[i][3]:,} tickets')
            if pick.button('Open', key='kw_open', icon=state.OPEN_ICON) and which is not None:
                # All loaded tickets, as the count beside the rule is: the window would show fewer.
                state.drill(rule=offer[which][0], all_loaded=True)
    if st.button('Apply keyword rules to draft', disabled=th is None, shortcut='Alt+K'):
        ed = ed.drop(columns='tickets').dropna(subset=['theme', 'pattern'])
        ed = ed.sort_values('order', kind='stable')
        th['keyword_rules'] = [{'theme': r.theme, 'pattern': r.pattern} for r in ed.itertuples()]
        text = replace_list(draft['themes'], 'keyword_rules', th['keyword_rules'])
        whole = text is None
        lost = 0 if whole else comments_in_list(draft['themes'], 'keyword_rules')
        if whole:
            text = yaml.safe_dump(th, sort_keys=False, allow_unicode=True, width=200)
        # The raw editor shows themes.yaml, which this rewrote; a new key makes it read the new text, and text
        # typed there for themes.yaml and not applied would undo the rules just applied.
        dropped = st.session_state.get('raw_texts', {}).pop('themes', None) is not None
        _apply_draft(dict(draft, themes=text), 'kw', 'Draft updated: keyword rules. Its impact is below.'
                     + (' themes.yaml was written out whole, without its comments: its keyword_rules list could not '
                        'be replaced on its own.' if whole else '')
                     + (f' {lost} comment line{"s" if lost != 1 else ""} between the rules could not be kept; '
                        'comments above the list and elsewhere in the file stay.' if lost else '')
                     + (' Text typed for themes.yaml in Raw YAML and not applied was dropped, since the keyword '
                        'table rewrote that file.' if dropped else ''), reset_editors=True)
    _show_flash('kw')


def _rule_counts(kw: pd.DataFrame) -> list:
    return rule_counts(state.current_rules().themes.get('keyword_rules') or [], state.data()['theme_rule'], kw)


def rule_counts(saved: list[dict], theme_rule: pd.Series, kw: pd.DataFrame) -> list:
    """Tickets each keyword rule decides with the saved rules (theme_rule), matched to the rows by theme and
    pattern, so a reordered or edited table still shows the count of each saved rule."""
    counts = theme_rule.value_counts()
    by_rule = {(r.get('theme'), r.get('pattern')): int(counts.get(i, 0)) for i, r in enumerate(saved, 1)}
    return [by_rule.get((t, pt)) for t, pt in zip(kw['theme'], kw['pattern'])]


def add_release(rel: dict) -> str:
    """Add a release to releases.yaml in the draft and open the preview: the way to keep a custom date from
    Release impact, which Focus and the exports then measure too. Returns a problem, or '' when added."""
    draft = _draft()
    entry = {'name': rel['name'], 'start': rel['start'], 'rollout_business_days': int(rel['rollout_business_days'])}
    text = append_to_list(draft['releases'], 'releases', entry)
    if text is None:
        try:
            doc = yaml.safe_load(draft['releases']) or {}
            doc['releases'] = list(doc.get('releases') or []) + [entry]
        except (yaml.YAMLError, TypeError, AttributeError) as e:
            return f'releases.yaml in the draft cannot be read ({e}); fix it on Rule tuning first'
        text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=200)
    try:
        rules_from_texts(dict(draft, releases=text))
    except RulesError as e:
        return str(e)
    st.session_state['draft_texts'] = dict(draft, releases=text)
    st.session_state.get('raw_texts', {}).pop('releases', None)
    _reset_editors()
    st.session_state['rt_tab_value'] = TABS[2]
    _flash('preview', f'Draft updated: {state.md(rel["name"])} added to releases.yaml, starting {rel["start"]} with '
                      f'{entry["rollout_business_days"]} rollout business days. Save the rules to keep it.')
    return ''


def _with_version_of(themes: str, text: str) -> str:
    """text carrying themes.yaml's version line, so the rule files agree on version (a draft loaded from history
    included)."""
    m = VERSION_LINE.search(themes)
    if not m:
        return text
    line = m.group(0)
    return VERSION_LINE.sub(lambda _: line, text, count=1) if VERSION_LINE.search(text) else f'{line}\n{text}'


def _raw_tab(draft: dict[str, str], gen: int) -> None:
    # Keyed: the label of a file changes once it is applied, which would otherwise reset the choice to themes.
    # Refilled from a copy (the second way above state.VIEW_KEYS), so a look at another screen keeps the file.
    st.session_state['rt_raw_file'] = st.session_state.get('rt_raw_file_value', FILES[0])
    name = st.selectbox('File', FILES, format_func=lambda n: n if n in draft else f'{n} (not in the rules yet)',
                        key='rt_raw_file', on_change=state.copy_back, args=('rt_raw_file_value', 'rt_raw_file'))
    value = draft[name] if name in draft else _with_version_of(draft.get('themes', ''), STARTERS[name])
    # Text typed and not applied is kept per file (the first way above state.VIEW_KEYS): looking up a theme or tag
    # in another file, or another screen, drops the text area's own state.
    kept = st.session_state.setdefault('raw_texts', {})
    txt = st.text_area(f'{name}.yaml', value=kept.get(name, value), height=480, key=f'raw_{name}_{gen}')
    if txt != value:
        kept[name] = txt
        st.caption('Not applied yet. Click Apply YAML to draft to add this to the draft.')
    else:
        kept.pop(name, None)
    if st.button('Apply YAML to draft', shortcut='Alt+Y'):
        # The editors already show what was applied, so they keep their keys.
        _apply_draft(dict(draft, **{name: txt}), 'raw', f'Draft updated: {name}.yaml. Its impact is below.',
                     reset_editors=False)
    _show_flash('raw')


def _preview_tab(df: pd.DataFrame, rules, draft: dict[str, str], changed: list[str]) -> None:
    _show_flash('preview')
    invalid = False
    if not changed:
        st.info('Edit the draft in the first two tabs, then preview here.')
    else:
        try:
            with st.spinner('Classifying the loaded tickets with the draft…'):
                moved, sub_moved, flows, sample, tag_delta, other = _memo(
                    'rt_preview', (rules.source, rules.version, sorted(draft.items())),
                    lambda: preview(df, draft, _classified(df, rules, draft)))
        except RulesError as e:
            # Save stays off, but Discard and the earlier versions stay in reach: a draft no rule check accepts
            # (an earlier version with the current playbook, say) must not leave only the Raw YAML tab.
            _show_problems(e)
            invalid = True
    if changed and not invalid:
        # Two rows: five across cut the longer labels at laptop widths with the sidebar open.
        c = st.columns(3) + st.columns(2)
        c[0].metric('Tickets that change theme', f'{moved:,}', f'{moved / len(df):.1%} of loaded tickets',
                    delta_color='off', delta_arrow='off')
        c[1].metric('Sub-theme changes only', f'{sub_moved:,}',
                    help='Tickets whose theme stays and whose sub-theme changes.')
        c[2].metric('Tags that change', len(tag_delta),
                    help='Tags whose count changes or that move to other tickets.')
        for col, (what, n) in zip(c[3:], other.items()):
            col.metric(f'{what} changes', f'{n:,}')
        if moved:
            st.subheader('Moves between themes')
            st.caption('Select a row to list every ticket of that move below.')
            ev = state.table(flows, on_select='rerun', selection_mode='single-row', key='rt_flows')
            rows = ev.selection.rows if ev and ev.selection else []
            pick = flows.iloc[rows[0]] if rows and rows[0] < len(flows) else None
            if pick is None:
                st.subheader('Sample of moved tickets')
                shown = sample.sample(min(25, len(sample)), random_state=1)
                st.caption(f'{len(shown):,} of the {len(sample):,} moved tickets, picked at random.')
            else:
                st.subheader(state.md(f'{pick["from"]} → {pick["to"]}'))
                shown = sample[(sample['from'] == pick['from']) & (sample['to'] == pick['to'])]
                st.caption(f'All {len(shown):,} tickets of this move, of the {len(sample):,} moved tickets.')
            state.table(shown.assign(new_basis=shown['new_basis'].map(L.basis)))
            # Read with the saved rules in the explorer, so a move that looks wrong can be read in full.
            known = [n for n in shown['Number'] if n]
            if known and st.button(f'Open these {len(known):,} tickets' if len(known) != 1 else 'Open this ticket',
                                   key='rt_open_moved', icon=state.OPEN_ICON,
                                   help='In the explorer, with their full text; it shows the saved rules\' themes.'):
                state.drill(numbers=known, all_loaded=True)
        if len(tag_delta):
            st.subheader('Tag changes')
            state.table(tag_delta)
        if 'playbook' in changed:
            _playbook_preview(rules, draft, changed)
    st.divider()
    st.subheader('Save as a new version')
    if Path(state.rules_dir()).resolve() == Path(DEFAULT_RULES_DIR).resolve():
        st.caption("These are the shipped rules in the project folder. Keep your organization's rules in a folder "
                   'of your own: copy ticket_analysis/rules elsewhere, choose it under Load data, Rules, then save '
                   'there.')
    c1, c2 = st.columns([1, 2])
    ver = c1.text_input('New version', **_kept_text('rt_ver', rules.version, _next_version(rules.version)))
    if state.example_rules():
        c1.caption('A version that starts with example- keeps the example-rules notice on every screen and export.')
    # Tied to the version, so the note starts empty again once a save moves the version on.
    note = c2.text_input('What changed and why', **_kept_text('rt_note', rules.version, ''))
    # Side by side and sized to their labels, as every other button row: in half columns Discard sat mid-page.
    b1 = b2 = st.container(horizontal=True)
    waiting = unapplied()
    go = False
    if not waiting:
        go = b1.button('Save rules', type='primary', disabled=not changed or invalid, shortcut='Alt+S')
    else:
        with b1.popover('Save rules', type='primary', disabled=not changed or invalid):
            st.write('Text typed in ' + ', '.join(waiting) + ' is not applied to the draft, so it is not saved and '
                     'is dropped. Apply it first to save it with the draft.')
            go = st.button('Save without it', key='rt_save_anyway')
    if go:
        try:
            with st.spinner('Saving the rules and classifying the loaded data again…'):
                new = save_rules(draft, state.rules_dir(), ver, note, base_version=rules.version)
                st.session_state['rules'] = new
                forget_draft()
                state.reanalyze()
            _flash('save', f'Saved version {state.md(new.version)}; data reclassified. Previous version kept in '
                           'history.' + _dropped_tags_note())
            st.rerun()
        except RulesError as e:
            _show_problems(e)
    with b2.popover('Discard draft', disabled=not (changed or waiting)):
        # A popover stays open after the discard reruns the screen, with nothing left to name.
        if not (changed or waiting):
            st.write('Nothing to discard: the draft is the saved rules.')
        else:
            st.write(f'Discard {_draft_parts(changed, waiting)}? The saved rules stay as they are.')
        if (changed or waiting) and st.button('Yes, discard the draft', key='rt_discard'):
            forget_draft()
            _flash('save', 'Draft discarded.')
            st.rerun()
    _show_flash('save')
    hist = history_versions(state.rules_dir())
    if hist:
        notes = history_notes(state.rules_dir())
        h1, h2 = st.columns([2, 1], vertical_alignment='bottom')
        # Newest first, with the date and the note it was saved with: a rollback is usually to a recent version.
        old = h1.selectbox('Earlier version', hist[::-1], format_func=lambda v: _version_label(v, notes),
                           help='Archived in rules/history when a newer version was saved.')
        waiting = unapplied()
        if not (changed or waiting):
            go = h2.button('Load this version into the draft',
                           help='Preview it here, then save it under a new version name to roll back.')
        else:
            # Same step as Discard: the draft and the text not applied go, and nothing brings them back.
            with h2.popover('Load this version into the draft',
                            help='Preview it here, then save it under a new version name to roll back.'):
                st.write(f'Replace {_draft_parts(changed, waiting)} with version {state.md(old)}?')
                go = st.button('Yes, load it', key='rt_load_version')
        if go:
            try:
                texts = history_texts(state.rules_dir(), old)
            except (RulesError, OSError) as e:
                st.error(f'Version {old} could not be read: {e}')
            else:
                # An optional file added after that version (the playbook, for every version before it) is kept:
                # saving the rollback would otherwise delete it, and nothing in the app could bring it back.
                kept = [n for n in OPTIONAL_FILES if n not in texts and n in rules.texts]
                for n in kept:
                    texts[n] = _with_version_of(texts['themes'], rules.texts[n])
                st.session_state['draft_texts'] = texts
                st.session_state.pop('kw_visit', None)
                _reset_editors()
                forget_unapplied()
                _flash('history', f'Version {old} loaded into the draft.' + (
                    f' It has no {" or ".join(f"{n}.yaml" for n in kept)}, so the current one is kept.'
                    if kept else '') + (f' Your draft changes to {", ".join(changed)} were replaced.'
                                        if changed else ''))
                st.rerun()
        _show_flash('history')


def _draft_parts(changed: list[str], waiting: list[str]) -> str:
    return ' and '.join(([f'the draft changes to {", ".join(changed)}'] if changed else [])
                        + ([f'the text not applied in {", ".join(waiting)}'] if waiting else []))


def _version_label(v: str, notes: dict) -> str:
    saved, note = notes.get(v, ('', ''))
    return ' · '.join([v] + [x for x in (saved, note[:50] + ('…' if len(note) > 50 else '')) if x])


def _playbook_preview(rules, draft: dict[str, str], changed: list[str]) -> None:
    """Which ranked items each new or changed play fits and shows on, ranked as on the Focus screen. Plays
    otherwise show only after a save, and one at the end of the file can be crowded out without a word."""
    st.subheader('Focus suggestions')
    by, top = focus_screen.level(), focus_screen.top_n()
    other = [n for n in changed if n != 'playbook']
    st.caption(f'As Focus ranks them: the top {top} {F.level_noun(by, top)} in the analysis window, with the sidebar '
               'filters' + (f' and the saved classification (the draft changes to {", ".join(other)} reach Focus '
                            'after saving)' if other else '') + '.')
    df = state.filtered()
    if df.empty:
        st.info('No tickets in the analysis window and the sidebar filters, so Focus ranks nothing.')
        return
    draft_rules = rules_from_texts(draft)
    old = (rules.playbook or {}).get('plays') or []
    new = (draft_rules.playbook or {}).get('plays') or []
    added, removed = [p for p in new if p not in old], [p for p in old if p not in new]
    window, baseline = st.session_state['window'], release_impact.baseline_days()
    key = (rules.source, rules.version, sorted(draft.items()), window, tuple(state.active_filters()), by, top,
           baseline)
    fits, changes = _memo('rt_focus_preview', key, lambda: F.playbook_changes(
        df, state.filtered(use_window=False), draft_rules, rules.playbook, added, end=window[1],
        ranges=state.coverage(), baseline_days=baseline, top=top, by=by))
    if added:
        state.table(pd.DataFrame([
            {'play': str(p.get('name')), 'kind': p.get('kind', 'action'),
             'shown_on': ', '.join(i for i, shown in hits if shown) or 'none',
             'fits_but_not_shown': ', '.join(i for i, shown in hits if not shown)}
            for p, hits in zip(added, fits)]))
        if any(not shown for hits in fits for _, shown in hits):
            st.caption(f'Fits but not shown: plays earlier in the file already fill that item\'s {F.MAX_ACTIONS} '
                       f'actions or {F.MAX_CHECKS} checks. Move the play up to show it.')
        if not any(fits):
            st.caption(f'None of these plays fits the top {top} {F.level_noun(by, top)}.')
    if removed:
        st.write('Saved plays this draft changes or removes: '
                 + state.md(', '.join(str(p.get('name')) for p in removed)) + '.')
    if changes:
        with st.expander(f'Suggestions that change on {len(changes)} of the top {top} {F.level_noun(by, top)}'):
            for name, dropped, added_texts in changes:
                lines = ([f'- Added: {state.md(t)}' for t in added_texts]
                         + [f'- Dropped: {state.md(t)}' for t in dropped]) or ['- Same suggestions in another order']
                st.markdown(f'**{state.md(name)}**\n\n' + '\n'.join(lines))
    else:
        st.caption(f'The suggestions on the top {top} {F.level_noun(by, top)} stay the same.')


MARKS = ['unmarked', 'right', 'wrong']


def _mark_all(cards: list, mark: str | None) -> None:
    """Mark every unmarked card of this sample (mark), or clear every mark on it (None). Written here, since
    the next run starts from the marks it sets and would see nothing new to keep."""
    kept = st.session_state['spot_marks']
    for key, judged in cards:
        if mark is None or st.session_state.get(key, kept.get(judged, 'unmarked')) == 'unmarked':
            st.session_state[key] = kept[judged] = mark or 'unmarked'
    state.keep_marks({k: v for k, v in kept.items() if v != 'unmarked'})


def _spot_check_tab(df: pd.DataFrame, rules) -> None:
    st.caption('30 random Mac tickets whose theme a keyword rule decided. Mark each one right or wrong; accuracy is '
               'the share marked right of those you marked. Use this on real data, where no one has checked the '
               'themes before. '
               f'This judges the saved rules, version {state.md(rules.version)}: a draft change shows here once it '
               'is saved. Marks are kept in the project .cache folder and count whenever the ticket is loaded with the '
               'theme it was judged with, next month\'s export included; each theme\'s result shows on its Focus card '
               'and in the findings report, snapshot and workbook built here.')
    # Seeded from copies (see state.VIEW_KEYS): Streamlit drops a radio's state on a run that does not draw it, so
    # another sample or another screen would lose the marks.
    seed = st.number_input('Sample number', 0, 10_000, st.session_state.get('spot_seed_value', 1), key='spot_seed',
                           help='Another number draws another 30 tickets. The marks on every sample are kept.')
    st.session_state['spot_seed_value'] = seed
    kept = state.spot_marks()
    before = dict(kept)
    pool = df[(df['platform'] == 'macOS') & df['theme_basis'].str.startswith('keyword')]
    themes = ['All themes'] + sorted(pool['theme'].unique(), key=str.casefold)
    saved_theme = st.session_state.get('spot_theme_value')
    theme = st.selectbox('Theme', themes, index=themes.index(saved_theme) if saved_theme in themes else 0,
                         key='spot_theme', help='Draw the sample from one theme, to judge the rules behind it.')
    st.session_state['spot_theme_value'] = theme
    came = st.session_state.get('spot_from')
    origin = (st.session_state.get('pages') or {}).get(came[0]) if came and came[1] == theme else None
    if origin:
        st.page_link(origin, label=f'Back to {origin.title}', icon=':material/arrow_back:')
    if theme != 'All themes':
        pool = pool[pool['theme'] == theme]
    marks, s, cards = {}, None, []
    if pool.empty:
        st.info('No keyword-classified tickets.')
    else:
        s = pool.sample(min(30, len(pool)), random_state=int(seed))
        for idx, r in s.iterrows():
            # Keyed by row, not Number: blank numbers are kept, and two of them would share a key.
            with st.container(border=True):
                a, b = st.columns([3, 1])
                rule = f', keyword rule {r["theme_rule"]}' if r['theme_rule'] else ''
                a.markdown(f'**{state.md(r["Number"] or "(no number)")}** · {state.md(r["Short description"])}'
                           f'  \n→ **{state.md(r["theme"])}** / {state.md(r["subtheme"])} '
                           f'({L.basis(r["theme_basis"])}{rule})')
                with a.expander('Description and close notes'):
                    st.text(f'{r["Description"]}\n\nClose notes: {r["Close notes"]}')
                # Not the row label, a position that other loaded files give another ticket: the mark judged this
                # ticket's classification, which next month's export carries again.
                judged = (r['Number'], r['Short description'], r['theme'], r['subtheme'])
                key = f'spot_{rules.version}_{seed}_{idx}'
                cards.append((key, judged))
                # A collapsed label is still the screen reader's name: "Mark" alone did not say which ticket.
                marks[idx] = kept[judged] = b.radio(f'Mark for {r["Number"] or "the ticket above"}', MARKS, key=key,
                                                    label_visibility='collapsed',
                                                    index=MARKS.index(kept.get(judged, 'unmarked')))
        # Most cards are right: mark the wrong ones, then the rest in one click.
        row = st.container(horizontal=True)
        row.button('Mark the unmarked ones right', on_click=_mark_all, args=(cards, 'right'),
                   disabled='unmarked' not in marks.values(), shortcut='Alt+M')
        # Asked first: one click wiped the marks with no way back.
        n = sum(v != 'unmarked' for v in marks.values())
        with row.popover('Clear the marks on this sample', disabled=not n):
            st.write(f'Clear the {n} mark{"s" if n != 1 else ""} on this sample? Marks on other samples stay.')
            st.button('Yes, clear them', key='spot_clear', on_click=_mark_all, args=(cards, None))
    # Only real marks: every card drawn adds an "unmarked" entry, and a look at a sample is not worth a file.
    marked = {k: v for k, v in kept.items() if v != 'unmarked'}
    if marked != {k: v for k, v in before.items() if v != 'unmarked'}:
        state.keep_marks(marked)
    right = sum(v == 'right' for v in marks.values())
    wrong = sum(v == 'wrong' for v in marks.values())
    # Every kept mark on a loaded ticket, on any sample: one sample of 30 is too few to judge the rules by. The
    # store also holds marks on tickets of months no longer loaded.
    every = F.loaded_marks(df, kept)
    if not every:
        return
    others = len(every) > right + wrong
    c = st.columns(2)
    # One wording under every figure: "30 of 30 marked" beside "29 of 30 marked right" counted different things.
    if right + wrong:
        c[0].metric('This sample', f'{right / (right + wrong):.0%}', f'{right} right of {right + wrong} marked',
                    delta_color='off', delta_arrow='off',
                    help=f'{right + wrong} of the {len(marks)} tickets on screen are marked.')
    # For one theme, the figure its Focus card shows: every sample's marks on tickets that still carry the theme.
    mine = F.spot_results(df, kept).get(theme) if theme != 'All themes' else None
    if mine:
        c[1].metric('This theme, every sample', f'{mine[0] / mine[1]:.0%}', f'{mine[0]} right of {mine[1]} marked',
                    delta_color='off', delta_arrow='off',
                    help='As its Focus card and the exports count it. ' + F.SPOT_NOTE + '.')
    elif others:
        all_right = sum(v == 'right' for v in every.values())
        c[1].metric('All samples', f'{all_right / len(every):.0%}', f'{all_right} right of {len(every)} marked',
                    delta_color='off', delta_arrow='off',
                    help='Every kept mark on a loaded ticket, on any sample number or rules version.')
    wrong_ids = [s.at[k, 'Number'] or '(no number)' for k, v in marks.items() if v == 'wrong']
    if wrong_ids:
        row = st.container(horizontal=True, vertical_alignment='center')
        row.write('Marked wrong: ' + state.md(', '.join(wrong_ids)))
        known = [n for n in wrong_ids if n != '(no number)']
        if known and row.button(f'Open {len(known)} ticket{"s" if len(known) != 1 else ""}', key='spot_open_wrong',
                                icon=state.OPEN_ICON):
            state.drill(numbers=known, all_loaded=True)
    # Again by the results: after marking 30 cards the link at the top is about 5,000 px up.
    if origin:
        st.page_link(origin, label=f'Back to {origin.title}', icon=':material/arrow_back:')
    keep = st.checkbox('Keep ticket numbers and descriptions in the CSV', value=False,
                       help='Needed to trace a mark back to its ticket. The file name then says '
                            'UNSCRUBBED; keep it on this machine.')
    # The rules and the loaded dates in the names, as on the other downloads: marks from two months differ.
    tail = f'_{df["Created"].min():%Y-%m-%d}_{df["Created"].max():%Y-%m-%d}'
    tail = tail + ('_UNSCRUBBED' if keep else '')
    if right + wrong:
        res = s[['Number', 'Short description', 'theme', 'subtheme', 'theme_basis']].assign(mark=pd.Series(marks))
        data, name = state.csv_export(res if keep else scrub_frame(res),
                                      f'spot_check_{rules.version}_seed{int(seed)}{tail}.csv')
        st.download_button('Download marks as CSV', data, name, 'text/csv')
    if others:
        res = pd.DataFrame([{'Number': k[0], 'Short description': k[1], 'theme': k[2], 'subtheme': k[3], 'mark': v}
                            for k, v in every.items()])
        data, name = state.csv_export(res if keep else scrub_frame(res),
                                      f'spot_check_all_marks_{rules.version}{tail}.csv')
        st.download_button('Download all marks as CSV', data, name, 'text/csv')


def _coverage_tab(df: pd.DataFrame, rules, draft: dict[str, str], changed: list[str]) -> None:
    cur, cols = rules, df
    if changed:
        try:
            # Parsed once per draft: the rules check reads every file, half of a rerun at 50,000 tickets.
            cur = _memo('rt_draft_rules', (rules.source, rules.version, sorted(draft.items())),
                        lambda: rules_from_texts(draft))
            cols = _classified(df, rules, draft)
        except RulesError:
            cur, cols = rules, df
            st.warning('The rules check refuses the draft (Preview impact and save says why), so this is for the '
                       'saved rules.')
    st.caption('Every loaded Mac ticket, classified with '
               + ('the draft' if cur is not rules else 'the saved rules')
               + '; the window and sidebar filters do not apply here. A theme\'s catch-all sub-theme is the one its tickets end in when no other sub-theme rule matches '
                 '(a \'.*\' rule, or Unspecified when the theme has none). Mobile tickets are left out: their themes '
                 'come from mobile.yaml and their sub-theme is the device type.')
    un = cur.themes['unclassified_theme']
    catch = CV.catch_all(cur.subthemes)
    mac = cols[cols['platform'] == 'macOS']
    if mac.empty:
        st.info('No Mac tickets are loaded.')
        return
    tbl = CV.table(cols, un, catch)
    n = len(mac)
    counts = {'Placed by Category 3': int(tbl['by_category'].sum()),
              'Placed by a keyword rule': int(tbl['by_keyword'].sum()),
              'No rule matched': int((mac['theme'] == un).sum()),
              'In a catch-all sub-theme': int(tbl['in_catch_all'].sum())}
    helps = {'No rule matched': f'Their theme is {un}.',
             'In a catch-all sub-theme': 'Tickets with a theme but none of its specific sub-theme rules matched.'}
    # Two rows: five across cut the labels at laptop widths with the sidebar open.
    c = st.columns(3) + st.columns(2)
    c[0].metric('Loaded Mac tickets', f'{n:,}')
    for col, (what, k) in zip(c[1:], counts.items()):
        col.metric(what, f'{k:,}', f'{k / n:.0%} of loaded Mac tickets', delta_color='off', delta_arrow='off',
                   help=helps.get(what))
    # The catch-all first: at laptop widths the columns after the theme's are scrolled out of view.
    show = tbl.assign(share=(100 * tbl['in_catch_all'] / tbl['tickets']).round().astype(int))[
        ['theme', 'in_catch_all', 'share', 'catch_all', 'tickets', 'by_category', 'by_keyword']].rename(columns={
            'theme': 'Theme', 'tickets': 'Tickets', 'by_category': 'By Category 3', 'by_keyword': 'By keyword rule',
            'catch_all': 'Catch-all sub-theme', 'in_catch_all': 'In the catch-all', 'share': 'Share in catch-all'})
    state.table(show, column_config={'Share in catch-all': st.column_config.NumberColumn(format='%d%%')})

    st.subheader('Phrases these tickets share')
    n_of = {un: counts['No rule matched']} | dict(zip(tbl['theme'], tbl['in_catch_all']))
    gaps = [t for t in [un] + tbl['theme'].tolist() if n_of[t] >= CV.MIN_TICKETS]
    if not gaps:
        st.info(f'No theme has {CV.MIN_TICKETS} or more tickets in its catch-all sub-theme, and fewer than '
                f'{CV.MIN_TICKETS} matched no rule.')
        return
    # Keyed and refilled from a copy (the second way above state.VIEW_KEYS), so a look at the tickets keeps it.
    kept = st.session_state.get('cov_gap_value')
    st.session_state['cov_gap'] = kept if kept in gaps else gaps[0]
    which = st.selectbox('Tickets to look at', gaps, key='cov_gap', on_change=state.copy_back,
                         args=('cov_gap_value', 'cov_gap'),
                         format_func=lambda t: f'No rule matched: {n_of[t]:,} tickets' if t == un else
                         f'{t}: {n_of[t]:,} tickets in its catch-all, {catch.get(t, CV.UNSPECIFIED)}')
    rows = CV.gap(cols, which, un, catch)
    texts = df.loc[rows, 'Short description']
    found = _memo('rt_phrases', (rules.source, rules.version, sorted(draft.items()) if cur is not rules else None,
                                 which), lambda: CV.phrases(texts))
    if not found:
        st.info(f'No phrase is in {CV.MIN_TICKETS} or more of these {len(rows):,} tickets\' short descriptions.')
        return
    st.caption(f'From the short descriptions, with personal data replaced. Tickets: how many of these '
               f'{len(rows):,} have a short description the phrase\'s pattern matches. A rule also reads the '
               'description, so it can take more; Preview impact and save shows every ticket it moves.')
    state.table(pd.DataFrame({'Phrase': [p['phrase'] for p in found], 'Tickets': [len(p['rows']) for p in found],
                              'Share': [round(100 * len(p['rows']) / len(rows)) for p in found]}),
                column_config={'Share': st.column_config.NumberColumn('Share of these', format='%d%%')})
    pick_row = st.container(horizontal=True, vertical_alignment='bottom')
    if st.session_state.get('cov_phrase') not in range(len(found)):
        st.session_state['cov_phrase'] = 0
    pick = pick_row.selectbox('Phrase', range(len(found)), key='cov_phrase',
                              format_func=lambda i: f'{found[i]["phrase"]} ({len(found[i]["rows"]):,} tickets)')
    p = found[pick]
    if pick_row.button(f'Open its {len(p["rows"]):,} tickets', key='cov_open', icon=state.OPEN_ICON,
                       help='In the explorer, with their full text and the saved rules\' themes.'):
        state.drill(numbers=[x for x in df.loc[p['rows'], 'Number'] if x], all_loaded=True)
    slot = f'{which}_{pick}'
    if which == un:
        platform = set((cur.themes.get('platform_theme') or {}).values())
        themes = sorted((set(cur.themes.get('category_map') or {}) | set(catch)
                         | {r.get('theme') for r in cur.themes.get('keyword_rules') or []}) - {un} - platform)
        with st.form('cov_kw_form', border=True):
            st.caption('A keyword rule goes last in themes.yaml. Rules read the short description before the '
                       'description and close notes, so it can also take tickets an earlier rule now places by '
                       'their longer text.')
            theme = st.selectbox('Theme', themes, key=f'cov_kw_theme_{slot}')
            pattern = st.text_input('Pattern', value=p['pattern'], key=f'cov_kw_pattern_{slot}')
            if st.form_submit_button('Add to the draft as a keyword rule', type='primary'):
                _add_keyword_rule(draft, theme, pattern)
    else:
        with st.form('cov_sub_form', border=True):
            st.caption(f'A sub-theme of {state.md(which)}, placed before its catch-all '
                       f'{state.md(catch[which])}, so it takes only tickets that would end there.'
                       if catch.get(which, CV.UNSPECIFIED) != CV.UNSPECIFIED else
                       f'A sub-theme of {state.md(which)}, added to its rules, so it takes only tickets that would '
                       f'otherwise be {CV.UNSPECIFIED}.')
            name = st.text_input('Sub-theme name', value=p['phrase'][:1].upper() + p['phrase'][1:],
                                 key=f'cov_sub_name_{slot}')
            pattern = st.text_input('Pattern', value=p['pattern'], key=f'cov_sub_pattern_{slot}')
            if st.form_submit_button('Add to the draft as a sub-theme', type='primary'):
                _add_subtheme(draft, cur, which, name, pattern)


def _pattern_problem(pattern: str) -> str:
    try:
        rx = re.compile(pattern)
    except re.error as e:
        return f'The pattern is not a valid regular expression: {e}.'
    if rx.search('') is not None:
        return 'The pattern matches any text, so it would take every ticket.'
    return ''


def _add_subtheme(draft: dict[str, str], cur, theme: str, name: str, pattern: str) -> None:
    name, pattern = name.strip(), pattern.strip()
    names = {s.get('name') for s in (cur.subthemes.get('subthemes') or {}).get(theme) or []}
    problem = ('Give the sub-theme a name.' if not name else
               f'{state.md(theme)} already has a sub-theme {state.md(name)}.' if name in names else
               _pattern_problem(pattern) or
               ('subthemes.yaml has text typed in Raw YAML and not applied; apply it or set it back there first.'
                if 'subthemes' in st.session_state.get('raw_texts', {}) else ''))
    if problem:
        st.error(problem)
        return
    item = {'name': name, 'pattern': pattern}
    text = insert_subtheme(draft['subthemes'], theme, item)
    whole = text is None
    if whole:
        try:
            doc = yaml.safe_load(draft['subthemes']) or {}
            subs = doc.setdefault('subthemes', {}) or {}
            current = list(subs.get(theme) or [])
        except (yaml.YAMLError, AttributeError, TypeError) as e:
            st.error(f'subthemes.yaml in the draft cannot be read ({e}); fix it in the Raw YAML tab first.')
            return
        pos = next((k for k, s in enumerate(current) if isinstance(s, dict) and not _specific(s)), len(current))
        subs[theme] = current[:pos] + [item] + current[pos:]
        doc['subthemes'] = subs
        text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=200)
    _apply_draft(dict(draft, subthemes=text), 'cov',
                 f'Draft updated: sub-theme {state.md(name)} added to {state.md(theme)} in subthemes.yaml. Its impact '
                 'is below.' + (' subthemes.yaml was written out whole, without its comments: the line could not '
                                'be added on its own.' if whole else ''), reset_editors=True)


def _specific(rule: dict) -> bool:
    """False for a sub-theme rule whose pattern takes every text (a catch-all)."""
    try:
        return re.compile(str(rule.get('pattern'))).search('') is None
    except re.error:
        return True


def _add_keyword_rule(draft: dict[str, str], theme: str, pattern: str) -> None:
    pattern = pattern.strip()
    problem = (_pattern_problem(pattern) or
               ('The keyword table has edits not applied; apply them or set them back first.'
                if st.session_state.get('kw_unapplied') else '') or
               ('themes.yaml has text typed in Raw YAML and not applied; apply it or set it back there first.'
                if 'themes' in st.session_state.get('raw_texts', {}) else ''))
    if problem:
        st.error(problem)
        return
    item = {'theme': theme, 'pattern': pattern}
    text = append_to_list(draft['themes'], 'keyword_rules', item)
    whole = text is None
    if whole:
        try:
            doc = yaml.safe_load(draft['themes']) or {}
            doc['keyword_rules'] = list(doc.get('keyword_rules') or []) + [item]
        except (yaml.YAMLError, AttributeError, TypeError) as e:
            st.error(f'themes.yaml in the draft cannot be read ({e}); fix it in the Raw YAML tab first.')
            return
        text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=200)
    _apply_draft(dict(draft, themes=text), 'cov',
                 f'Draft updated: a keyword rule for {state.md(theme)} added last in themes.yaml. Its impact is '
                 'below.' + (' themes.yaml was written out whole, without its comments: the line could not be '
                             'added on its own.' if whole else ''), reset_editors=True)
