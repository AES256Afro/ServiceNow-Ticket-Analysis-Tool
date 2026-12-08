"""Privacy: scrubbing, aggregates-only snapshot, scrubbed workbook (HANDOFF section 8)."""
import io

import pandas as pd
import pytest

from ticket_analysis.export.common import ExportContext
from ticket_analysis.tests.conftest import EXPORT
from ticket_analysis.export.methodology import methodology_note
from ticket_analysis.export.static_html import ASSET_ID, SnapshotPrivacyError, build_snapshot, check_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline.privacy import FREE_TEXT_COLUMNS, PII_PATTERNS, pii_hits, pii_in_text, scrub, scrub_frame


def test_scrub_patterns():
    s = 'Call (555) 012-3456 or mail user123@example.com about INC9000012345 and PRB9000001.'
    out = scrub(s)
    assert '[PHONE]' in out and '[EMAIL]' in out and '[TICKET_NUMBER]' in out
    assert not pii_in_text(out)


def test_synthetic_export_has_pii_before_and_none_after(raw):
    before = pii_hits(raw, FREE_TEXT_COLUMNS)
    assert all(before[k] > 0 for k in PII_PATTERNS)
    after = pii_hits(scrub_frame(raw[FREE_TEXT_COLUMNS]))
    assert sum(after.values()) == 0


@pytest.fixture(scope='module')
def ctx(analyzed, package_rules):
    out, info = analyzed
    return ExportContext.build(out, info, package_rules)


def test_snapshot_has_no_pii_or_free_text(ctx, raw, package_rules):
    html = build_snapshot(ctx)
    # Rule labels (themes, sub-themes, tags) are meant to appear; some synthetic short
    # descriptions happen to equal a sub-theme name.
    labels = {s['name'] for rules in package_rules.subthemes['subthemes'].values() for s in rules}
    labels |= set(package_rules.themes['category_map']) | set(package_rules.tags['tags'])
    assert not pii_in_text(html)
    assert not ASSET_ID.findall(html)
    assert 'INC9' not in html
    for col in FREE_TEXT_COLUMNS:
        for v in raw[col].dropna().unique():
            v = str(v).strip()
            if len(v) >= 20 and v not in labels:
                assert v not in html, f'{col} text leaked into the snapshot: {v[:60]}'
    assert '<script' not in html.lower()
    assert 'http://' not in html and 'https://' not in html
    for r in ('Release Alpha', 'Release Bravo', 'Configuration Change Charlie'):
        assert r in html


def test_snapshot_guard_blocks_pii():
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot('<p>user1@example.com</p>')
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot('<p>MAC-000123</p>')


def test_workbook_is_scrubbed_and_complete(ctx):
    data = build_workbook(ctx)
    sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=str)
    for name in ('Methodology', 'Themes', 'Sub-themes', 'Tag rates', 'Releases', 'Release by theme',
                 'Follow-up 30d', 'Top assets', 'Weekly trend'):
        assert name in sheets, name
    for name, df in sheets.items():
        assert sum(pii_hits(df.fillna('')).values()) == 0, name
    rel = sheets['Releases']
    assert set(rel['name']) == {'Release Alpha', 'Release Bravo', 'Configuration Change Charlie'}


def test_methodology_records_version_window_sources(ctx):
    note = methodology_note(ctx)
    assert ctx.rules.version in note
    assert 'synthetic_export.xlsx' in note
    assert str(ctx.start) in note and str(ctx.end) in note


def test_cli_reports_operator_errors_without_traceback(tmp_path, capsys):
    from ticket_analysis.__main__ import main
    assert main(['check', '--rules', str(tmp_path / 'missing')]) == 2
    assert 'rules folder not found' in capsys.readouterr().err
    assert main(['snapshot', '--export', str(EXPORT), '--out', str(tmp_path / 'no' / 'dir' / 'x.html')]) == 2
    assert 'No such file or directory' in capsys.readouterr().err


def test_workbook_headers_frozen_and_sized(analyzed, package_rules):
    import openpyxl
    out, info = analyzed
    wb = openpyxl.load_workbook(io.BytesIO(build_workbook(ExportContext.build(out, info, package_rules))))
    ws = wb['Themes']
    assert ws.freeze_panes == 'A2' and ws['A1'].font.bold
    assert ws.column_dimensions['A'].width > 20


def test_exports_record_filters(analyzed, package_rules):
    out, info = analyzed
    sub = out[out['Location'] == out['Location'].iloc[0]]
    ctx = ExportContext.build(sub, info, package_rules, filters=[f'Site: {out["Location"].iloc[0]}'])
    assert f'Filters applied: Site: {out["Location"].iloc[0]}' in methodology_note(ctx)
    assert f'filters: Site: {out["Location"].iloc[0]}' in build_snapshot(ctx)
    plain = ExportContext.build(out, info, package_rules)
    assert 'Filters applied: none' in methodology_note(plain)
