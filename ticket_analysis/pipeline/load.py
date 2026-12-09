"""Read incident exports, validate them and normalize the columns the pipeline uses."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree.ElementTree import ParseError

import pandas as pd

from .privacy import FREE_TEXT_COLUMNS
from .releases import coverage, gaps, last_ticket_times, partial_last_day

REQUIRED_COLUMNS = ['Asset', 'Number', 'Created', 'Location', 'Short description', 'Description', 'State',
                    'State reason', 'Additional comments', 'Work notes', 'Category', 'Category 3',
                    'Assignment Group', 'Close notes', 'Time to first escalation', 'Reassignment count',
                    'Reopen count']


def _rows(n: int) -> str:
    return f'{n:,} row{"s" if n != 1 else ""}'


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
    short_year_dates: int = 0                      # of unparsed_dates, written with a two-digit year
    duplicate_numbers: list[str] = field(default_factory=list)   # repeated inside one file
    overlap_numbers: list[str] = field(default_factory=list)     # in more than one file, once in each
    rows_without_asset: int = 0
    coverage: list = field(default_factory=list)   # (first, last) day ranges the files cover, see releases.coverage
    gaps: list = field(default_factory=list)       # (first, last) missing day between those ranges
    # The last day when the export was pulled before it ended (releases.partial_last_day), with its last ticket's
    # time and a usual day's; coverage leaves the day out.
    partial_day: tuple | None = None
    # file -> (reading, guessed) from _order_numeric_dates, for files with numeric text dates
    date_order: dict = field(default_factory=dict)
    # file -> (first, last) Created day of its own rows, before a ticket in two files is kept once. None in a
    # report pickled before it was added.
    file_dates: dict | None = None

    def problems(self) -> list[str]:
        out = [f'{f}: cannot be read as an .xlsx workbook ({why})' for f, why in self.unreadable.items()]
        out += [f'{f}: missing required column(s): {", ".join(cols)} (the header must be row 1 of the first sheet)'
                for f, cols in self.missing_columns.items()]
        if self.rows == 0 and not self.missing_columns and not self.unreadable:
            out.append((f'No rows loaded: all {_rows(self.unparsed_dates)} have an unreadable Created date'
                        f'{self._short_year_hint()}') if self.unparsed_dates else 'No rows loaded')
        return out

    def notes(self) -> list[str]:
        """What the load did that is expected, such as the overlap of this month's export with last month's.
        Kept apart from warnings(): the monthly add made the overlap a warning every month."""
        n = len(self.overlap_numbers)
        out = [f'{n:,} ticket{"s are" if n != 1 else " is"} in more than one file. Each is kept once: the copy from '
               'the newer export (the file whose newest ticket is latest), which carries the later state and close '
               'notes'] if n else []
        if self.partial_day:
            out.append(partial_day_note(self.partial_day))
        return out

    def warnings(self) -> list[str]:
        out = []
        if self.duplicate_numbers:
            n = len(self.duplicate_numbers)
            out.append(f'{n:,} incident number{"s appear" if n != 1 else " appears"} more than once in one file '
                       f'(first: {", ".join(self.duplicate_numbers[:5])}). Each is kept once: its first copy in the '
                       'newest file that holds it (the file whose newest ticket is latest)')
        for a, b in self.gaps:
            out.append(f'No loaded file covers {a} to {b}. Trends leave those days out and release phases skip '
                       'them')
        for f, (order, guessed) in self.date_order.items():
            if guessed:
                first = 'day' if order == 'dmy' else 'month'
                example = '5 January' if order == 'dmy' else 'May 1'
                out.append(f'{f}: numeric dates were read {first} first (05/01/2031 as {example}), since no day '
                           'above 12 shows which order the file uses. Check a few dates against ServiceNow')
            elif order == 'conflict':
                out.append(f'{f}: some dates are written day first and others month first. All were read month '
                           'first, so check the dates in this file')
        if self.rows_without_asset:
            n = self.rows_without_asset
            out.append(f'{_rows(n)} {"have" if n != 1 else "has"} no asset. Such rows count as tickets, but never as '
                       'repeats or on Repeat devices')
        # With no rows left the problem line already says why.
        if self.unparsed_dates and self.rows:
            n = self.unparsed_dates
            out.append(f'{_rows(n)} {"have" if n != 1 else "has"} an unreadable Created date and '
                       f'{"were" if n != 1 else "was"} left out{self._short_year_hint()}')
        return out

    def _short_year_hint(self) -> str:
        # 05/01/31 could be 1931 or 2031, so the loader does not guess a century; say what to change.
        if not self.short_year_dates:
            return ''
        return f' ({self.short_year_dates} with a two-digit year; write the year in full, as in 05/01/2031)'


def partial_day_note(partial: tuple) -> str:
    """The load note for a partial last day: (day, its last ticket's time, a usual day's)."""
    day, last, usual = partial
    return (f'The last day, {day}, looks partial: its last ticket is at {last:%H:%M}, and a usual weekday\'s at '
            f'{usual:%H:%M}. Per-day rates, release phases and comparisons leave the day out; its tickets still '
            'count in totals, lists and trends')


OLE_MAGIC = bytes.fromhex('D0CF11E0A1B11AE1')  # compound file: encrypted .xlsx or legacy .xls


def _head(source, n: int = 8) -> bytes:
    if hasattr(source, 'read'):
        head = source.read(n)
        source.seek(0)
        return head
    with open(source, 'rb') as f:
        return f.read(n)


def read_export(source, name: str | None = None) -> tuple[pd.DataFrame, str]:
    """Read the first sheet of an xlsx (path, bytes or file-like) with every cell as text."""
    if isinstance(source, (str, Path)):
        name = name or Path(source).name
    elif isinstance(source, bytes):
        source = io.BytesIO(source)
    if _head(source).startswith(OLE_MAGIC):
        raise ValueError('password-protected, or an old .xls file renamed: open it in Excel and save as .xlsx')
    try:
        # Only an empty cell is missing: NA is a site code (North America) and None or N/A can be real note text.
        df = pd.read_excel(source, sheet_name=0, dtype=str, keep_default_na=False, na_values=[''])
    except (ImportError, ParseError, IndexError, OverflowError, TypeError) as e:
        # pandas asks for another engine when openpyxl does not recognise the file, a damaged
        # sheet inside a valid zip fails in the XML parser, and a cell pointing past the shared strings or
        # holding 1e400 fails inside openpyxl or pandas; all mean the file cannot be read.
        raise ValueError(f'damaged or not an Excel workbook ({type(e).__name__})') from None
    except ValueError as e:
        if 'format cannot be determined' in str(e):
            raise ValueError('empty, or not an Excel workbook') from None
        raise
    df.columns = [str(c).strip() for c in df.columns]
    # pandas renames an exact repeat (Description.1), but "Description " and "Description" meet only after the
    # strip; a column read twice would hand the classifiers a frame instead of a column. A repeated column the
    # tool reads is refused, since either copy could be the right one; any other keeps its first copy.
    repeated = df.columns.duplicated()
    dupes = sorted(set(df.columns[repeated]) & set(REQUIRED_COLUMNS))
    if dupes:
        raise ValueError('more than one column named ' + ', '.join(f'"{c}"' for c in dupes)
                         + ': rename or delete the extra one in Excel')
    df = df.loc[:, ~repeated]
    if 'Created' in df.columns and _uses_1904(source):
        df['Created'] = df['Created'].map(_shift_1904)
    # Fully blank rows between blocks of data are layout, not tickets with a bad date.
    return df.dropna(how='all').reset_index(drop=True), name or 'upload.xlsx'

def _uses_1904(source) -> bool:
    """Whether the workbook counts serial days from 1904 (an option Excel for Mac once defaulted to)."""
    try:
        with zipfile.ZipFile(source) as z:
            xml = z.read('xl/workbook.xml')[:4096]
    except (KeyError, OSError, zipfile.BadZipFile):
        return False
    finally:
        if hasattr(source, 'seek'):
            source.seek(0)
    return re.search(rb'date1904\s*=\s*["\'](?:1|true)["\']', xml) is not None


# openpyxl converts date-formatted cells itself; a General-format serial arrives as a number and
# parse_created reads it on the 1900 system, so it is moved by the 1462 days between the two epochs here.
_SERIAL = re.compile(r'\d{5}(?:\.\d+)?')


def _shift_1904(v):
    if isinstance(v, str) and _SERIAL.fullmatch(v.strip()):
        n = float(v) + 1462
        return str(int(n)) if n.is_integer() else repr(n)
    return v


OFFSET = r'(\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?)\s*(?:Z|UTC|GMT|[+-]\d{2}(?::?\d{2})?)$'



_MONTH = r'[A-Za-z]{3,}\.?'
FULL_DATE = re.compile(
    r'\d{4}[-/.]\d{1,2}[-/.]\d{1,2}'                              # 2031-01-06, 2031/1/6
    r'|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}'                             # 06/01/2031, 1-6-2031
    rf'|\d{{1,2}}(?:st|nd|rd|th)?[-\s/]*{_MONTH}[-\s/,]*\d{{4}}'   # 6 Jan 2031, 06-Jan-2031
    # Starts only at the start of a word: from every letter of a long run the month part rescanned the rest of it,
    # quadratic in the run (a 20,000-letter cell took seconds). Only a yes or no is read, which this keeps.
    rf'|(?<![A-Za-z]){_MONTH}\s*\d{{1,2}}(?:st|nd|rd|th)?,?\s*\d{{4}}')   # Jan 6, 2031
# FULL_DATE only tests that a date is there; this one captures day, month and year to rewrite them. It is anchored
# and needs the same separator twice so a version or a phone number in the cell is not taken for a date, and stops
# before whitespace, T or a comma so the time stays. A leading weekday (Mon 05/01/2031) is dropped with the rewrite.
_NUMERIC_DATE = re.compile(r'^\s*(?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?,?\s+)?'
                           r'(\d{1,2})([-/.])(\d{1,2})\2(\d{4})(?=$|[\sT,])', re.IGNORECASE)
# What _NUMERIC_DATE would take with a two-digit year, so the dropped-date warning can name the cause.
_SHORT_YEAR_DATE = re.compile(r'^\s*(?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?,?\s+)?'
                              r'\d{1,2}([-/.])\d{1,2}\1\d{2}(?=$|[\sT,])', re.IGNORECASE)
EARLIEST, LATEST = pd.Timestamp('1990-01-01'), pd.Timestamp('2100-12-31 23:59:59')


def _one_timestamp(v):
    try:
        t = pd.Timestamp(v)
    except (ValueError, TypeError, OverflowError):
        return pd.NaT
    return t.tz_localize(None) if t.tzinfo else t


def _order_numeric_dates(created: pd.Series) -> tuple[pd.Series, str, bool]:
    """Rewrite one file's numeric text dates as ISO, all in one reading of day and month.

    A parser reading each value on its own takes 05/01/2031 as May 1 and 13/01/2031 as 13 January, so a
    day-first file lands its first twelve days of every month in the wrong month. The file decides once: a
    first field above 12 means day first, a second field above 12 means month first, and with neither a dotted
    file (05.01.2031) is read day first, the European form, and any other month first. Returns the column, the
    reading ('dmy', 'mdy', 'conflict', or '' with no such dates) and whether it was guessed.
    """
    text = created.map(lambda v: v if isinstance(v, str) else None)
    parts = text.str.extract(_NUMERIC_DATE).dropna()
    first, second = parts[0].astype(int), parts[2].astype(int)
    # A cell that is a date in neither order (99/99/2031, 31/13/2031) is dropped as unreadable later; it must
    # not vote, or one typo would make a day-first file a conflict.
    real = first.between(1, 31) & second.between(1, 31) & ((first <= 12) | (second <= 12))
    parts, first, second = parts[real], first[real], second[real]
    if parts.empty:
        return created, '', False
    guessed = False
    if (first > 12).any() and (second > 12).any():
        order = 'conflict'
    elif (first > 12).any():
        order = 'dmy'
    elif (second > 12).any():
        order = 'mdy'
    else:
        order, guessed = ('dmy' if (parts[1] == '.').mean() > 0.5 else 'mdy'), True
    iso = text.str.replace(_NUMERIC_DATE, r'\4-\3-\1' if order == 'dmy' else r'\4-\1-\3', regex=True)
    if order == 'conflict':
        # Read month first, a first field above 12 would be month 13; the parser reads those rows day first.
        iso = iso.where(first.reindex(iso.index).fillna(0) <= 12, text)
    return created.where(text.isna(), iso), order, guessed


def _naive_times(s: pd.Series) -> pd.Series:
    try:
        out = pd.to_datetime(s, errors='coerce', format='mixed')
        if out.dt.tz is None:
            return out
    except (ValueError, TypeError):
        pass
    # Offsets OFFSET does not know (GMT+0100, UTC+1, 9:15 PM +01:00): one value at a time, each
    # kept at its wall time, so one odd row cannot make the whole column tz-aware or fail.
    return pd.to_datetime(s.map(_one_timestamp), errors='coerce')


def parse_created(values: pd.Series) -> pd.Series:
    """Naive timestamps at local wall time, whatever offset notation the export used."""
    s = values.fillna('').astype(str).str.strip().str.replace(OFFSET, r'\1', regex=True)
    # A Created column in General format arrives as Excel serial days (46000.33 is 2025-12-09 07:55).
    # Only 1954 to 2119 counts as a serial: a stray incident number such as 12345 stays unreadable.
    days = pd.to_numeric(s.where(s.str.fullmatch(_SERIAL)), errors='coerce')
    serial = days.between(20000, 80000)
    if serial.any():
        s = s.where(~serial, (pd.Timestamp('1899-12-30') + pd.to_timedelta(days, unit='D')).dt.round('s').astype(str))
    out = _naive_times(s)
    # The parsers fill in what a value leaves out: "14:30" becomes today, "March 2031" the 1st, "Dec 9"
    # year 1. One such row stretches the file's coverage by years and turns them into zero-ticket days,
    # so a value without a year, month and day, or outside 1990 to 2100, counts as unreadable.
    full = s.str.contains(FULL_DATE)
    return out.where(full & out.between(EARLIEST, LATEST))


# Words pandas would have read as missing. read_export keeps them as text (an NA site, "None" in a note), so
# normalize blanks them in the coded columns, where they can only mean "no value".
NULL_WORDS = {'n/a', 'na', 'none', 'null', 'nan', '#n/a', '<na>'}
# Filler some service desks type when the asset is unknown. Left as an ID, every such ticket would be one
# "device" with a long repeat chain.
ASSET_PLACEHOLDERS = NULL_WORDS | {'', '-', '--', '?', 'unknown', 'tbd', 'tba', 'not available'}


_ASSET_SEP = re.compile(r'\s+-(?:\s+|$)|^-\s+')


def split_asset(asset: str) -> tuple[str, str]:
    """(asset ID, model). The ID is upper-cased: exports mix 'mac-000001' and 'MAC-000001' for one device."""
    asset = (asset or '').strip()
    # A cell trimmed by the exporting tool or by Excel loses the space beside an empty part: "MAC-1 -" and
    # "- Standard Laptop" are an ID without a model and a model without an ID.
    parts = _ASSET_SEP.split(asset, maxsplit=1)
    a, m = parts if len(parts) == 2 else (asset, asset)
    a, m = a.strip(), m.strip()
    if m.lower() in ASSET_PLACEHOLDERS:
        m = ''
    return ('' if a.lower() in ASSET_PLACEHOLDERS else a.upper()), m


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    # Readers compute repeat_30d only when it is missing (ExportContext.build, theme_table), so an export column
    # of that name would stand in for the flag. Every other derived column is overwritten below or in analyze.
    df = df.drop(columns=['repeat_30d'], errors='ignore').copy()
    for c in REQUIRED_COLUMNS:
        if c != 'Created':
            df[c] = df[c].fillna('').astype(str)
            # Location keeps NA (North America); free text keeps what was written. Coded values are matched
            # exactly against the rules, so a trailing space ("Wi-Fi ") would miss its category. Asset is left
            # to split_asset: its " - " separator is how an empty ID or model is recognised.
            if c not in FREE_TEXT_COLUMNS and c != 'Asset':
                df[c] = df[c].str.strip()
                if c != 'Location':
                    df[c] = df[c].mask(df[c].str.lower().isin(NULL_WORDS), '')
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


def _unique_name(name: str, taken: list[str]) -> str:
    # Two uploads may share a name (same file name from different folders); keep them apart.
    if name not in taken:
        return name
    return next(f'{name} ({i})' for i in range(2, len(taken) + 3) if f'{name} ({i})' not in taken)


def load_exports(sources: list) -> tuple[pd.DataFrame | None, LoadReport]:
    """Load one or more exports. Each item is a path, or a (name, bytes|file-like) pair.

    Returns (frame, report). The frame is None when a file cannot be read or misses a required column,
    because analysis on part of the data or a partial schema would give wrong counts without saying so,
    and when no row is left to analyse; report.problems() says which.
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
            shown = _unique_name(shown, rep.files)
            rep.files.append(shown)
            # openpyxl reports a zip without a workbook part (a renamed .docx) as a bare KeyError.
            why = 'a zip file, not an Excel workbook' if isinstance(e, KeyError) else str(e).splitlines()[0][:200]
            rep.unreadable[shown] = why
            continue
        name = _unique_name(name, rep.files)
        rep.files.append(name)
        rep.rows_per_file[name] = len(raw)
        missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
        if missing:
            rep.missing_columns[name] = missing
            continue
        raw['source_file'] = name
        raw['Created'], order, guessed = _order_numeric_dates(raw['Created'])
        if order:
            rep.date_order[name] = (order, guessed)
        frames.append(raw)
    if rep.missing_columns or rep.unreadable or not frames:
        return None, rep
    combined = pd.concat(frames, ignore_index=True)
    short_year = combined['Created'].astype(str).str.match(_SHORT_YEAR_DATE)
    df = normalize(combined)
    rep.unparsed_dates = int(df['Created'].isna().sum())
    rep.short_year_dates = int((df['Created'].isna() & short_year).sum())
    df = df[df['Created'].notna()]
    rep.coverage = coverage(df)
    rep.gaps = gaps(rep.coverage)
    if partial_last_day(df) is not None:
        rep.partial_day = last_ticket_times(df)
    span = df.groupby('source_file', sort=False)['Created'].agg(['min', 'max'])
    rep.file_dates = {f: (lo.date(), hi.date()) for f, lo, hi in span.itertuples()}
    # Next month's export overlaps this one, and its copy of a ticket carries the later state and close notes:
    # prefer the file that reaches the latest date, then load order. Blank numbers are not one ticket repeated.
    latest = df.groupby('source_file', sort=False)['Created'].max()
    pos = {f: i for i, f in enumerate(rep.files)}
    rank = {f: i for i, f in enumerate(sorted(latest.index, key=lambda f: (-latest[f].value, pos[f])))}
    preferred = df['source_file'].map(rank).sort_values(kind='stable').index
    dup_mask = (df.loc[preferred, 'Number'].duplicated(keep='first') & (df.loc[preferred, 'Number'] != '')) \
        .reindex(df.index)
    named = df['Number'] != ''
    within = set(df.loc[named & df.duplicated(['source_file', 'Number']), 'Number'])
    dropped = set(df.loc[dup_mask, 'Number'])
    rep.duplicate_numbers = sorted(dropped & within)
    rep.overlap_numbers = sorted(dropped - within)
    df = df[~dup_mask].reset_index(drop=True)
    rep.rows = len(df)
    rep.rows_without_asset = int((df['asset_id'] == '').sum())
    if not len(df):
        return None, rep  # rep.problems() says "no rows loaded"
    rep.date_min, rep.date_max = df['Created'].min(), df['Created'].max()
    return df, rep
