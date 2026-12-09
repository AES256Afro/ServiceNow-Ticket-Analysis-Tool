"""Screen 7: edit rules, preview how many tickets move, save a new version, spot-check accuracy."""
from __future__ import annotations

import re
from collections import Counter

import pandas as pd
import streamlit as st
import yaml

from ...pipeline.rules import (OPTIONAL_FILES, VERSION_LINE, RulesError, history_texts, history_versions,
                               rules_from_texts, save_rules, set_version)
from ...pipeline.privacy import scrub_frame
from ...pipeline.run import analyze
from .. import state

FILES = ['themes', 'subthemes', 'tags', 'releases', 'mobile', 'playbook']
# What the Raw YAML tab offers for an optional file the rules folder does not have yet.
STARTERS = {'mobile': '# Themes for mobile tickets; the shipped ticket_analysis/rules/mobile.yaml shows the format.\n',
            'playbook': '# Plays for the Focus screen; the shipped ticket_analysis/rules/playbook.yaml shows the '
                        'format.\nplays: []\n'}


def _draft() -> dict[str, str]:
    if 'draft_texts' not in st.session_state:
        st.session_state['draft_texts'] = dict(state.current_rules().texts)
    return st.session_state['draft_texts']


def _reset_editors() -> None:
    # Editor widgets keep their own edits; a new key makes them start again from the draft.
    st.session_state['editor_gen'] = st.session_state.get('editor_gen', 0) + 1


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


def preview(df: pd.DataFrame, draft: dict[str, str]):
    rules = rules_from_texts(draft)
    # analyze() overwrites every derived column, so the loaded frame can go in as it is.
    new, _ = analyze(df, rules)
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
             'Low-information flag': int((df['low_info'] != new['low_info']).sum())}
    return int(moved.sum()), int(sub_moved.sum()), flows, sample, tag_delta, other


def _changed(draft: dict[str, str], rules) -> list[str]:
    """Rule files the draft changes. A version loaded from history differs from the live files in its version
    line alone, which is not a change; a file the draft lacks and the live rules have is one."""
    def norm(texts, n):
        # Both sides, so a live version line written unquoted or with a comment still equals its own copy.
        return set_version(texts[n], rules.version) if n in texts else None
    return [n for n in FILES if norm(draft, n) != norm(rules.texts, n)]


def _apply_draft(candidate: dict[str, str], flash: str, reset_editors: bool) -> None:
    try:
        rules_from_texts(candidate)
    except RulesError as e:
        st.error(str(e))
        return
    st.session_state['draft_texts'] = candidate
    if reset_editors:
        _reset_editors()
    st.session_state['rt_flash'] = flash
    st.rerun()


def render():
    st.title('Rule tuning')
    df = state.require_data()
    rules = state.current_rules()
    draft = _draft()
    gen = st.session_state.get('editor_gen', 0)
    changed = _changed(draft, rules)
    st.write(f'Current rules version **{state.md(rules.version)}** in `{rules.source}`. '
             + (f'Draft changes in: **{", ".join(changed)}**.' if changed else 'No draft changes.'))

    if st.session_state.get('rt_flash'):
        st.success(st.session_state.pop('rt_flash'))

    t_kw, t_raw, t_prev, t_spot = st.tabs(['Keyword rules', 'Raw YAML', 'Preview impact and save', 'Spot-check'])

    with t_kw:
        _keyword_tab(draft, gen)
    with t_raw:
        _raw_tab(draft, gen)
    with t_prev:
        _preview_tab(df, rules, draft, changed)
    with t_spot:
        _spot_check_tab(df, rules)


