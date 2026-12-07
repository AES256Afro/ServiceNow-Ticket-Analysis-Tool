"""Multi-sheet xlsx of every table, text cells scrubbed."""
from __future__ import annotations

import io

import pandas as pd

from ..pipeline import metrics as M
from ..pipeline.privacy import scrub_frame
from .common import ExportContext


def build_workbook(ctx: ExportContext) -> bytes:
    tables = dict(ctx.aggregate_tables())
    tables['Top assets'] = M.top_assets(ctx.mac, 100)
    tables['KB article titles'] = M.kb_table(ctx.mac)
    tables['Tag matrix'] = M.tag_matrix(ctx.mac).reset_index() if len(ctx.mac) else pd.DataFrame()
    meth = pd.DataFrame([(k, ', '.join(v) if isinstance(v, list) else v) for k, v in ctx.methodology().items()],
                        columns=['item', 'value'])
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as xw:
        scrub_frame(meth).to_excel(xw, sheet_name='Methodology', index=False)
        for name, t in tables.items():
            t = t.copy()
            for c in t.columns:
                if pd.api.types.is_datetime64_any_dtype(t[c]):
                    t[c] = t[c].dt.strftime('%Y-%m-%d %H:%M')
            scrub_frame(t).to_excel(xw, sheet_name=name[:31], index=False)
    return buf.getvalue()
