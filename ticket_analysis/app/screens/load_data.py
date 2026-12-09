"""Screen 1: load one or more exports, validate, pick the rules folder."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from ... import DEFAULT_RULES_DIR
from ... import example_notice as EX
from ... import settings
from ...convert_rules import NOTES_FILE, convert_folder, read_mapping, version_as_written
from ...pipeline.load import REQUIRED_COLUMNS
from ...pipeline.rules import RulesError, load_rules
from .. import state
from . import rule_tuning

SAMPLE = EX.BUNDLED_EXPORT


def _show_report(rep, info=None):
    if rep.problems():
        for p in rep.problems():
            st.error(f'Analysis blocked. {state.md(p)}.')
        for w in rep.warnings():
            st.warning(state.md(w) + '.')
        return
    c = st.columns(2)
    c[0].metric('Tickets', f'{rep.rows:,}', help='Rows in the files, each ticket counted once.')
    c[1].metric('Files', len(rep.files))
    st.write(f'Date range: **{rep.date_min:%Y-%m-%d %H:%M}** to **{rep.date_max:%Y-%m-%d %H:%M}**')
    st.caption('Rows per file: ' + state.md(', '.join(f'{f} ({n:,})' for f, n in rep.rows_per_file.items())))
    for w in rep.warnings():
        st.warning(state.md(w) + '.')
    for n in rep.notes():
        st.info(state.md(n) + '.', icon=':material/merge:')
    if not rep.warnings():
        st.success('No missing columns, incident numbers repeated inside a file, or rows without an asset.')
    if info:
        st.caption(f'Classified with rules {state.md(info.rules_version)} in {info.seconds}s. Found '
                   f'{info.template_lines:,} template lines (form text repeated across many tickets) and removed '
                   f'{info.template_lines_removed:,} copies of them from the notes before tagging.')


GUIDE = ('1. Load one or more exports below{demo}.\n'
         '2. Check the validation summary: analysis is blocked if a required column is missing. The export needs '
         'these columns in the ServiceNow list view before it is exported: ' + ', '.join(REQUIRED_COLUMNS)
         + '. Asset holds the asset ID and model, as "MAC-000123 - Standard Laptop (macOS)".\n'
         '3. Use the sidebar filters (window, site, group, model, platform, tag) on the other screens.\n'
         '4. **Focus** lists the themes or sub-themes to work on first, why each ranks there, and suggested actions.\n'
         '5. **Overview** ranks themes; click any bar or point to open the tickets behind it.\n'
         '6. **Rule tuning** changes the classification and the suggestions without code; **Export** writes the '
         'findings report, the workbook, the aggregates-only snapshot and the methodology note.')


def _guide() -> str:
    return GUIDE.format(demo=', or the bundled synthetic export to try the tool' if settings.demo_mode() else '')


def _filters_before() -> tuple[list[str], dict]:
    """The filters and a changed window as text, and the filter values, before other files reset them."""
    old = state.data()
    if old is None:
        return [], {}
    win = st.session_state.get('window')
    text = state.active_filters() + ([f'Window: {win[0]} to {win[1]}'] if win and win != state.default_window(old)
                                     else [])
    return text, state.filter_values()


def _went_back(prev: dict) -> None:
    """After Go back: the filters and window those files had, and no offer to go "back" to the mistake."""
    view = prev.get('view') or {}
    missing = state.restore_filters(view.get('filters') or {})
    df = state.data()
    lo, hi = df['Created'].min().date(), df['Created'].max().date()
    win = view.get('window')
    if win and lo <= win[0] <= win[1] <= hi:
        st.session_state['window'] = tuple(win)
        st.session_state.pop('window_input', None)
    set_again = state.active_filters() + ([f'Window: {win[0]} to {win[1]}'] if win else [])
    st.session_state['ld_flash'] = ('Went back to ' + state.md(state.last_label(prev)) + '.'
                                    + (' Set again: ' + state.md('; '.join(set_again)) + '.' if set_again else '')
                                    + (f' Not in these files: {", ".join(missing)}.' if missing else ''))
    st.session_state['ld_replaced'] = False
    (state.CACHE_DIR / state.PREVIOUS_FILES).unlink(missing_ok=True)


def _use_rules_folder(d: Path, dropped: list[str], same: bool, said: str = '') -> None:
    try:
        new = load_rules(d)
    except (RulesError, OSError) as e:
        st.error(str(e))
        return
    if state.example_refused(new.version):
        st.error(state.example_refusal(new.version))
        return
    try:
        with st.spinner('Loading the rules' + (' and classifying the loaded data again…' if state.data() is not None
                                               else '…')):
            st.session_state['rules'] = new
            st.session_state['rules_dir'] = str(d)
            st.session_state.pop('rules_note', None)
            # A draft from another folder would show as changes against the new rules, even one that changed
            # nothing there: the old folder's text stands in it for every file.
            if not same:
                rule_tuning.forget_draft()
            state.reanalyze()
    except (RulesError, OSError) as e:
        st.error(str(e))
        return
    # Kept for the next session too: an organization's own rules would otherwise need choosing on every visit.
    kept = settings.update(rules_dir=str(d.resolve()))
    st.session_state['ld_flash'] = (said + f'Loaded rules version {state.md(st.session_state["rules"].version)} from `{d}`'
                                    + ('; loaded data was classified again.' if state.data() is not None else '.')
                                    + (f' The draft changes to {", ".join(dropped)} were discarded.' if dropped
                                       else '')
                                    + ('' if kept else ' ' + state.md(settings.not_kept(
                                        'This rules folder, for the next session,'))))
    # The sidebar was drawn before this screen and still names the old rules version.
    st.rerun()


def _same_texts(d: Path) -> bool:
    """Whether folder d holds the same rule files, word for word, as the rules in use."""
    try:
        return load_rules(d).texts == state.current_rules().texts
    except (RulesError, OSError):
        return False


def _rules_folder() -> None:
    # Keyed, so the box keeps its identity after a switch; an unkeyed box with value= becomes a new widget
    # and drops the next edit.
    st.session_state.setdefault('ld_rules_dir', str(state.rules_dir()))
    typed = st.text_input('Rules folder', key='ld_rules_dir',
                          help='Folder holding themes.yaml, tags.yaml, subthemes.yaml and releases.yaml, plus '
                               'the optional mobile.yaml and playbook.yaml (the Focus suggestions). ~ and quotes '
                               'around a pasted path are fine. The folder is remembered for the next session.')
    d = settings.folder(typed)
    same = d.exists() and state.rules_dir().exists() and d.resolve() == state.rules_dir().resolve()
    # Reloading the same folder (files edited outside the app) keeps the draft; another folder replaces it.
    changes = [] if same else rule_tuning.draft_changes()
    # A copy of the current folder (the step the shipped rules caption asks for) holds the rules the draft was
    # made against, so the draft carries over to it.
    if changes and _same_texts(d):
        same, changes = True, []
    if not changes:
        if st.button('Use this rules folder'):
            _use_rules_folder(d, [], same)
    else:
        with st.popover('Use this rules folder'):
            st.write(f'The draft on Rule tuning changes {", ".join(changes)} and was made against the current '
                     'rules. Switching folders discards it.')
            if st.button('Switch and discard the draft', key='ld_switch_discard'):
                _use_rules_folder(d, changes, same)
    org = settings.org_rules_dir()
    if org and d != org:
        st.caption(f'Your organization\'s rules: {org}')
    if settings.demo_mode() and d != DEFAULT_RULES_DIR:
        st.caption(f'Shipped example rules (Demo mode): {DEFAULT_RULES_DIR}')


def _onsite_schema(d: Path) -> bool:
    """The folder holds rules in the onsite tool's schema (a `themes` list), which are converted, not loaded."""
    try:
        return isinstance(read_mapping(d / 'themes.yaml').get('themes'), list)
    except (RulesError, OSError):
        return False