def _keyword_tab(draft: dict[str, str], gen: int) -> None:
    st.caption('Ordered rules, matched against the short description, then description + close notes. '
               'First match wins. Edit, reorder by the order column, add or delete rows, then apply to the draft. '
               'Applying rewrites themes.yaml without its comments.')
    try:
        th = yaml.safe_load(draft['themes'])
        # Named columns, so an empty rule list still gives an editor that can take new rows.
        kw = pd.DataFrame(th['keyword_rules'], columns=['theme', 'pattern'])
    except (yaml.YAMLError, KeyError, TypeError) as e:
        st.error(f'themes.yaml in the draft cannot be read: {e}. Fix it in the Raw YAML tab or discard the draft.')
        th, kw = None, pd.DataFrame(columns=['theme', 'pattern'])
    kw.insert(0, 'order', range(1, len(kw) + 1))
    ed = st.data_editor(kw, num_rows='dynamic', width='stretch', key=f'kw_editor_{gen}',
                        column_config={'order': st.column_config.NumberColumn(step=1),
                                       'theme': st.column_config.TextColumn(width='medium'),
                                       'pattern': st.column_config.TextColumn(width='large')})
    if st.button('Apply keyword rules to draft', disabled=th is None):
        ed = ed.dropna(subset=['theme', 'pattern'])
        ed = ed.sort_values('order', kind='stable')
        th['keyword_rules'] = [{'theme': r.theme, 'pattern': r.pattern} for r in ed.itertuples()]
        candidate = dict(draft, themes=yaml.safe_dump(th, sort_keys=False, allow_unicode=True, width=200))
        # The raw editor shows themes.yaml, which this rewrote; a new key makes it read the new text.
        _apply_draft(candidate, 'Draft updated. Open "Preview impact and save".', reset_editors=True)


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
    name = st.selectbox('File', FILES, format_func=lambda n: n if n in draft else f'{n} (not in the rules yet)',
                        key='rt_raw_file')
    value = draft[name] if name in draft else _with_version_of(draft.get('themes', ''), STARTERS[name])
    txt = st.text_area(f'{name}.yaml', value=value, height=480,
                       key=f'raw_{name}_{gen}')
    if st.button('Apply YAML to draft'):
        # The editors already show what was applied, so they keep their keys.
        _apply_draft(dict(draft, **{name: txt}), f'Draft updated: {name}.yaml. Open "Preview impact and save".',
                     reset_editors=False)


def _preview_tab(df: pd.DataFrame, rules, draft: dict[str, str], changed: list[str]) -> None:
    invalid = False
    if not changed:
        st.info('Edit the draft in the first two tabs, then preview here.')
    else:
        try:
            moved, sub_moved, flows, sample, tag_delta, other = preview(df, draft)
        except RulesError as e:
            # Save stays off, but Discard and the earlier versions stay in reach: a draft no rule check accepts
            # (an earlier version with the current playbook, say) must not leave only the Raw YAML tab.
            st.error(str(e))
            invalid = True
    if changed and not invalid:
        c = st.columns(5)
        c[0].metric('Tickets that change theme', f'{moved:,}', f'{moved / len(df):.1%} of loaded tickets',
                    delta_color='off', delta_arrow='off')
        c[1].metric('Tickets that change only sub-theme', f'{sub_moved:,}')
        c[2].metric('Tags that change', len(tag_delta),
                    help='Tags whose count changes or that move to other tickets.')
        for col, (what, n) in zip(c[3:], other.items()):
            col.metric(f'{what} changes', f'{n:,}')
        if moved:
            st.subheader('Moves between themes')
            state.table(flows)
            st.subheader('Sample of moved tickets')
            state.table(sample.sample(min(25, len(sample)), random_state=1))
        if len(tag_delta):
            st.subheader('Tag changes')
            state.table(tag_delta)
    st.divider()
    st.subheader('Save as a new version')
    c1, c2 = st.columns([1, 2])
    ver = c1.text_input('New version', value=_next_version(rules.version))
    # Keyed by version so the note starts empty again once a save moves the version on.
    note = c2.text_input('What changed and why', key=f'rt_note_{rules.version}')
    b1, b2 = st.columns([1, 1])
    if b1.button('Save rules', type='primary', disabled=not changed or invalid):
        try:
            new = save_rules(draft, state.rules_dir(), ver, note, base_version=rules.version)
            st.session_state['rules'] = new
            st.session_state.pop('draft_texts', None)
            _reset_editors()
            state.reanalyze()
            st.session_state['rt_flash'] = (f'Saved version {state.md(new.version)}; data reclassified. '
                                            'Previous version kept in history.' + _dropped_tags_note())
            st.rerun()
        except RulesError as e:
            st.error(str(e))
    if b2.button('Discard draft', disabled=not changed):
        st.session_state.pop('draft_texts', None)
        _reset_editors()
        st.rerun()
    hist = history_versions(state.rules_dir())
    if hist:
        h1, h2 = st.columns([1, 2])
        old = h1.selectbox('Earlier version', hist, help='Archived in rules/history when a newer version was saved.')
        h2.write('')
        if h2.button('Load this version into the draft',
                     help='Preview it here, then save it under a new version name to roll back.'):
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
                _reset_editors()
                st.session_state['rt_flash'] = f'Version {old} loaded into the draft.' + (
                    f' It has no {" or ".join(f"{n}.yaml" for n in kept)}, so the current one is kept.'
                    if kept else '')
                st.rerun()


