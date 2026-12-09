"""Screen 8: workbook, aggregates-only snapshot, findings report and methodology note."""
from __future__ import annotations

import io
import re
import zipfile

import streamlit as st

from ... import example_notice as EX
from ...export.common import ExportContext, loaded_asset_ids
from ...export.findings import findings_report
from ...export.methodology import methodology_note
from ...export.static_html import SnapshotPrivacyError, build_snapshot
from ...export.workbook import build_workbook
from ...pipeline import actions as A
from ...pipeline import focus as F
from .. import state
from . import focus as focus_screen
from . import release_impact


def filter_slug(values: dict[str, list]) -> str:
    """The filter values, for the file names: reports for two sites in one window would otherwise share one."""
    picked = [str(v) for vs in values.values() for v in vs]
    return re.sub(r'[^A-Za-z0-9]+', '-', '_'.join(picked)).strip('-')[:40].rstrip('-')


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
                              example_rules=state.example_rules())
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
    stamp = f'{ctx.rules.version}_{s}_{e}' + (f'_{slug}' if slug else '')
    # Built files are kept only for the selection they were built from, so a filter change
    # never leaves an outdated workbook or snapshot behind the download button.
    sig = (stamp, tuple(state.active_filters()), ctx.baseline_days, ctx.after_days, len(ctx.df),
           ctx.focus_by, ctx.focus_top, ctx.compare_days, repr(ctx.actions), ctx.example_rules)
    for k in ('xlsx', 'html', 'findings'):
        if st.session_state.get(f'{k}_sig') != sig:
            st.session_state.pop(k, None)
    names = {k: EX.file_name(f'{prefix}_{stamp}.{ext}', ctx.example_rules)
             for k, prefix, ext in (('findings', 'ticket_findings', 'md'), ('xlsx', 'ticket_analysis', 'xlsx'),
                                    ('html', 'ticket_snapshot', 'html'), ('note', 'methodology', 'md'))}
    # The monthly run wants all four files; one click builds them and one download carries them.
    top = st.container(horizontal=True, vertical_alignment='center')
    every = top.button('Build all', type='primary', help='Builds the findings report, workbook and snapshot; the '
                                                          'methodology note is always ready.')
    # Filled once the builds below have run: the zip is what Build all is for, so it sits next to it.
    zip_slot = top.container()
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
            st.download_button('Download all four as a .zip', bundle({**built, 'note': note}, names),
                               EX.file_name(f'ticket_reports_{stamp}.zip', ctx.example_rules), 'application/zip',
                               type='primary')
        elif failed:
            st.caption(f'Not built: {" and ".join(failed)}; the reason is in its card below. The .zip needs all '
                       'three.')


def bundle(files: dict, names: dict) -> bytes:
    """The built files in one zip, under the names their own downloads use."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for k, body in files.items():
            z.writestr(names[k], body if isinstance(body, bytes) else body.encode())
    return buf.getvalue()
