"""Multi-sheet xlsx of every table, text cells scrubbed."""
from __future__ import annotations

import io

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .. import example_notice as EX
from ..pipeline import metrics as M
from ..pipeline.privacy import IDENTIFIER_COLUMNS, scrub_frame
from .common import ExportContext


def build_workbook(ctx: ExportContext) -> bytes:
    tables = ctx.aggregate_tables()
    tables['Top assets'] = M.top_assets(ctx.mac, 100)
    tables['KB article titles'] = M.kb_table(ctx.mac)
    # A matrix with group rows but no tag columns is as empty as no rows; the sheet then gets the no-data note.
    matrix = M.tag_matrix(ctx.mac)
    tables['Tag matrix'] = matrix.reset_index() if matrix.shape[1] else pd.DataFrame()
    # "; " as in the methodology note: one filter can hold several values joined by ", ".
    meth = pd.DataFrame([(k, '; '.join(v) if isinstance(v, list) else v) for k, v in ctx.methodology().items()],
                        columns=['item', 'value'])
    buf = io.BytesIO()
    # With example rules on other data, row 1 of every sheet is the notice and the header moves to row 2: the
    # numbers are not a result, so a script or template that expects the usual layout should fail, not run.
    top = 1 if ctx.example_rules else 0
    with pd.ExcelWriter(buf, engine='openpyxl') as xw:
        # Free-text values are scrubbed where they are built (source files in methodology(), filters in
        # safe_filters); scrubbing again would turn a date-like rules version such as 20310612 into [PHONE].
        meth.to_excel(xw, sheet_name='Methodology', index=False, startrow=top)
        for name, t in tables.items():
            # A header-only sheet (or a blank one) looks like a failed export.
            t = t.copy() if len(t) else pd.DataFrame({'note': ['No data for this selection.']})
            for c in t.columns:
                if pd.api.types.is_datetime64_any_dtype(t[c]):
                    t[c] = t[c].dt.strftime('%Y-%m-%d %H:%M')
            # The workbook is internal and documented as carrying asset IDs; only free text is scrubbed.
            scrub_frame(t, keep=IDENTIFIER_COLUMNS).to_excel(xw, sheet_name=name[:31], index=False, startrow=top)
        for ws in xw.book.worksheets:
            _tidy(ws, header_row=top + 1)
            if ctx.example_rules:
                _stamp(ws)
        if ctx.example_rules:
            xw.book.properties.title = EX.title('ticket analysis tables', True)
    return buf.getvalue()


def _stamp(ws) -> None:
    cell = ws.cell(row=1, column=1, value=EX.BANNER)
    cell.font = Font(bold=True, color='FFFFFF')
    cell.fill = PatternFill('solid', fgColor='B42318')
    ws.sheet_properties.tabColor = 'B42318'
    # Printed pages repeat it too.
    ws.oddHeader.center.text = EX.MARK


def _tidy(ws, header_row: int = 1) -> None:
    """Readable on open: header row frozen and bold, columns sized to their content (capped)."""
    ws.freeze_panes = f'A{header_row + 1}'
    for cell in ws[header_row]:
        cell.font = Font(bold=True)
    for row in ws.iter_rows():
        for c in row:
            # Ticket text that starts with "=" would otherwise be stored as a live formula.
            if c.data_type == 'f':
                c.data_type = 's'
            # Lines joined by newlines (more evidence, actions, checks) ran together on one row unless wrapped.
            if isinstance(c.value, str) and '\n' in c.value:
                c.alignment = Alignment(wrap_text=True, vertical='top')
    for col in ws.columns:
        # The notice in A1 spans the sheet in one cell and must not set column A's width. A wrapped cell is as
        # wide as its longest line, not its whole text.
        longest = max((max(len(x) for x in str(c.value).split('\n')) for c in col[header_row - 1:]
                       if c.value is not None), default=8)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(10, longest + 2), 60)
