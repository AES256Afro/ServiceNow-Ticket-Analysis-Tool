"""Screen 8: workbook, aggregates-only snapshot, findings report and methodology note."""
from __future__ import annotations

import io
import zipfile

import streamlit as st

from ... import settings
from ...export.common import ExportContext, filter_slug, loaded_asset_ids, output_name, write_files
from ...export.findings import findings_report
from ...export.methodology import methodology_note
from ...export.static_html import SnapshotPrivacyError, build_snapshot
from ...export.workbook import build_workbook
from ...pipeline import actions as A
from ...pipeline import focus as F
from .. import state
from . import focus as focus_screen
from . import release_impact


# The three files that hold no asset IDs or ticket text: what goes to colleagues.
SHARED = ('findings', 'html', 'note')
reports_dir = settings.reports_dir


def render():
    st.title('Export')
    full = state.require_data()
    s, e = st.session_state['window']
    # Site, group, model and tag filters apply; the date window is passed separately so
    # release baselines can still reach before it.
    base = state.filtered(full, use_window=False)
    try:
        logged = A.read()
    except A.ActionError as err:
        st.warning(f'{err}. The exports leave the action log out until the file is fixed.')
        logged = []
    ctx = ExportContext.build(base, st.session_state['info'], state.current_rules(), s, e,
                              baseline_days=release_impact.baseline_days(),
                              after_days=st.session_state.get('ri_after_value'),
                              filters=state.active_filters(),
                              data_range=state.coverage(),
                              # From all loaded data: a model filter can name an asset the other filters dropped.
                              asset_ids=loaded_asset_ids(full),
                              focus_by=focus_screen.level(), focus_top=focus_screen.top_n(),
                              compare_days=focus_screen.compare_days(),
                              actions=logged,
                              example_rules=state.example_rules(),
                              kept_lists=settings.read().get('kept_lists'),
                              spot=F.spot_results(full, state.spot_marks()))
    st.write(f'Analysis window **{s} to {e}**, {len(ctx.df):,} tickets, rules **{state.md(ctx.rules.version)}**, '
             f'source: {state.md(", ".join(ctx.info.source_files))}. Sidebar filters apply and are recorded in every '
             f'file: {state.md("; ".join(ctx.filters)) or "none"}. The Focus list in the findings report, '
             f'workbook and snapshot ranks up to {ctx.focus_top} {F.level_noun(ctx.focus_by, ctx.focus_top)}'
             + (f' and is compared with the list {ctx.compare_days} days earlier' if ctx.compare_days else '')
             + ', as set on the Focus screen.')
    if not len(ctx.df):
        # The CLI refuses the same case; a file of zeros would read as a quiet period, not an empty selection.
        st.info('No tickets in this window and these filters, so there is nothing to export. Widen the window or '
                'reset the filters in the sidebar.')
        return
    slug = filter_slug(state.filter_values())
    # Built files are kept only for the selection they were built from, so a filter change
    # never leaves an outdated workbook or snapshot behind the download button.
    sig = (output_name('reports', ctx, slug), tuple(state.active_filters()), ctx.baseline_days, ctx.after_days,
           len(ctx.df), ctx.focus_by, ctx.focus_top, ctx.compare_days, repr(ctx.actions), ctx.example_rules)
    for k in ('xlsx', 'html', 'findings'):
        if st.session_state.get(f'{k}_sig') != sig:
            st.session_state.pop(k, None)
    names = {k: output_name(kind, ctx, slug) for k, kind in (('findings', 'findings'), ('xlsx', 'workbook'),
                                                             ('html', 'snapshot'), ('note', 'methodology'))}
    # The monthly run wants all four files; one click builds them and one download carries them.
    top = st.container(horizontal=True, vertical_alignment='center')
    every = top.button('Build all', type='primary', shortcut='Alt+B',
                       help='Builds the findings report, workbook and snapshot; the methodology note is always '
                            'ready.')
    # Filled once the builds below have run: the zips are what Build all is for, so they sit right under it.
    # On a row of its own: three buttons nested in Build all's row wrapped around it on a narrow pane.
    zip_slot = st.container()
    failed = []

    # One full-width card per output: three columns wrapped headings and buttons at laptop widths.
    with st.container(border=True):
        st.markdown('#### Findings report')
        st.caption('The Focus list as a document: evidence, suggested actions with the security requirement each '
                   'must keep and its reference, and settings of our own to check. Markdown, aggregates only.')
        if st.button('Build findings report') or every:
            try:
                with st.spinner('Building the findings report…'):
                    st.session_state['findings'] = findings_report(ctx)
                st.session_state['findings_sig'] = sig
                # Next month's Focus compares with this list without this month's export loaded.
                if not settings.keep_list(ctx.kept_entry()):
                    st.warning(state.md(settings.not_kept('The ranked list for next month\'s comparison')))
                state.keep_report_filters()
            except SnapshotPrivacyError as err:
                st.session_state.pop('findings', None)
                failed.append('findings report')
                st.error(str(err))
        if st.session_state.get('findings'):
            st.download_button('Download findings report', st.session_state['findings'].encode(),
                               names['findings'], 'text/markdown')
            with st.expander('Findings preview'):
                st.markdown(st.session_state['findings'])
    with st.container(border=True):
        st.markdown('#### Workbook')
        st.caption('Every table as a sheet. Text cells scrubbed. Includes asset IDs; keep it internal.')
        if st.button('Build workbook') or every:
            with st.spinner('Building the workbook…'):
                st.session_state['xlsx'] = build_workbook(ctx)
            st.session_state['xlsx_sig'] = sig
            state.keep_report_filters()
        if st.session_state.get('xlsx'):
            st.download_button('Download workbook', st.session_state['xlsx'], names['xlsx'],
                               'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    with st.container(border=True):
        st.markdown('#### Static snapshot')
        st.caption('Read-only HTML, aggregates only: no ticket text, incident numbers or asset IDs. Works offline.')
        if st.button('Build snapshot') or every:
            try:
                with st.spinner('Building the snapshot…'):
                    st.session_state['html'] = build_snapshot(ctx)
                st.session_state['html_sig'] = sig
                state.keep_report_filters()
            except SnapshotPrivacyError as err:
                st.session_state.pop('html', None)
                failed.append('snapshot')
                st.error(str(err))
        if st.session_state.get('html'):
            st.download_button('Download snapshot', st.session_state['html'].encode(), names['html'], 'text/html')
    with st.container(border=True):
        st.markdown('#### Methodology note')
        st.caption('How tickets were classified, tagged and ranked, with the rules version, analysis window and '
                   'source files. Send it with the findings report or the snapshot.')
        note = methodology_note(ctx)
        st.download_button('Download methodology', note.encode(), names['note'], 'text/markdown')
    with st.expander('Methodology preview'):
        st.markdown(note)
    built = {k: st.session_state[k] for k in ('findings', 'xlsx', 'html') if st.session_state.get(k)}
    with zip_slot:
        if len(built) == 3:
            every_file = {**built, 'note': note}
            row = st.container(horizontal=True, vertical_alignment='center')
            row.download_button('Download all four, internal (.zip)', bundle(every_file, names),
                                output_name('reports', ctx, slug), 'application/zip', type='primary',
                                help='The workbook in it lists asset IDs: keep this one inside the team.')
            row.download_button('Download the three to share (.zip)',
                                bundle({k: every_file[k] for k in SHARED}, names), output_name('share', ctx, slug),
                                'application/zip', help='Findings report, snapshot and methodology note: '
                                                        'aggregates only, no asset IDs or ticket text.')
            with row.popover('Save to a folder', icon=':material/folder:'):
                _save_form(every_file, names, e)
        elif failed:
            st.caption(f'Not built: {" and ".join(failed)}; the reason is in its card below. The two .zip '
                       'downloads and Save to a folder need all of them.')


def _save_form(files: dict[str, str | bytes], names: dict, end) -> None:
    """Write the built files into <reports folder>/<YYYY-MM of the window end>, so the month is filed in one step."""
    typed = st.text_input('Reports folder', value=str(reports_dir()), key='ex_reports_dir',
                          help='Kept for next time. The files go into a folder named for the month the analysis '
                               'window ends in.')
    root = settings.folder(typed)
    # A blank box gave the folder the app was started from, and so did a relative path, which is kept as typed
    # and would point elsewhere next time.
    bad = ('Type a folder.' if not str(typed).strip().strip('"\'').strip() else
           'Type the whole path, starting with / or ~ (or a drive letter): a path without one is read from the folder '
           'the app was started in.' if not root.is_absolute() else '')
    # Under the box it is about, as a warning: a grey caption after the checkbox read like the "Into" line and
    # left the disabled Save unexplained.
    if bad:
        st.warning(bad, icon=':material/folder_off:')
    # Kept with the folder: a team that files to a shared folder leaves the workbook out every month.
    book = st.checkbox('Include the workbook', value=settings.read().get('save_workbook', True) is not False,
                       key='ex_save_book',
                       help='The workbook lists asset IDs. Leave it out for a folder people outside the team can '
                            'read: the other three hold aggregates only. Kept for next time.')
    keep = {names[k]: body for k, body in files.items() if book or k in SHARED}
    dest = root / f'{end:%Y-%m}'
    if not bad:
        st.caption(f'Into {state.md(str(dest))}. Files of the same name there are replaced.')
    if st.button(f'Save the {"four" if len(keep) == 4 else "three"} files there', key='ex_save', disabled=bool(bad)):
        try:
            wrote = write_files(dest, keep, state.rules_dir())
        except OSError as err:
            st.error(f'Not saved: {err}')
        else:
            st.success(f'Wrote {len(wrote)} files to {dest}.')
            if not settings.update(reports_dir=str(root), save_workbook=book):
                st.warning(state.md(settings.not_kept('The reports folder for next time')))


def bundle(files: dict, names: dict) -> bytes:
    """The built files in one zip, under the names their own downloads use."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for k, body in files.items():
            z.writestr(names[k], body if isinstance(body, bytes) else body.encode())
    return buf.getvalue()