def _set_up_rules(d: Path) -> None:
    """Use the rules in folder d: this tool's own as they are, the onsite tool's converted into local/rules."""
    if not d.is_dir():
        st.error(f'No folder at `{d}`.')
        return
    if not _onsite_schema(d):
        _use_rules_folder(d, [], False)
        return
    source = version_as_written(d / 'themes.yaml')
    if EX.is_example(source):
        st.error(state.example_refusal(source))
        return
    dst = settings.ORG_RULES_DIR
    try:
        with st.spinner('Converting the rules…'):
            # A source with no version gets one the rule check accepts; the notes name the source as unversioned.
            notes, version = convert_folder(d, dst, None if source else 'org-1', overwrite=True)
    except (RulesError, OSError) as e:
        st.error(f'The rules in `{d}` could not be converted: {state.md(e)}')
        return
    _use_rules_folder(dst, [], False, f'Converted the onsite rules in `{d}` into `{dst}` (version '
                                      f'{state.md(version)}; {len(notes.warnings)} warnings, see {NOTES_FILE} '
                                      'there). ')


def _rules_setup() -> None:
    st.subheader('Set up your rules')
    st.write('Tickets are classified with your organization\'s rules. Paste the path of the rules folder once; this '
             'machine remembers it. A folder in the onsite tool\'s format is converted into '
             f'`{settings.ORG_RULES_DIR}` and used from there.')
    typed = st.text_input('Rules folder', key='ld_setup_dir', placeholder='/path/to/rules',
                          help='The folder holding themes.yaml, tags.yaml, subthemes.yaml and releases.yaml. ~ and '
                               'quotes around a pasted path are fine.')
    if st.button('Use these rules', type='primary', disabled=not typed.strip(), key='ld_setup_go'):
        _set_up_rules(settings.folder(typed))