MARKS = ['unmarked', 'right', 'wrong']


def _spot_check_tab(df: pd.DataFrame, rules) -> None:
    st.caption('30 random keyword-classified Mac tickets. Mark each one right or wrong; accuracy is reported '
               'over the ones you marked. Use this on real data, where there is no ground truth.')
    # Seeded from copies (see state.VIEW_KEYS): Streamlit drops a radio's state on a run that does not draw it, so
    # another seed or another screen would lose the marks.
    seed = st.number_input('Sample seed', 0, 10_000, st.session_state.get('spot_seed_value', 1), key='spot_seed')
    st.session_state['spot_seed_value'] = seed
    kept = st.session_state.setdefault('spot_marks', {})
    pool = df[(df['platform'] == 'macOS') & df['theme_basis'].str.startswith('keyword')]
    if pool.empty:
        st.info('No keyword-classified tickets.')
    else:
        s = pool.sample(min(30, len(pool)), random_state=int(seed))
        marks = {}
        for idx, r in s.iterrows():
            # Keyed by row, not Number: blank numbers are kept, and two of them would share a key.
            with st.container(border=True):
                a, b = st.columns([3, 1])
                a.markdown(f'**{state.md(r["Number"] or "(no number)")}** · {state.md(r["Short description"])}'
                           f'  \n→ **{state.md(r["theme"])}** / {state.md(r["subtheme"])} ({r["theme_basis"]})')
                with a.expander('Description and close notes'):
                    st.text(f'{r["Description"]}\n\nClose notes: {r["Close notes"]}')
                # Row labels are positions, so other loaded files or another rules folder put another ticket or
                # another classification at the same label; the mark judged this one.
                judged = (idx, r['Number'], r['Short description'], r['theme'], r['subtheme'])
                key = f'spot_{rules.version}_{seed}_{idx}'
                marks[idx] = kept[judged] = b.radio('Mark', MARKS, key=key, label_visibility='collapsed',
                                                    index=MARKS.index(kept.get(judged, 'unmarked')))
        right = sum(v == 'right' for v in marks.values())
        wrong = sum(v == 'wrong' for v in marks.values())
        if right + wrong:
            st.metric('Spot-check accuracy', f'{right / (right + wrong):.0%}', f'{right + wrong} of {len(marks)} marked',
                      delta_color='off', delta_arrow='off')
            wrong_ids = [s.at[k, 'Number'] or '(no number)' for k, v in marks.items() if v == 'wrong']
            if wrong_ids:
                st.write('Marked wrong: ' + state.md(', '.join(wrong_ids)))
            res = s[['Number', 'Short description', 'theme', 'subtheme', 'theme_basis']].assign(
                mark=pd.Series(marks))
            keep = st.checkbox('Keep ticket numbers and descriptions in the CSV', value=False,
                               help='Needed to trace a mark back to its ticket. The file name then says '
                                    'UNSCRUBBED; keep it on this machine.')
            res = res if keep else scrub_frame(res)
            data, name = state.csv_export(
                res, f'spot_check_{rules.version}_seed{int(seed)}{"_UNSCRUBBED" if keep else ""}.csv')
            st.download_button('Download marks as CSV', data, name, 'text/csv')
