"""Read incident exports, validate them and normalize the columns the pipeline uses."""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ['Asset', 'Number', 'Created', 'Location', 'Short description', 'Description', 'State',
                    'State reason', 'Additional comments', 'Work notes', 'Category', 'Category 3',
                    'Assignment Group', 'Close notes', 'Time to first escalation', 'Reassignment count',
                    'Reopen count']
TEXT_COLUMNS = ['Short description', 'Description', 'Additional comments', 'Work notes', 'Close notes']


@dataclass
class LoadReport:
    files: list[str] = field(default_factory=list)
    rows_per_file: dict[str, int] = field(default_factory=dict)
    missing_columns: dict[str, list[str]] = field(default_factory=dict)
    unreadable: dict[str, str] = field(default_factory=dict)
    rows: int = 0
    date_min: pd.Timestamp | None = None
    date_max: pd.Timestamp | None = None
    unparsed_dates: int = 0
    duplicate_numbers: list[str] = field(default_factory=list)
    rows_without_asset: int = 0

    @property
    def ok(self) -> bool:
        return not self.missing_columns and not self.unreadable and self.rows > 0

    def problems(self) -> list[str]:
        out = [f'{f}: cannot be read as an .xlsx workbook ({why})' for f, why in self.unreadable.items()]
        out += [f'{f}: missing required column(s): {", ".join(cols)}' for f, cols in self.missing_columns.items()]
        if self.rows == 0 and not self.missing_columns and not self.unreadable:
            out.append('no rows loaded')
        return out

    def warnings(self) -> list[str]:
        out = []
        if self.duplicate_numbers:
            out.append(f'{len(self.duplicate_numbers)} incident number(s) appear more than once '
                       f'(first: {", ".join(self.duplicate_numbers[:5])}); later copies were dropped')
        if self.rows_without_asset:
            out.append(f'{self.rows_without_asset} row(s) have no asset')
        if self.unparsed_dates:
            out.append(f'{self.unparsed_dates} row(s) have an unreadable Created date and were dropped')
        return out


def read_export(source, name: str | None = None) -> tuple[pd.DataFrame, str]:
    """Read the first sheet of an xlsx (path, bytes or file-like) with every cell as text."""
    if isinstance(source, (str, Path)):
        name = name or Path(source).name
    elif isinstance(source, bytes):
        source = io.BytesIO(source)
    df = pd.read_excel(source, sheet_name=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    return df, name or 'upload.xlsx'


OFFSET = r'(\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?)\s*(?:Z|UTC|GMT|[+-]\d{2}(?::?\d{2})?)$'



def _one_timestamp(v):
    try:
        t = pd.Timestamp(v)
    except (ValueError, TypeError, OverflowError):
        return pd.NaT
    return t.tz_localize(None) if t.tzinfo else t


def parse_created(values: pd.Series) -> pd.Series:
    """Naive timestamps at local wall time, whatever offset notation the export used."""
    s = values.fillna('').astype(str).str.strip().str.replace(OFFSET, r'\1', regex=True)
    try:
        out = pd.to_datetime(s, errors='coerce', format='mixed')
        if out.dt.tz is None:
            return out
    except (ValueError, TypeError):
        pass
    # Offsets OFFSET does not know (GMT+0100, UTC+1, 9:15 PM +01:00): one value at a time, each
    # kept at its wall time, so one odd row cannot make the whole column tz-aware or fail.
    return pd.to_datetime(s.map(_one_timestamp), errors='coerce')


def split_asset(asset: str) -> tuple[str, str]:
    asset = asset or ''
    if ' - ' in asset:
        a, m = asset.split(' - ', 1)
        return a.strip(), m.strip()
    return asset.strip(), asset.strip()


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in REQUIRED_COLUMNS:
        if c != 'Created':
            df[c] = df[c].fillna('').astype(str)
    df['Number'] = df['Number'].str.strip()
    # Element-wise parsing: a format inferred from the first row would turn every row in another
    # format into NaT. A UTC offset is dropped and the local wall time kept, as for naive rows,
    # so an evening ticket stays on its own business day.
    df['Created'] = parse_created(df['Created'])
    parts = [split_asset(a) for a in df['Asset']]
    df['asset_id'] = [p[0] for p in parts]
    df['model'] = [p[1] for p in parts]
    for src, dst in (('Reassignment count', 'reassignments'), ('Reopen count', 'reopens')):
        df[dst] = pd.to_numeric(df[src].replace('', None), errors='coerce')
    # Any value counts, as the screens describe it: a duration written as text ("1 Day 2 Hours") or as
    # an Excel time is not a number but still means the ticket was escalated. Only the yes/no is used.
    df['escalated'] = df['Time to first escalation'].str.strip() != ''
    return df


def load_exports(sources: list) -> tuple[pd.DataFrame | None, LoadReport]:
    """Load one or more exports. Each item is a path, or a (name, bytes|file-like) pair.

    Returns (frame, report). The frame is None when a required column is missing in any file,
    because analysis on a partial schema would give wrong counts without saying so.
    """
    rep = LoadReport()
    frames = []
    for s in sources:
        name, src = (s if isinstance(s, tuple) else (None, s))
        shown = name or (Path(src).name if isinstance(src, (str, Path)) else 'upload.xlsx')
        try:
            raw, name = read_export(src, name)
        except (ValueError, OSError, KeyError, zipfile.BadZipFile) as e:
            # A renamed CSV or a damaged file should be named in the report, not crash the screen.
            rep.files.append(shown)
            rep.unreadable[shown] = str(e).splitlines()[0][:200]
            continue
        if name in rep.files:
            # Two uploads may share a name (same file name from different folders); keep them apart.
            name = next(f'{name} ({i})' for i in range(2, len(rep.files) + 3) if f'{name} ({i})' not in rep.files)
        rep.files.append(name)
        rep.rows_per_file[name] = len(raw)
        missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
        if missing:
            rep.missing_columns[name] = missing
            continue
        raw['source_file'] = name
        frames.append(raw)
    if rep.missing_columns or rep.unreadable or not frames:
        return None, rep
    df = normalize(pd.concat(frames, ignore_index=True))
    rep.unparsed_dates = int(df['Created'].isna().sum())
    df = df[df['Created'].notna()]
    # Blank numbers are not one ticket repeated; keep them all.
    dup_mask = df['Number'].duplicated(keep='first') & (df['Number'] != '')
    rep.duplicate_numbers = sorted(df.loc[dup_mask, 'Number'].unique().tolist())
    df = df[~dup_mask].reset_index(drop=True)
    rep.rows = len(df)
    rep.rows_without_asset = int((df['asset_id'] == '').sum())
    if not len(df):
        return None, rep  # rep.problems() says "no rows loaded"
    rep.date_min, rep.date_max = df['Created'].min(), df['Created'].max()
    return df, rep