def _leave_demo() -> None:
    """Demo mode turned off: drop the demo's data and the example rules, so none of it stays on screen."""
    info, hashes = st.session_state.get('info'), st.session_state.get('file_hashes') or []
    if state.data() is not None and (EX.is_example(getattr(info, 'rules_version', '')) or EX.bundled_hash() in hashes):
        state.forget_data()
    rules = st.session_state.get('rules')
    if rules is None or EX.is_example(rules.version):
        for k in ('rules', 'rules_dir', 'ld_rules_dir'):
            st.session_state.pop(k, None)


def _demo_mode() -> None:
    on = settings.demo_mode()
    st.session_state.setdefault('ld_demo', on)
    with st.expander('Demo mode', expanded=on):
        want = st.toggle('Demo mode', key='ld_demo',
                         help='Off unless turned on here: offers the bundled synthetic export and lets the shipped '
                              'example rules run, on any file, with every screen and export marked as not a real '
                              'result. Remembered on this machine.')
        st.caption('The bundled synthetic export and the shipped example rules, to try the tool without your own '
                   'data.')
    if want == on:
        return
    if not settings.update(demo_mode=want):
        st.warning(state.md(settings.not_kept('Demo mode')))
        return
    if not want:
        _leave_demo()
    st.session_state['ld_flash'] = 'Demo mode is ' + ('on.' if want else 'off.')
    st.rerun()


def _add_files(ups, have=None) -> list[tuple[str, bytes]]:
    """The loaded files (or have) and the uploads not already among them (by content: every export is
    incident.xlsx)."""
    have = list(have if have is not None else st.session_state.get('files') or [])
    seen = {EX.sha256(b) for _, b in have}
    return have + [(u.name, u.getvalue()) for u in ups if EX.sha256(u.getvalue()) not in seen]


def _leave_out_row() -> int | None:
    """With several files loaded, the one to leave out (its place in the loaded files) when its button is
    clicked: each monthly Add keeps every earlier export, and dropping the oldest meant uploading the rest again."""
    files, rep, df = st.session_state.get('files') or [], st.session_state.get('report'), state.data()
    if df is None or rep is None or len(files) < 2 or len(rep.files) != len(files):
        return None
    created = df.groupby('source_file')['Created'].agg(['min', 'max'])

    def label(i: int) -> str:
        name = rep.files[i]
        rows = f'{rep.rows_per_file.get(name, 0):,} rows'
        # The file's own dates: the tickets kept from it stop where a newer file's copies take over.
        if (rep.file_dates or {}).get(name):
            lo, hi = rep.file_dates[name]
            return f'{name}: {rows}, {lo:%Y-%m-%d} to {hi:%Y-%m-%d}'
        if name not in created.index:
            return f'{name}: {rows}, no ticket kept from it'
        lo, hi = created.loc[name]
        return f'{name}: {rows}; tickets kept from it {lo:%Y-%m-%d} to {hi:%Y-%m-%d}'
    row = st.container(horizontal=True, vertical_alignment='bottom')
    which = row.selectbox('File to leave out', range(len(files)), format_func=label, key='ld_drop_pick',
                          help='Every Add keeps the files loaded before. Leave out one that is no longer needed, '
                               'such as the oldest month.')
    # A replace like any other load: Go back undoes it.
    go = row.button('Leave it out', key='ld_drop', icon=':material/remove:',
                    help='Analyzes the other loaded files without this one. Go back to the files loaded before '
                         'undoes it.')
    return which if go and which is not None else None


