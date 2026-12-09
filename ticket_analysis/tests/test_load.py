"""Load validation: missing columns block analysis, split files equal one file."""
import functools
import io

import pandas as pd
import pytest

from ticket_analysis.acceptance import score
from ticket_analysis.pipeline.load import REQUIRED_COLUMNS, load_exports, normalize, parse_created
from ticket_analysis.pipeline.run import analyze

from .conftest import EXPORT


def _xlsx(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_excel(buf, index=False, sheet_name='Page 1')
    return buf.getvalue()


@functools.cache
def _whole_sheet() -> pd.DataFrame:
    return pd.read_excel(EXPORT, dtype=str)


def _sheet() -> pd.DataFrame:
    # Read once per run (0.35 s a read); a copy, since tests edit it.
    return _whole_sheet().copy()


def test_missing_column_blocks_and_names_it():
    raw = _sheet().drop(columns=['Close notes'])
    df, rep = load_exports([('no_close_notes.xlsx', _xlsx(raw))])
    assert df is None
    assert rep.missing_columns == {'no_close_notes.xlsx': ['Close notes']}
    assert any('Close notes' in p for p in rep.problems())


def test_split_files_give_same_counts(example_rules, truth, analyzed_example):
    raw = _sheet()
    half = len(raw) // 2
    a, b = _xlsx(raw.iloc[:half]), _xlsx(raw.iloc[half:])
    df2, rep2 = load_exports([('part_a.xlsx', a), ('part_b.xlsx', b)])
    assert not rep2.problems() and rep2.rows == len(raw)
    assert rep2.rows_per_file == {'part_a.xlsx': half, 'part_b.xlsx': len(raw) - half}
    assert df2['source_file'].value_counts().to_dict() == {'part_a.xlsx': half, 'part_b.xlsx': len(raw) - half}
    out1, info1 = analyzed_example
    out2, info2 = analyze(df2, example_rules)
    assert info1.template_lines == info2.template_lines
    for col in ('platform', 'theme', 'subtheme'):
        assert out1[col].value_counts().to_dict() == out2[col].value_counts().to_dict(), col
    assert sorted(map(tuple, out1['tags'])) == sorted(map(tuple, out2['tags']))
    exp = {'android_tickets': 15, 'planted_releases': []}
    s1, s2 = score(out1, example_rules, truth, exp, 0), score(out2, example_rules, truth, exp, 0)
    assert s1['releases'] == s2['releases']


def test_duplicates_and_missing_assets_reported():
    raw = pd.read_excel(EXPORT, dtype=str, nrows=50)
    raw.loc[3, 'Asset'] = None
    dup = pd.concat([raw, raw.head(2)], ignore_index=True)
    _, rep = load_exports([('dup.xlsx', _xlsx(dup))])
    assert rep.rows == 50
    assert len(rep.duplicate_numbers) == 2
    assert rep.rows_without_asset == 1
    assert len(rep.warnings()) == 2


def test_asset_split(raw):
    r = raw.iloc[0]
    assert r['Asset'] == f"{r['asset_id']} - {r['model']}"


def test_unreadable_file_is_reported_not_raised():
    df, rep = load_exports([('notes.xlsx', b'this is a text file renamed to xlsx')])
    assert df is None
    assert rep.problems()[0].startswith('notes.xlsx: cannot be read')


def test_mixed_and_offset_dates_and_blank_numbers():
    raw = pd.read_excel(EXPORT, dtype=str, nrows=40)
    raw.loc[0, 'Created'] = '2031-12-31T17:45:39Z'
    raw.loc[1, 'Created'] = '2031-12-30 09:00:00+01:00'
    raw.loc[2, 'Created'] = '12/29/2031 09:00'
    raw.loc[3, 'Created'] = '2031-12-28 10:00:00+01'
    raw.loc[5:9, 'Number'] = ''
    raw.loc[10, 'Number'] = raw.loc[11, 'Number'] + ' '
    df, rep = load_exports([('m.xlsx', _xlsx(raw))])
    assert rep.unparsed_dates == 0
    assert df['Created'].dt.tz is None
    assert str(df.loc[0, 'Created']) == '2031-12-31 17:45:39'
    assert str(df.loc[1, 'Created']) == '2031-12-30 09:00:00'
    assert rep.duplicate_numbers == [raw.loc[11, 'Number']]
    assert rep.rows == 39


def test_other_offset_notations_keep_wall_time():
    s = pd.Series(['2031-01-06 9:15 PM +01:00', '01/06/2031 21:15 GMT+0100', '2031-01-06 21:15 UTC+1',
                   '2031-01-06 21:15:00', ''])
    out = parse_created(s)
    assert out.dt.tz is None
    assert [str(v) for v in out[:4]] == ['2031-01-06 21:15:00'] * 4
    assert pd.isna(out[4])
    allz = parse_created(pd.Series(['2031-01-06 9:15 PM +01:00'] * 3))
    assert allz.dt.tz is None and str(allz[0]) == '2031-01-06 21:15:00'


def test_header_only_export_is_not_loaded():
    df, rep = load_exports([('empty.xlsx', _xlsx(pd.DataFrame([], columns=REQUIRED_COLUMNS)))])
    assert df is None and 'No rows loaded' in rep.problems()


def test_escalation_counts_any_value():
    row = {c: '' for c in REQUIRED_COLUMNS}
    row.update(Asset='MAC-000001 - Standard Laptop (macOS)', Number='INC1', Created='2031-03-03 09:00')
    rows = [dict(row, **{'Time to first escalation': v}) for v in ['3600', '1 Day 2 Hours', '02:30:00', '', '  ']]
    assert normalize(pd.DataFrame(rows))['escalated'].tolist() == [True, True, True, False, False]


def test_same_name_uploads_are_kept_apart():
    raw = _sheet()
    a, b = raw.head(10), raw.iloc[10:25]
    df, rep = load_exports([('a.xlsx', _xlsx(a)), ('a.xlsx', _xlsx(b))])
    assert rep.rows_per_file == {'a.xlsx': 10, 'a.xlsx (2)': 15}
    assert sorted(df['source_file'].unique()) == ['a.xlsx', 'a.xlsx (2)']


def test_fully_duplicated_file_still_listed_as_a_source(package_rules):
    raw = pd.read_excel(EXPORT, dtype=str, nrows=20)
    df, rep = load_exports([('a.xlsx', _xlsx(raw)), ('b.xlsx', _xlsx(raw))])
    _, info = analyze(df, package_rules, rep.files)
    assert info.source_files == ['a.xlsx', 'b.xlsx']


def _small(n=5):
    return pd.read_excel(EXPORT, dtype=str, nrows=n)


def test_unreadable_workbooks_are_reported_not_raised():
    import zipfile
    good = _xlsx(_small())
    ole = bytes.fromhex('D0CF11E0A1B11AE1') + b'\0' * 512
    src, out = zipfile.ZipFile(io.BytesIO(good)), io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for item in src.infolist():
            data = src.read(item)
            z.writestr(item, data[:len(data) // 2] if item.filename.endswith('sheet1.xml') else data)
    docx = io.BytesIO()
    with zipfile.ZipFile(docx, 'w') as z:
        z.writestr('word/document.xml', '<w/>')
    for name, data in (('locked.xlsx', ole), ('cut.xlsx', out.getvalue()), ('doc.xlsx', docx.getvalue())):
        df, rep = load_exports([(name, data)])
        assert df is None and name in rep.unreadable, (name, rep.unreadable)
        assert any('cannot be read' in p for p in rep.problems())


def test_excel_serial_dates_and_blank_rows():
    raw = _small()
    raw['Created'] = ['46000.33', '46001', '46002.5', '46003.75', '46004']
    blank = pd.DataFrame([[None] * len(raw.columns)] * 3, columns=raw.columns)
    df, rep = load_exports([('serial.xlsx', _xlsx(pd.concat([raw.iloc[:2], blank, raw.iloc[2:]])))])
    assert not rep.problems() and rep.rows == 5 and rep.unparsed_dates == 0
    assert rep.rows_per_file == {'serial.xlsx': 5}
    assert df['Created'].iloc[0] == pd.Timestamp('2025-12-09 07:55:12')


def test_all_dates_unreadable_says_why():
    raw = _small()
    raw['Created'] = 'not a date'
    df, rep = load_exports([('bad.xlsx', _xlsx(raw))])
    assert df is None
    assert any('unreadable Created date' in p for p in rep.problems())


def test_stray_number_in_created_is_not_a_date():
    raw = _small()
    raw.loc[0, 'Created'] = '12345'
    df, rep = load_exports([('stray.xlsx', _xlsx(raw))])
    assert rep.rows == 4 and rep.unparsed_dates == 1
    assert df['Created'].min().year > 2000


def test_tiny_file_message_is_plain():
    df, rep = load_exports([('tiny.xlsx', b'abc')])
    assert df is None and 'engine' not in ' '.join(rep.problems())


def test_gap_between_files_is_not_zero_tickets(example_rules):
    from ticket_analysis.export.common import ExportContext
    from ticket_analysis.pipeline.releases import release_impact
    raw = _sheet()
    created = pd.to_datetime(raw['Created'], format='mixed')
    full_df, _ = load_exports([str(EXPORT)])
    full, _ = analyze(full_df, example_rules)
    rel = example_rules.releases['releases']
    want = release_impact(full[full['platform'] == 'macOS'], rel).set_index('name')

    a, b = raw[created < '2031-04-29'], raw[created >= '2031-05-13']
    df, rep = load_exports([('a.xlsx', _xlsx(a)), ('b.xlsx', _xlsx(b))])
    assert rep.gaps and str(rep.gaps[0][0]) == '2031-04-29'
    assert any('No loaded file covers' in w for w in rep.warnings())
    out, info = analyze(df, example_rules)
    got = release_impact(out[out['platform'] == 'macOS'], rel).set_index('name')
    bravo = [r for r in rel if 'Bravo' in r['name']][0]['name']
    # Half the baseline is missing; the rest is measured, not read as zero tickets.
    assert abs(got.loc[bravo, 'baseline_per_day'] - want.loc[bravo, 'baseline_per_day']) < 3
    assert got.loc[bravo, 'baseline_days'] < want.loc[bravo, 'baseline_days']

    a, b = raw[created < '2031-04-01'], raw[created >= '2031-10-01']
    df, rep = load_exports([('a.xlsx', _xlsx(a)), ('b.xlsx', _xlsx(b))])
    out, info = analyze(df, example_rules)
    got = release_impact(out[out['platform'] == 'macOS'], rel).set_index('name')
    assert got.loc[bravo, 'business_days'] == 0 and pd.isna(got.loc[bravo, 'excess_tickets'])
    weekly = ExportContext.build(out, info, example_rules).aggregate_tables()['Weekly trend']
    weeks = pd.to_datetime(weekly['week'])
    assert not ((weeks > '2031-04-07') & (weeks < '2031-09-22')).any()


def test_monthly_sheet_marks_partial_months_and_counts_whole_tickets(analyzed, package_rules):
    from ticket_analysis.export.common import ExportContext
    from ticket_analysis.pipeline.releases import coverage
    out, info = analyzed
    ctx = ExportContext.build(out, info, package_rules, start='2031-03-15', end='2031-05-10',
                              data_range=coverage(out))
    monthly = ctx.aggregate_tables()['Monthly by theme']
    assert monthly['month'].tolist() == ['2031-03', '2031-04', '2031-05']
    assert monthly['partial'].tolist() == [True, False, True]
    themes = monthly.drop(columns=['month', 'partial'])
    assert all(pd.api.types.is_integer_dtype(t) for t in themes.dtypes)
    assert themes.to_numpy().sum() == len(ctx.mac)


def test_free_text_columns_are_the_rule_text_fields():
    from ticket_analysis.pipeline.privacy import FREE_TEXT_COLUMNS
    from ticket_analysis.pipeline.rules import TEXT_FIELDS
    assert set(FREE_TEXT_COLUMNS) == set(TEXT_FIELDS)


def _split_load(raw, before, after_from, rules):
    created = pd.to_datetime(raw['Created'], format='mixed')
    a, b = raw[created < before], raw[created >= after_from]
    df, rep = load_exports([('a.xlsx', _xlsx(a)), ('b.xlsx', _xlsx(b))])
    out, info = analyze(df, rules, rep.files)
    return out, info, rep


def test_overlapping_files_have_no_false_gap(example_rules):
    from ticket_analysis.pipeline.releases import release_impact
    raw = _sheet()
    created = pd.to_datetime(raw['Created'], format='mixed')
    raw = raw[created.dt.date != pd.Timestamp('2031-07-04').date()]
    one, rep1 = load_exports([('all.xlsx', _xlsx(raw))])
    out1, _ = analyze(one, example_rules)
    out2, _, rep2 = _split_load(raw, '2031-07-05', '2031-06-15', example_rules)
    assert rep2.gaps == [] and rep2.coverage == rep1.coverage
    rel = [{'name': 'R', 'start': '2031-07-14', 'rollout_business_days': 5}]
    mac1, mac2 = out1[out1['platform'] == 'macOS'], out2[out2['platform'] == 'macOS']
    assert release_impact(mac1, rel, data_range=rep1.coverage).equals(
        release_impact(mac2, rel, data_range=rep2.coverage))


def test_weekend_only_gap_is_not_a_gap(example_rules):
    raw = _sheet()
    _, _, rep = _split_load(raw, '2031-06-07', '2031-06-09', example_rules)
    assert rep.gaps == [] and len(rep.coverage) == 1
    assert not any('No loaded file covers' in w for w in rep.warnings())


def test_exports_name_the_gap(example_rules):
    from ticket_analysis.app.charts import trend as chart
    from ticket_analysis.export.common import ExportContext
    from ticket_analysis.export.methodology import methodology_note
    from ticket_analysis.export.static_html import build_snapshot
    from ticket_analysis.pipeline import metrics as M
    raw = _sheet()
    out, info, rep = _split_load(raw, '2031-04-01', '2031-10-01', example_rules)
    ctx = ExportContext.build(out, info, example_rules, data_range=rep.coverage)
    gap = f'{rep.gaps[0][0]} to {rep.gaps[0][1]}'
    assert gap in methodology_note(ctx) and gap in build_snapshot(ctx)
    wk = M.trend(ctx.mac, 'week', start=ctx.start, end=ctx.end, ranges=rep.coverage)
    assert any(v is None for v in chart(wk, 'week').data[0].y)
    assert build_snapshot(ctx).count('<polyline') == 2


def test_daily_chart_breaks_on_missing_weekday_not_weekend():
    from ticket_analysis.app.charts import trend as chart
    days = pd.to_datetime(['2031-04-17', '2031-04-18', '2031-04-21', '2031-05-01', '2031-05-02'])
    y = chart(pd.DataFrame({'day': days, 'tickets': [5, 6, 7, 8, 9]}), 'day').data[0].y
    assert sum(v is None for v in y) == 1


@pytest.mark.parametrize('raw,want', [
    ('Unknown', ('', '')), ('TBD', ('', '')), ('-', ('', '')), ('unknown - MacBook Pro', ('', 'MacBook Pro')),
    ('mac-000001 - Standard Laptop', ('MAC-000001', 'Standard Laptop')), ('MAC-000001', ('MAC-000001', 'MAC-000001')),
])
def test_split_asset_placeholders_and_case(raw, want):
    from ticket_analysis.pipeline.load import split_asset
    assert split_asset(raw) == want


def test_bare_model_name_keeps_its_case():
    from ticket_analysis.pipeline.load import split_asset
    assert split_asset('MacBook Pro') == ('MACBOOK PRO', 'MacBook Pro')


def test_header_repeated_after_strip_is_reported():
    df = _sheet()
    df['Description '] = 'second copy'
    out, rep = load_exports([('dupe.xlsx', _xlsx(df))])
    assert out is None
    assert 'more than one column named "Description"' in rep.unreadable['dupe.xlsx']


def test_na_words_stay_text():
    df = pd.read_excel(EXPORT, dtype=str, nrows=3)
    df['Location'] = ['NA', 'None', '']
    df['Close notes'] = ['N/A', 'NULL', 'fixed']
    out, _ = load_exports([('na.xlsx', _xlsx(df))])
    assert list(out['Location']) == ['NA', 'None', '']
    assert list(out['Close notes']) == ['N/A', 'NULL', 'fixed']


def test_null_words_are_blank_in_coded_columns(example_rules):
    from ticket_analysis.pipeline.tags import Tagger
    df = pd.read_excel(EXPORT, dtype=str, nrows=4)
    df['Number'] = ['N/A', 'N/A', 'INC0000001', 'INC0000002']
    df['Time to first escalation'] = ['N/A', 'None', 'NULL', '1 Day']
    df['Asset'] = ['nan', 'NaN', 'MAC-1 - MacBook', 'none']
    df['Close notes'] = ['None', 'NULL', 'n/a', 'replaced the battery and tested']
    df['Location'] = 'NA'
    out, rep = load_exports([('nulls.xlsx', _xlsx(df))])
    assert rep.duplicate_numbers == [] and len(out) == 4
    assert out['escalated'].tolist() == [False, False, False, True]
    assert out['asset_id'].tolist() == ['', '', 'MAC-1', '']
    assert (out['Location'] == 'NA').all()
    tagger = Tagger(example_rules.tags)
    assert [tagger.is_low_information(c) for c in out['Close notes']] == [True, True, True, False]


def test_repeated_optional_column_keeps_first_copy():
    df = pd.read_excel(EXPORT, dtype=str, nrows=3)
    df['Notes'] = 'a'
    df['Notes '] = 'b'
    out, rep = load_exports([('notes.xlsx', _xlsx(df))])
    assert not rep.problems() and (out['Notes'] == 'a').all()


@pytest.mark.parametrize('value', ['14:30', '9:15 AM', 'now', '2031', 'March 2031', 'Dec 9', '-5', '12:00:00',
                                   '1899-12-25 00:00:00', '0001-12-09 00:00:00'])
def test_partial_or_out_of_range_created_is_unreadable(value):
    assert parse_created(pd.Series([value])).isna().all()


@pytest.mark.parametrize('value', ['2031-01-06 09:00', '06/01/2031 9:00', '06.01.2031', '6 Jan 2031',
                                   'Jan 6, 2031 9:15 AM',
                                   '06-Jan-2031 09:00', '2031-01-06T09:00:00Z', '46000.33'])
def test_full_dates_still_parse(value):
    assert parse_created(pd.Series([value])).notna().all()


def test_time_only_created_cell_does_not_stretch_coverage():
    raw = _sheet()
    clean, _ = load_exports([('a.xlsx', _xlsx(raw))])
    raw.loc[0, 'Created'] = '14:30'
    df, rep = load_exports([('a.xlsx', _xlsx(raw))])
    assert rep.unparsed_dates == 1
    assert len(df) == len(clean) - 1
    assert df['Created'].min() == clean['Created'].iloc[1:].min()


def _damage(xlsx: bytes, cell_xml: str) -> bytes:
    import re
    import zipfile
    src, out = zipfile.ZipFile(io.BytesIO(xlsx)), io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == 'xl/worksheets/sheet1.xml':
                data = re.sub(rb'<c r="B2"[^>]*?(?:/>|>.*?</c>)', cell_xml.encode(), data, count=1)
            z.writestr(item, data)
    return out.getvalue()


@pytest.mark.parametrize('cell', ['<c r="B2" t="s"><v>99999999</v></c>', '<c r="B2"><v>1e400</v></c>'])
def test_damaged_cells_are_reported_not_raised(cell):
    raw = pd.read_excel(EXPORT, dtype=str, nrows=5)
    df, rep = load_exports([('bad.xlsx', _damage(_xlsx(raw), cell))])
    assert df is None
    assert 'damaged' in rep.unreadable['bad.xlsx']


def test_1904_workbook_serial_dates(tmp_path):
    from openpyxl import Workbook
    from openpyxl.utils.datetime import CALENDAR_MAC_1904
    raw = pd.read_excel(EXPORT, dtype=str, nrows=2)
    wb = Workbook()
    wb.epoch = CALENDAR_MAC_1904
    ws = wb.active
    ws.append(list(raw.columns))
    for _, row in raw.iterrows():
        ws.append(list(row))
    col = list(raw.columns).index('Created') + 1
    ws.cell(row=2, column=col, value=44538.5)  # General format: 2025-12-09 12:00 on the 1904 system
    path = tmp_path / 'mac.xlsx'
    wb.save(path)
    df, _ = load_exports([path])
    assert pd.Timestamp('2025-12-09 12:00') in set(df['Created'])


@pytest.mark.parametrize('dates, order, guessed, want', [
    (['05/01/2031 09:00', '06/01/2031 09:00', '13/01/2031 09:00'], 'dmy', False,
     ['2031-01-05', '2031-01-06', '2031-01-13']),
    (['05.01.2031', '06.01.2031 9:00'], 'dmy', True, ['2031-01-05', '2031-01-06']),
    (['01/05/2031', '01/13/2031'], 'mdy', False, ['2031-01-05', '2031-01-13']),
    (['05/01/2031', '6-1-2031'], 'mdy', True, ['2031-05-01', '2031-06-01']),
    (['13/01/2031', '01/14/2031', '05/01/2031'], 'conflict', False, ['2031-01-13', '2031-01-14', '2031-05-01']),
    (['05/01/2031, 09:00:00', '13/01/2031, 10:00:00'], 'dmy', False, ['2031-01-05', '2031-01-13']),
    (['05/01/2031\xa009:00', 'Mon 06/01/2031', '13/01/2031\t10:00'], 'dmy', False,
     ['2031-01-05', '2031-01-06', '2031-01-13']),
    (['99/99/2031', '31/13/2031', '05/01/2031', '13/01/2031'], 'dmy', False,
     ['NaT', 'NaT', '2031-01-05', '2031-01-13']),
])
def test_a_file_reads_all_numeric_dates_in_one_order(dates, order, guessed, want):
    from ticket_analysis.pipeline.load import _order_numeric_dates
    s, got, was_guessed = _order_numeric_dates(pd.Series(dates, dtype=object))
    assert (got, was_guessed) == (order, guessed)
    assert parse_created(s).dt.strftime('%Y-%m-%d').fillna('NaT').tolist() == want


def test_day_first_dates_load_into_their_month_and_a_guess_is_reported():
    raw = _small(4)
    raw['Created'] = ['05/01/2031 09:00', '06/01/2031 09:00', '13/01/2031 09:00', '14/01/2031 09:00']
    df, rep = load_exports([('uk.xlsx', _xlsx(raw))])
    assert df['Created'].dt.month.eq(1).all()
    raw['Created'] = ['05/01/2031 09:00'] * 4
    raw['Number'] = [f'INC{i:07d}' for i in range(4)]
    _, rep = load_exports([('us.xlsx', _xlsx(raw))])
    assert rep.date_order == {'us.xlsx': ('mdy', True)}
    assert any('read month first (05/01/2031 as May 1), since no day above 12' in w for w in rep.warnings())


def test_two_digit_years_are_named_in_the_dropped_date_message():
    raw = _small()
    raw.loc[0, 'Created'] = '05/01/31 10:00'
    raw.loc[1, 'Created'] = 'Mon 05/01/31'
    _, rep = load_exports([('short_year.xlsx', _xlsx(raw))])
    assert rep.unparsed_dates == 2 and rep.short_year_dates == 2
    assert any('2 with a two-digit year' in w for w in rep.warnings())
    raw['Created'] = '05/01/31'
    _, rep = load_exports([('all_short.xlsx', _xlsx(raw))])
    assert any('two-digit year' in p for p in rep.problems())


def test_export_column_named_like_a_derived_flag_is_dropped():
    raw = _small()
    raw['repeat_30d'] = 'False'
    df, rep = load_exports([('extra.xlsx', _xlsx(raw))])
    assert not rep.problems() and 'repeat_30d' not in df


def test_two_unreadable_files_with_one_name_get_a_line_each():
    _, rep = load_exports([('x.xlsx', b'junk'), ('x.xlsx', b'')])
    assert list(rep.unreadable) == ['x.xlsx', 'x.xlsx (2)']
    assert len(rep.problems()) == 2


def test_a_long_run_of_letters_is_searched_for_a_date_in_linear_time():
    import time

    from ticket_analysis.pipeline.load import FULL_DATE
    t0 = time.perf_counter()
    assert not FULL_DATE.search('a' * 20000)
    # Quadratic before: 3 s here. Starting the month-first form only at a word start keeps every yes and no.
    assert time.perf_counter() - t0 < 0.5
    for s in ('Jan 6, 2031', 'xJan 6 2031', '6 Jan 2031', '6thJan 2031', 'Mon, Jan 6th 2031', 'ab1 2031'):
        assert bool(FULL_DATE.search(s)) == (s != 'ab1 2031'), s


def test_load_warnings_count_in_words_and_say_what_follows():
    raw = _small(4)
    raw.loc[0, 'Asset'] = None
    raw.loc[1, 'Created'] = 'not a date'
    raw.loc[3, 'Number'] = raw.loc[2, 'Number']
    _, rep = load_exports([('one.xlsx', _xlsx(raw))])
    w = rep.warnings()
    assert any(x.startswith('1 incident number appears more than once in one file') and 'the newest file' in x
               for x in w)
    assert '1 row has no asset. Such rows count as tickets, but never as repeats or on Repeat devices' in w
    assert any(x.startswith('1 row has an unreadable Created date and was left out') for x in w)
    assert not any('(s)' in x for x in w)
    raw = _small(5)
    raw['Asset'] = None
    _, rep = load_exports([('five.xlsx', _xlsx(raw))])
    assert any(x.startswith('5 rows have no asset.') for x in rep.warnings())


def test_overlapping_exports_keep_the_copy_from_the_newer_export_in_any_order():
    # Next month's export repeats most of this month's tickets with their later close notes.
    raw = _small(6).sort_values('Created').reset_index(drop=True)
    old, new = raw.iloc[:4].copy(), raw.iloc[2:].copy()
    new['Close notes'] = 'Closed later: replaced the keyboard.'
    for order in ([('old.xlsx', old), ('new.xlsx', new)], [('new.xlsx', new), ('old.xlsx', old)]):
        df, rep = load_exports([(n, _xlsx(d)) for n, d in order])
        # The overlap of two exports is what a monthly add expects: a note, not a warning.
        assert len(df) == 6 and rep.duplicate_numbers == [] and len(rep.overlap_numbers) == 2
        assert rep.warnings() == [] and rep.notes() == [
            '2 tickets are in more than one file. Each is kept once: the copy from the newer export (the file whose '
            'newest ticket is latest), which carries the later state and close notes']
        kept = df.set_index('Number').loc[raw['Number'].iloc[2:4], 'source_file']
        assert kept.eq('new.xlsx').all(), kept
        assert set(df.loc[df['Number'].isin(raw['Number'].iloc[:2]), 'source_file']) == {'old.xlsx'}
        # Each file's own dates, for the Leave it out picker: the tickets kept from old.xlsx stop at its second.
        day = raw['Created'].map(lambda v: pd.Timestamp(v).date())
        assert rep.file_dates == {'old.xlsx': (day.iloc[0], day.iloc[3]), 'new.xlsx': (day.iloc[2], day.iloc[5])}
    # Same last date: load order decides, and within one file the first copy is kept.
    df, _ = load_exports([('a.xlsx', _xlsx(raw)), ('b.xlsx', _xlsx(raw))])
    assert set(df['source_file']) == {'a.xlsx'} and len(df) == 6


def test_the_required_columns_are_named_where_a_first_time_user_looks():
    # Before, only docs/HANDOFF.md and the code listed them, so the columns were learned from a refused upload.
    from ticket_analysis import PROJECT_DIR
    from ticket_analysis.app.screens import load_data
    listed = ', '.join(REQUIRED_COLUMNS)
    assert listed in ' '.join((PROJECT_DIR / 'README.md').read_text(encoding='utf-8').split())
    assert listed in load_data.GUIDE


# Plan M7: an export pulled at noon leaves its last day half counted.
def test_export_cut_at_noon_marks_its_last_day_partial_and_rates_leave_it_out():
    from ticket_analysis.pipeline.releases import partial_last_day, release_impact
    raw = _sheet()
    created = pd.to_datetime(raw['Created'])
    last = created.dt.date.max()
    assert partial_last_day(normalize(raw)) is None
    # The last day ends at 11:40, where a usual weekday runs to about 17:30.
    keep = (created.dt.date < last) | (created.dt.hour < 12)
    df, rep = load_exports([('noon.xlsx', _xlsx(raw[keep]))])
    assert rep.partial_day and rep.partial_day[0] == last and rep.partial_day[1].hour < 12
    assert rep.coverage[-1][1] < last
    assert any('looks partial' in n for n in rep.notes())
    # A release whose after phase reaches the last day: the half day is not counted as a quiet business day.
    rel = [{'name': 'R', 'start': str(last - pd.Timedelta(days=14)), 'rollout_business_days': 3}]
    cut = release_impact(df, rel, after_days=40, data_range=rep.coverage)
    whole = release_impact(df, rel, after_days=40, data_range=[(rep.coverage[0][0], last)])
    assert cut.loc[0, 'after_per_day'] > whole.loc[0, 'after_per_day']


def test_full_last_day_and_weekend_last_day_are_not_partial():
    from ticket_analysis.pipeline.releases import partial_last_day
    raw = _sheet()
    df, rep = load_exports([('full.xlsx', _xlsx(raw))])
    assert rep.partial_day is None and rep.coverage[-1][1] == df['Created'].dt.date.max()
    sat = pd.DataFrame({'Created': [pd.Timestamp('2031-03-03 17:30') + pd.Timedelta(days=i) for i in range(5)]
                        + [pd.Timestamp('2031-03-08 10:00')]})
    assert partial_last_day(sat) is None
