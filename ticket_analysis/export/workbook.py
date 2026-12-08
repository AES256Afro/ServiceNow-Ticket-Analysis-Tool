"""Multi-sheet xlsx of every table, text cells scrubbed."""
from __future__ import annotations

import io

import pandas as pd
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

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
    meth = pd.DataFrame([(k, ', '.join(v) if isinstance(v, list) else v) for k, v in ctx.methodology().items()],
                        columns=['item', 'value'])
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as xw:
        # Free-text values are scrubbed where they are built (source files in methodology(), filters in
        # safe_filters); scrubbing again would turn a date-like rules version such as 20310612 into [PHONE].
        meth.to_excel(xw, sheet_name='Methodology', index=False)
        for name, t in tables.items():
            # A header-only sheet (or a blank one) looks like a failed export.
            t = t.copy() if len(t) else pd.DataFrame({'note': ['No data for this selection.']})
            for c in t.columns:
                if pd.api.types.is_datetime64_any_dtype(t[c]):
                    t[c] = t[c].dt.strftime('%Y-%m-%d %H:%M')
            # The workbook is internal and documented as carrying asset IDs; only free text is scrubbed.
            scrub_frame(t, keep=IDENTIFIER_COLUMNS).to_excel(xw, sheet_name=name[:31], index=False)
        for ws in xw.book.worksheets:
            _tidy(ws)
    return buf.getvalue()


def _tidy(ws) -> None:
    """Readable on open: header row frozen and bold, columns sized to their content (capped)."""
    ws.freeze_panes = 'A2'
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in ws.iter_rows():
        for c in row:
            # Ticket text that starts with "=" would otherwise be stored as a live formula.
            if c.data_type == 'f':
                c.data_type = 's'
    for col in ws.columns:
        longest = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(10, longest + 2), 60)