def _view_note() -> None:
    note = st.session_state.get('view_note')
    if not note or state.data() is None:
        return
    said, missing = note
    st.info('Settings from the last session were applied: ' + state.md('; '.join(said)) + '.'
            + (f' Not in these files, so left out: {state.md(", ".join(missing))}.' if missing else ''))
    if st.button('Use the defaults instead', key='ld_view_defaults'):
        state.default_view()
        st.session_state.pop('view_note', None)
        st.session_state['ld_flash'] = 'Filters, window and Focus settings set back to the defaults.'
        st.rerun()


def render():
    st.title('Load data')
    if st.session_state.get('ld_flash'):
        st.success(st.session_state.pop('ld_flash'))
    if st.session_state.get('rules_note'):
        st.warning(state.md(st.session_state['rules_note']))
    if not state.rules_ready():
        _rules_setup()
        st.divider()
        _demo_mode()
        st.stop()
    _view_note()
    note = st.session_state.get('ld_reset_note')
    if note and state.data() is not None:
        text, values = note
        # set_data resets the filters for other files on purpose; this says so where the files were loaded, as the
        # sidebar is not drawn here.
        win = st.session_state['window']
        kept = win != state.default_window(state.data())
        st.info('Other files were loaded, so the filters ' + ('went back to the defaults; the analysis window keeps '
                f'its length, {(win[1] - win[0]).days + 1} days, ending on the last day of these files. The '
                'filters' if kept else 'and the analysis window went back to the defaults. They')
                + ' were: ' + state.md('; '.join(text)) + '.')
        if values and st.button('Apply the same filters to these files'):
            missing = state.restore_filters(values)
            st.session_state.pop('ld_reset_note', None)
            st.session_state['ld_flash'] = 'Filters applied again.' + (
                f' Not in these files, so left out: {state.md(", ".join(missing))}.' if missing else '')
            st.rerun()
    if st.session_state.get('ld_failed_report'):
        rep, kept = st.session_state.pop('ld_failed_report')
        _show_report(rep)
        if kept and state.data() is not None:
            st.info('The loaded files are unchanged: ' + state.md(', '.join(st.session_state['info'].source_files))
                    + '. Their validation summary is below.')
    st.write('Drop one or more incident exports (.xlsx, first sheet). Files stay on this machine.')
    # Button states are known before the buttons render, so the guide hides in the run that loads data.
    loading = any(st.session_state.get(k) for k in ('ld_upload', 'ld_sample', 'ld_last', 'ld_add', 'ld_add_last',
                                                     'ld_prev'))
    last = state.shown_last(state.last_load()) if state.data() is None else None
    if state.data() is None and not loading:
        # Open on a first visit; someone who has loaded files before has read it.
        with st.expander('How this works', expanded=last is None):
            st.markdown(_guide())

    with st.expander('Rules', expanded=False):
        _rules_folder()
    try:
        rules = state.current_rules()
    except (RulesError, OSError) as e:
        st.error(f'Rules could not be loaded: {e}')
        st.stop()
    st.info(f'Rules version **{state.md(rules.version)}** will be applied (from `{rules.source}`).'
            + (' Demo mode: these are the shipped example rules, which describe only the bundled synthetic export.'
               if EX.is_example(rules.version) else ''))

    # Named here too: a first-time user otherwise learns the columns from a refused upload.
    ups = st.file_uploader('Incident exports', type=['xlsx'], accept_multiple_files=True,
                           help=f'The first sheet, one row per incident, with these {len(REQUIRED_COLUMNS)} columns: '
                                + ', '.join(REQUIRED_COLUMNS) + '. Other columns are ignored.')
    row = st.container(horizontal=True)
    # With last files kept, the monthly step is adding this month's export to them: it comes first, as the primary
    # button with a shortcut, and the bundled export, a first-visit thing, last and plain.
    go_add_last = row.button('Add to the last files', type='primary', disabled=not ups, key='ld_add_last',
                             shortcut='Alt+A',
                             help='Analyzes these uploads together with the last files: '
                                  + state.last_label(last) + '.') if last else False
    # The files in a caption, not the label: with the shortcut badge the label was cut at 800 px, and the dates cut
    # off are what tell two incident.xlsx sets apart.
    go_last = row.button('Reopen last files', key='ld_last', shortcut='Alt+O',
                         help='Kept in the project .cache folder; "Clear cached data" removes them.') if last else False
    # Next month's export joins this month's without picking this month's file again.
    go_add = row.button('Add to the loaded files', type='primary', disabled=not ups, key='ld_add', shortcut='Alt+A',
                        help='Analyzes the loaded files and these together; the filters stay.') \
        if state.data() is not None else False
    go_upload = row.button('Analyze uploaded files', type='secondary' if last or state.data() is not None else 'primary',
                           disabled=not ups, key='ld_upload',
                           help='Replaces the loaded files.' if state.data() is not None else
                           'Analyzes these uploads alone; the last files are not read.' if last else None)
    go_sample = row.button('Load the bundled synthetic export', disabled=not SAMPLE.exists(), key='ld_sample',
                           type='tertiary' if last or state.data() is not None else 'secondary') \
        if settings.demo_mode() else False
    if last:
        st.caption('Last files: ' + state.md(state.last_label(last)) + '.')
    # The set loaded before this one, while it is kept: undoes a load that replaced the wrong files.
    # Offered in the session that replaced them only: in a later one the files loaded are no mistake to undo.
    prev = (state.shown_last(state.last_load(state.PREVIOUS_FILES)) if state.data() is not None and st.session_state.get('ld_replaced')
            else None)
    go_prev = False
    if prev:
        st.caption('Replaced the wrong files? Loaded before: ' + state.md(state.last_label(prev)) + '.')
        go_prev = st.button('Go back to the files loaded before', key='ld_prev', icon=':material/undo:')

    go_drop = _leave_out_row()
    files = None
    if go_drop is not None:
        files = [f for i, f in enumerate(st.session_state['files']) if i != go_drop]
    elif go_upload and ups:
        files = [(u.name, u.getvalue()) for u in ups]
    elif go_add and ups:
        files = _add_files(ups)
    elif go_sample:
        files = [(SAMPLE.name, SAMPLE.read_bytes())]
    elif go_last:
        files = last['files']
    elif go_add_last and ups:
        files = _add_files(ups, last['files'])
    elif go_prev:
        files = prev['files']
    if files and state.example_refused(rules.version, [EX.sha256(b) for _, b in files]):
        st.error(state.example_refusal(rules.version))
        files = None
    if files:
        with st.spinner('Loading and classifying…'):
            df, info, rep = state.load_and_analyze(files, rules)
        # The sidebar is drawn before this screen, so it still describes the old data; each outcome reruns.
        if df is None:
            # Loaded data stays: the new files were refused, and the work on the old ones (filters, Focus picks,
            # a draft against them) need not go with them.
            st.session_state['ld_failed_report'] = (rep, state.data() is not None)
            st.rerun()
        before, old_hashes = _filters_before(), st.session_state.get('file_hashes')
        view_before = ({'filters': state.filter_values(), 'window': st.session_state.get('window')}
                       if state.data() is not None else None)
        state.set_data(df, info, rep, files)
        st.session_state.pop('ld_reset_note', None)
        st.session_state.pop('view_note', None)
        replaced = bool(old_hashes) and old_hashes != st.session_state['file_hashes'] and not go_add
        if replaced and before[0] and not go_prev:
            st.session_state['ld_reset_note'] = before
        state.remember_files(files, rep, view_before)
        if go_prev:
            _went_back(prev)
        else:
            st.session_state['ld_replaced'] = replaced or st.session_state.get('ld_replaced', False)
        state.restore_last_view()
        st.rerun()

    if state.data() is not None:
        st.subheader('Validation summary')
        _show_report(st.session_state['report'], st.session_state['info'])
        s, e = st.session_state['window']
        st.write(f'Analysis window: **{s} to {e}** (default: the last {state.DEFAULT_WINDOW_DAYS} days of data). '
                 'Change it in the sidebar of any other screen. Release impact always uses all loaded data, '
                 'because baselines '
                 'reach back before the window.')
        # Sized to the labels: fixed columns cut "Go to Overview" on a narrow pane.
        go = st.container(horizontal=True)
        if go.button('Go to Focus', type='primary', help='The themes to work on first, with suggested actions.'):
            st.switch_page(st.session_state['pages']['focus'])
        if go.button('Go to Overview'):
            st.switch_page(st.session_state['pages']['overview'])

    st.divider()
    with st.popover('Clear cached data', help='Deletes the .cache folder in the project and forgets loaded data.'):
        st.write('Delete the cached runs, the kept copy of the last files and of the files loaded before them, and '
                 'every Spot-check mark, and forget the loaded data? The exports themselves, the rules, the action '
                 'log and the lists kept from findings reports are not touched.')
        if st.button('Yes, clear cached data', key='ld_clear'):
            state.clear_cache()
            st.session_state['ld_flash'] = 'Cached data cleared. Loaded data and filters were forgotten.'
            st.rerun()
    _demo_mode()
