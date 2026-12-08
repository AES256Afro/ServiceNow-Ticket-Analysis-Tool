"""Screen 8: workbook, aggregates-only snapshot and methodology note."""
from __future__ import annotations

import streamlit as st

from ...export.common import ExportContext, loaded_asset_ids
from ...export.methodology import methodology_note
from ...export.static_html import SnapshotPrivacyError, build_snapshot
from ...export.workbook import build_workbook
from ...pipeline.releases import DEFAULT_BASELINE_DAYS
from .. import state


def render():
    st.title('Export')
    full = state.require_data()
    s, e = st.session_state['window']
    # Site, group, model and tag filters apply; the date window is passed separately so
    # release baselines can still reach before it.
    base = state.filtered(full, use_window=False)
    ctx = ExportContext.build(base, st.session_state['info'], state.current_rules(), s, e,
                              baseline_days=st.session_state.get('ri_base_value', DEFAULT_BASELINE_DAYS),
                              after_days=st.session_state.get('ri_after_value'),
                              filters=state.active_filters(),
                              data_range=state.coverage(),
                              # From all loaded data: a model filter can name an asset the other filters dropped.
                              asset_ids=loaded_asset_ids(full))
    st.write(f'Window **{s} to {e}**, {len(ctx.df):,} tickets, rules **{ctx.rules.version}**, '
             f'source: {state.md(", ".join(ctx.info.source_files))}. Sidebar filters apply and are recorded in every '
             f'file: {state.md("; ".join(ctx.filters)) or "none"}.')
    if not len(ctx.df):
        # The CLI refuses the same case; a file of zeros would read as a quiet period, not an empty selection.
        st.info('No tickets in this window and these filters, so there is nothing to export. Widen the window or '
                'reset the filters in the sidebar.')
        return
    stamp = f'{ctx.rules.version}_{s}_{e}'
    # Built files are kept only for the selection they were built from, so a filter change
    # never leaves an outdated workbook or snapshot behind the download button.
    sig = (stamp, tuple(state.active_filters()), ctx.baseline_days, ctx.after_days, len(ctx.df))
    for k in ('xlsx', 'html'):
        if st.session_state.get(f'{k}_sig') != sig:
            st.session_state.pop(k, None)

    # One full-width card per output: three columns wrapped headings and buttons at laptop widths.
    with st.container(border=True):
        st.markdown('#### Workbook')
        st.caption('Every table as a sheet. Text cells scrubbed. Includes asset IDs; keep it internal.')
        if st.button('Build workbook'):
            st.session_state['xlsx'] = build_workbook(ctx)
            st.session_state['xlsx_sig'] = sig
        if st.session_state.get('xlsx'):
            st.download_button('Download workbook', st.session_state['xlsx'], f'ticket_analysis_{stamp}.xlsx',
                               'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    with st.container(border=True):
        st.markdown('#### Static snapshot')
        st.caption('Read-only HTML, aggregates only: no ticket text, incident numbers or asset IDs. Works offline.')
        if st.button('Build snapshot'):
            try:
                st.session_state['html'] = build_snapshot(ctx)
                st.session_state['html_sig'] = sig
            except SnapshotPrivacyError as err:
                st.session_state.pop('html', None)
                st.error(str(err))
        if st.session_state.get('html'):
            st.download_button('Download snapshot', st.session_state['html'].encode(), f'ticket_snapshot_{stamp}.html',
                               'text/html')
    with st.container(border=True):
        st.markdown('#### Methodology note')
        st.caption('Rules version, data window and source files.')
        note = methodology_note(ctx)
        st.download_button('Download methodology', note.encode(), f'methodology_{stamp}.md', 'text/markdown')
    with st.expander('Methodology preview'):
        st.markdown(note)
