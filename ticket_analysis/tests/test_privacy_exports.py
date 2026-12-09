"""Privacy: scrubbing, aggregates-only snapshot, scrubbed workbook (HANDOFF section 8)."""
import io
import subprocess
import sys
import time

import openpyxl
import pandas as pd
import pytest
from openpyxl import load_workbook

from ticket_analysis.__main__ import _date, main
from ticket_analysis.app.state import csv_safe, md
from ticket_analysis.export.common import ExportContext, safe_filters
from ticket_analysis.export.methodology import methodology_note
from ticket_analysis.export.static_html import SnapshotPrivacyError, build_snapshot, check_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.privacy import (ASSET_ID, FREE_TEXT_COLUMNS, PII_PATTERNS, pii_hits, pii_in_text, scrub,
                                              pii_spans, scrub_frame)
from ticket_analysis.pipeline.rules import rules_from_texts, set_version
from ticket_analysis.pipeline.subthemes import SubthemeClassifier
from ticket_analysis.tests.conftest import EXPORT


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
    assert main(['check', '--rules', str(tmp_path / 'missing')]) == 2
    assert 'rules folder not found' in capsys.readouterr().err
    assert main(['check', '--rules', str(EXPORT)]) == 2
    assert 'rules folder is a file, not a folder' in capsys.readouterr().err
    # Refused before the check runs, so a finished result is never lost at the write.
    assert main(['check', '--json', str(tmp_path)]) == 2
    assert 'must name a file in a folder that exists' in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(['findings', '--export', str(EXPORT), '--start', '2031-02-30'])
    assert "'2031-02-30' is not a date (day is out of range for month)" in capsys.readouterr().err
    assert main(['snapshot', '--export', str(EXPORT), '--out', str(tmp_path / 'no' / 'dir' / 'x.html')]) == 2
    assert 'must name a file in a folder that exists' in capsys.readouterr().err


def test_workbook_headers_frozen_and_sized(analyzed, package_rules):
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
    two = ExportContext.build(sub, info, package_rules, filters=['Site: A, B', 'Platform: macOS'])
    meth = pd.read_excel(io.BytesIO(build_workbook(two)), sheet_name='Methodology')
    assert dict(zip(meth['item'], meth['value']))['filters'] == 'Site: A, B; Platform: macOS'


def test_wider_scrub_and_formula_cells(analyzed, package_rules):
    for s in ('+44 20 7946 0958', '5550123456', 'mailto:user%40example.com', 'inc0012345', 'INC 0012345',
              "john.o'neil@example.com", '+1-555-012-3456', 'SCTASK0012345'):
        assert scrub(s).startswith('['), s
    assert scrub('macOS 14.4.1 on 2031-12-31 at 10:45') == 'macOS 14.4.1 on 2031-12-31 at 10:45'
    assert csv_safe('=HYPERLINK("x")') == '\'=HYPERLINK("x")' and csv_safe(3) == 3
    assert '\\!\\[' in md('![](http://x/y.png)')
    out, info = analyzed
    out = out.copy()
    out['kb_articles'] = [list(v) for v in out['kb_articles']]
    first = out.index[out['platform'] == 'macOS'][0]
    out.at[first, 'kb_articles'] = [('KB0099999', '=HYPERLINK("http://e.example","x")')]
    ctx = ExportContext.build(out, info, package_rules)
    aid = ctx.full['asset_id'].iloc[0]
    assert safe_filters([f'Device model: {aid}, MacBook Pro'], ctx.full) == ['Device model: [ASSET], MacBook Pro']
    wb = load_workbook(io.BytesIO(build_workbook(ctx)))
    assert all(c.data_type != 'f' for ws in wb.worksheets for row in ws.iter_rows() for c in row)
    assert any(c.value == '=HYPERLINK("http://e.example","x")' for row in wb['KB article titles'].iter_rows() for c in row)


def test_mobile_device_subtheme_is_a_known_type(package_rules):
    sc = SubthemeClassifier(package_rules.subthemes)
    assert sc.device('Type of Device (iPad | iPhone | Android): JaneDoe iPhone', 'Phone') == 'Unknown'
    assert sc.device('Type of Device (iPad | iPhone | Android): ipad', 'x') == 'iPad'


def test_date_like_version_and_file_name_do_not_block_snapshot(analyzed, package_rules):
    out, info = analyzed
    rules = rules_from_texts({k: set_version(v, '20310612') for k, v in package_rules.texts.items()})
    info = type(info)(**{**info.__dict__, 'source_files': ['incidents 2031-1231 jane@example.com.xlsx']})
    ctx = ExportContext.build(out, info, rules)
    html = build_snapshot(ctx)
    assert '20310612' in html and 'jane@example.com' not in html
    meth = pd.read_excel(io.BytesIO(build_workbook(ctx)), sheet_name='Methodology')
    assert '20310612' in meth['value'].astype(str).tolist()


def test_cli_rejects_reversed_or_empty_window(tmp_path, capsys):
    base = [sys.executable, '-m', 'ticket_analysis', 'methodology', '--export', str(EXPORT), '--out', str(tmp_path / 'm.md')]
    r = subprocess.run(base + ['--start', '2031-03-01', '--end', '2031-01-01'], capture_output=True, text=True)
    assert r.returncode == 2 and 'after --end' in r.stderr
    r = subprocess.run(base + ['--start', '2040-01-01'], capture_output=True, text=True)
    assert r.returncode == 2 and 'reversed' in r.stderr
    r = subprocess.run(base + ['--start', '2031-12-31', '--end', '2031-12-31'], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    # Basic and week-date ISO forms are read as dates and written as YYYY-MM-DD, so the order check holds.
    assert _date('20310105') == '2031-01-05' and _date('2031-W10-1') == '2031-03-03'
    assert main(['methodology', '--export', str(EXPORT), '--out', str(tmp_path / 'm.md'),
                 '--start', '20310301', '--end', '2031-01-01']) == 2
    assert 'after --end 2031-01-01' in capsys.readouterr().err


def test_short_version_does_not_hide_pii_from_the_gate():
    html = '<p>Rules version 5 call 555 123 4567</p>'
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot(html)
    assert scrub('call 07700 900123 or +33 1 23 45 67 89') == 'call [PHONE] or [PHONE]'


@pytest.mark.parametrize('text', ['+44 (0)7700 900123', '+1-555-123-4567x89', '0044 7700 900123',
                                  'phone 555-123-4567 ext. 12', 'call 555-012-3456: away', '07700 900123:',
                                  '01.23.45.67.89', 'tel 06-12-34-56-78', '1-555-012-3456', '+7 (495) 123-45-67',
                                  '+33 (1) 23 45 67 89', '98765 43210'])
def test_more_phone_forms_scrubbed(text):
    assert not any(ch.isdigit() for ch in scrub(text))


@pytest.mark.parametrize('text', ['01.02.2031 12:30', '01-02-2031 12:30', '12-31-2031 20:46:39 - Tech 32',
                                  'macOS 14.4.1 build 23E224', 'Win 10 22H2 19045.3803',
                                  'build 22631.3155', 'Teams 24004.1309.2689.2246', 'at 10:30:45, std::string',
                                  'Serial number unknown', 'see https://kb.example.com/article/KB0012345',
                                  'Status :: Closed', 'Group: Mac :: Tier 2', 'cafe:: ab::cd Time 12:00::',
                                  '/Users/Shared/Jamf', r'C:\Users\Public', 'S/N unknown',
                                  'https://x.service-now.com/kb_view.do?sysparm_article=KB0012345',
                                  'see https://x/kb_view.do?sysparm_article=KB0012345.',
                                  'Serial number confirmed with user. Error 0x8007000E',
                                  'Serial number matched asset; build 22G9013X',
                                  'Serial check passed, error code ABC12345X',
                                  '(see https://x.service-now.com/kb_view.do?sysparm_article=KB0012345).',
                                  'https://x/kb_view.do?sysparm_article=KB0012345!',
                                  'https://wiki.example.com/display/MAC/Jamf+Enrollment#Troubleshooting',
                                  'https://x/page#/route/view', "<a href='https://x/a#top'>",
                                  'Serial number confirmed. IT installed KB5034441 overnight',
                                  'Serial number recorded in asset db. MDM profile v20240115 pushed',
                                  'https://intranet.corp.com/home/dashboard/view',
                                  '0000000000000001 - DO NOT DELETE'])
def test_dates_and_versions_not_scrubbed(text):
    assert scrub(text) == text


@pytest.mark.parametrize('cell', ['http://' * 4600, 'http://x.com/a,' * 2200, 'serial ' * 4600, '::' * 16000,
                                  'serial. ' * 4000, 'http://x#' * 3500, "'a" * 16000, "a'" * 16000,
                                  'serial ' + 'C02XK1ABJG5H ' * 2400, "x''" * 16000, "'''x" * 8000,
                                  'http://a/home/x ' * 2000, 'https://a' + '/home/x' * 4500,
                                  'serial ' + ' ' * 32000, 'Serial\n' + ' ' * 32000, 'Serial:\n' + ' \t' * 16000,
                                  'Serial\n' + '\n ' * 16000, 'Serial (x)' * 3000, 'Serial</td>' * 3000])
def test_new_scrub_patterns_stay_fast_on_long_cells(cell):
    t = time.perf_counter()
    scrub(cell)
    assert time.perf_counter() - t < 0.1


def test_scrub_is_linear_on_long_unbroken_cells():
    t = time.perf_counter()
    scrub('a' * 32767)
    assert time.perf_counter() - t < 0.5


def test_methodology_note_escapes_export_text(analyzed, package_rules):
    out, info = analyzed
    info = type(info)(**{**info.__dict__, 'source_files': ['![y](https:e.example).xlsx']})
    ctx = ExportContext.build(out, info, package_rules, filters=['Site: ![x](https://e.example/p.png)'])
    note = methodology_note(ctx)
    assert '![' not in note and '\\!\\[' in note


def test_cli_export_context_uses_the_whole_export_range(analyzed, package_rules):
    out, info = analyzed
    o2 = out[~((out['platform'] == 'macOS') & (out['Created'] < '2031-01-21'))]
    rng = (o2['Created'].min().date(), o2['Created'].max().date())
    cli = ExportContext.build(o2, info, package_rules).releases()
    app = ExportContext.build(o2, info, package_rules, data_range=rng).releases()
    pd.testing.assert_frame_equal(cli, app)


def test_export_uses_after_days(analyzed, package_rules):
    out, info = analyzed
    a = ExportContext.build(out, info, package_rules, baseline_days=30).releases()
    b = ExportContext.build(out, info, package_rules, baseline_days=30, after_days=20).releases()
    assert ExportContext.build(out, info, package_rules, baseline_days=30, after_days=20).methodology()[
        'release_after_days'] == 20
    assert list(a['after_per_day']) != list(b['after_per_day'])


def test_snapshot_states_after_days(analyzed, package_rules):
    out, info = analyzed
    doc = build_snapshot(ExportContext.build(out, info, package_rules, baseline_days=30, after_days=12))
    assert 'The after phase is the 12 business days after the rollout' in ' '.join(doc.split())
    # The release table shows the baseline days actually used; the methodology line counts distinct templates.
    assert '>Baseline days</th>' in doc and 'template lines found)' in doc


def test_check_input_errors_exit_2(tmp_path, capsys):
    bad = tmp_path / 'e.json'
    bad.write_text('{}')
    assert main(['check', '--expected', str(bad)]) == 2
    for planted in ('[{"foo": 1}]', '["Release Alpha"]', '[{"name": "A", "extra_tickets_total": "40"}]',
                    '[{"name": "A", "extra_tickets_total": NaN}]'):
        bad.write_text('{"android_tickets": 15, "planted_releases": %s}' % planted)
        assert main(['check', '--expected', str(bad)]) == 2
    bad.write_text('{"android_tickets": "15", "planted_releases": []}')
    assert main(['check', '--expected', str(bad)]) == 2
    assert main(['check', '--export', str(tmp_path / 'missing.xlsx')]) == 2
    truth = tmp_path / 't.csv'
    truth.write_text('a,b\n1,2\n')
    assert main(['check', '--truth', str(truth)]) == 2
    assert main(['methodology', '--export', str(EXPORT), '--out', str(tmp_path / 'm.md'),
                 '--start', '2031-03-01', '--end', '2031-01-01']) == 2
    assert 'Traceback' not in capsys.readouterr().err


def test_export_odds_and_ends(ctx):
    from ticket_analysis.export.static_html import hbar
    from ticket_analysis.mdtext import escape
    assert escape('a_*x*_.xlsx', links_only=True) == r'a\_\*x\*\_.xlsx'
    assert escape('synthetic_export.xlsx', links_only=True) == 'synthetic_export.xlsx'
    svg = hbar(['A theme name that is far too long to fit in the label column'], [3], 't')
    assert '…' in svg and '<title>A theme name that is far too long to fit in the label column</title>' in svg


def test_workbook_empty_sheets_say_so(ctx):
    mobile = ctx.full[ctx.full['platform'] == 'mobile']
    wb = openpyxl.load_workbook(io.BytesIO(build_workbook(ExportContext.build(mobile, ctx.info, ctx.rules))))
    for ws in wb.worksheets:
        assert ws['A1'].value, ws.title
        assert ws.max_row > 1 or ws.title == 'Methodology', ws.title
    assert wb['Tag matrix']['A2'].value == 'No data for this selection.'


def test_methodology_mentions_ignore_patterns(ctx, example_rules):
    from dataclasses import replace
    assert '2 ignore pattern(s)' in methodology_note(ctx)
    assert 'ignore pattern' not in methodology_note(replace(ctx, rules=example_rules))


def test_methodology_defines_repeat_share(ctx):
    assert 'Repeats (30 days before): ' + M.REPEAT_DEFINITION in ' '.join(methodology_note(ctx).split())


def test_snapshot_and_workbook_define_repeat_share(ctx):
    from ticket_analysis.pipeline.metrics import REPEAT_DEFINITION
    assert 'Repeats (30 days before): ' + REPEAT_DEFINITION.split(';')[0] in build_snapshot(ctx)
    ws = openpyxl.load_workbook(io.BytesIO(build_workbook(ctx)))['Methodology']
    assert any(r[0].value == 'repeat_30d' and r[1].value == REPEAT_DEFINITION for r in ws.iter_rows())


@pytest.mark.parametrize('cmd', ['workbook', 'snapshot', 'methodology'])
def test_cli_refuses_to_overwrite_its_input(tmp_path, capsys, cmd):
    import shutil
    src = tmp_path / 'in.xlsx'
    shutil.copy(EXPORT, src)
    before = src.read_bytes()
    assert main([cmd, '--export', str(src), '--out', str(src)]) == 2
    assert 'overwrite an input' in capsys.readouterr().err
    assert src.read_bytes() == before


def test_check_refuses_to_write_its_json_over_an_input(capsys):
    from ticket_analysis import PROJECT_DIR
    assert main(['check', '--json', str(PROJECT_DIR / 'synthetic_data' / 'ground_truth.csv')]) == 2
    assert 'overwrite an input' in capsys.readouterr().err


def test_cli_refuses_to_write_over_a_rules_file(tmp_path):
    import shutil

    from ticket_analysis import DEFAULT_RULES_DIR
    rules = tmp_path / 'rules'
    shutil.copytree(DEFAULT_RULES_DIR, rules)
    before = (rules / 'themes.yaml').read_text()
    rc = main(['methodology', '--export', str(EXPORT),
               '--rules', str(rules), '--out', str(rules / 'themes.yaml')])
    assert rc == 2 and (rules / 'themes.yaml').read_text() == before


def test_cli_refuses_a_hard_link_or_other_case_of_an_input(tmp_path, capsys):
    import os
    import shutil
    src = tmp_path / 'exp.xlsx'
    shutil.copy(EXPORT, src)
    before = src.read_bytes()
    os.link(src, tmp_path / 'hard.xlsx')
    assert main(['methodology', '--export', str(src), '--out', str(tmp_path / 'hard.xlsx')]) == 2
    if (tmp_path / 'EXP.xlsx').exists():  # case-insensitive filesystem, as on macOS by default
        assert main(['methodology', '--export', str(src), '--out', str(tmp_path / 'EXP.xlsx')]) == 2
    assert src.read_bytes() == before


def test_lower_case_asset_id_hidden_in_filter_labels():
    from ticket_analysis.pipeline.load import split_asset
    aid, model = split_asset('mac-012345')
    full = pd.DataFrame({'asset_id': [aid]})
    assert safe_filters([f'Device model: {model}'], full) == ['Device model: [ASSET]']
    assert safe_filters(['Device model: mac-012345'], full) == ['Device model: [ASSET]']


_NETWORK_IDS_PATHS_SERIALS = [
    ('IP 10.20.30.40', '10.20.30.40'), ('gw 192.168.1.100.', '192.168.1.100'), ('link fe80::1 down', 'fe80::1'),
    ('mac 00:1A:2B:3C:4D:5E', '00:1A:2B:3C:4D:5E'), ('mac 00-1a-2b-3c-4d-5e', '00-1a-2b-3c-4d-5e'),
    ('https://x.example.com/reset?token=abc123SECRET', 'abc123SECRET'), ('Serial C02XK1ABJG5H', 'C02XK1ABJG5H'),
    ('S/N: C02XK1ABJG5H', 'C02XK1ABJG5H'), (r'\\fileserver\home$\jsmith\docs', 'jsmith'),
    ('/Users/jsmith/Library/Logs', 'jsmith'), ('::ffff:192.168.5.20', '168.5.20'),
    ('Serial Number (system): C02XL0GHJGH5', 'C02XL0GHJGH5'), ('SN: C02XL0GHJGH5', 'C02XL0GHJGH5'),
    ('Serial number of the device is C02XL0GHJGH5', 'C02XL0GHJGH5'), ('arp a4:83:e7:1:2:3', 'e7:1:2'),
    ('https://x/kb_view.do?sysparm_article=KB0012345&token=abc', 'token=abc'),
    ('https://app.example.com/cb#access_token=ya29.a0AfH6&token_type=Bearer', 'ya29'),
    ('https://x/kb_view.do?sysparm_article=KB1#tok', '#tok'),
    ('Serial number, C02XL0GHJGH5', 'C02XL0GHJGH5'),
    ("https://wiki.corp.com/pages/Bob's-guide?token=SECRET123", 'SECRET123'),
    (r"C:\Users\O'Brien\Desktop", 'Brien'), ("/Users/o'neil/Library", 'neil'),
    ('Serial numbers: C02XK1ABJG5H, C02XK1ABJG5J', 'C02XK1ABJG5J'), ('Serial: C02XK1ABJG5H C02XK1ABJG5J', 'G5J'),
    ('S/N C02XK1ABJG5H and FVFXK1ABJG5J', 'FVFXK1ABJG5J'),
    ('ls -la /export/home/jsmith', 'jsmith'), ('Mount //fs01/home/jsmith failed', 'jsmith'),
    ('Mapped smb://fs01.corp.com/home/jsmith on the Mac', 'jsmith'), ('/net/fs01/home/jsmith', 'jsmith'),
    (" ''jsmith@corp.com''", 'jsmith'), ('S/N. C02XL0GHJGH5', 'C02XL0GHJGH5'),
    ('Serial number: approx. C02XL0GHJGH5', 'C02XL0GHJGH5'),
    ('Serial number (i.e. on the box): C02XL0GHJGH5', 'C02XL0GHJGH5'),
    ('https://x/kb_view.do?sysparm_article=KB1;jsessionid=ABCDEF123', 'ABCDEF123'),
    ('https://x/kb_view.do?sysparm_article=KB12,token=abcdef', 'abcdef'),
    (r'C:\Users\jsmith\AppData', 'jsmith'), ('user jsmith@CORP', 'jsmith'),
]


@pytest.mark.parametrize('text,secret', _NETWORK_IDS_PATHS_SERIALS)
def test_network_ids_paths_and_serials_scrubbed(text, secret):
    out = scrub(text)
    assert secret not in out and scrub(out) == out


def test_lower_case_export_file_name_does_not_block_the_snapshot(analyzed, package_rules):
    import dataclasses
    out, info = analyzed
    info = dataclasses.replace(info, source_files=['snow-20261201.xlsx'])
    assert 'snow-20261201' in build_snapshot(ExportContext.build(out, info, package_rules))


def test_scrubbed_url_keeps_its_delimiter_and_quote():
    assert scrub("<a href='https://x/a?t=1'>") == "<a href='https://x/a?[URL_QUERY]'>"
    assert scrub('https://x/cb#access_token=abc&t=1') == 'https://x/cb#[URL_QUERY]'


@pytest.mark.parametrize('text, want', [
    ('https://jsmith:Secr3t@intranet/x', 'https://[URL_USER]@intranet/x'),
    ('http://admin:hunter2@printer01:8080/', 'http://[URL_USER]@printer01:8080/'),
    ('https://jsmith:Secr3t@10.0.0.5/x', 'https://[URL_USER]@[IP]/x'),
    ('https://jsmith:Secr3t@intranet.corp/x', 'https://[URL_USER]@intranet.corp/x'),
    ('smb://CORP;jsmith:pw@fs01/share', 'smb://[URL_USER]@fs01/share'),
    ('ftp://anon@files.corp/pub', 'ftp://[URL_USER]@files.corp/pub'),
    ('https://svc:P@ssw0rd@intranet/app', 'https://[URL_USER]@intranet/app'),
    ('https://user@CORP:pw@host/', 'https://[URL_USER]@host/'),
    ('1.https://admin:Secret@intranet/x', '1.https://[URL_USER]@intranet/x'),
    ('--https://admin:Secret@intranet/x', '--https://[URL_USER]@intranet/x'),
    ("https://jsmith:it's@host/", 'https://[URL_USER]@host/'),
    ('see https://intranet/x and mail jsmith@corp.com', 'see https://intranet/x and mail [EMAIL]'),
])
def test_url_user_and_password_scrubbed(text, want):
    assert scrub(text) == want
    assert scrub(want) == want
    assert scrub("path '/Users/jsmith' gone") == "path '/Users/[USER_PATH]' gone"
    assert scrub("'jsmith@corp.com'") == "'[EMAIL]'" and scrub("o'brien@corp.com") == '[EMAIL]'


@pytest.mark.parametrize('text,kept', [
    ('S/N 5CD0123ABC, 0x80073CF3 during Store install', '0x80073CF3'),
    ('Serial: 5CD0123ABC KB5034441 failed to install', 'KB5034441'),
    ('Serial: C02XK1JZJGH5 / MacBookPro18 battery', 'MacBookPro18'),
    ('serial C02XK1JZJGH5 W10X64ENT image', 'W10X64ENT'),
])
def test_serial_list_stops_at_codes_that_are_not_serials(text, kept):
    out = scrub(text)
    assert kept in out and '[SERIAL]' in out and scrub(out) == out


def test_serial_scrub_is_idempotent_with_a_second_unlabelled_serial():
    once = scrub('Serial C02XK1JZJGH5 replaced with 5CD0123ABC by vendor')
    assert scrub(once) == once


_QUOTED_BRACKETED_LISTED = [
    ("WHERE mail='''jsmith@corp.com'''", 'jsmith'), ('Device [S/N: 5CG1234XYZ] reimaged', '5CG1234XYZ'),
    ('[Serial number: C02XK1ABJG5H]', 'C02XK1ABJG5H'), ('Repro: https://wiki.corp/kb12\xa0/home/jsmith/app.log', 'jsmith'),
    ('logs: https://x.com/a,/Users/jsmith/Library/Logs', 'jsmith'), ('Serials:\nPF3K9X2M\nPF3K9X2N', 'PF3K9X2N'),
    ('S/N from caller (+44 7700 900123 ext 12) is C02XK1ABJG5H', 'C02XK1ABJG5H'),
]


@pytest.mark.parametrize('text,secret', _QUOTED_BRACKETED_LISTED)
def test_quoted_bracketed_and_listed_identifiers_scrubbed(text, secret):
    assert secret not in scrub(text)


@pytest.mark.parametrize('text', ['(https://intranet.corp/home/dashboard)', '[KB](https://intranet.corp/home/dashboard)',
                                  'url=https://intranet.corp/home/dashboard', 'Serial: KB5034441 pending',
                                  'S/N 0x80070005'])
def test_web_paths_and_codes_next_to_labels_kept(text):
    assert scrub(text) == text


def test_scrub_is_idempotent_on_random_ticket_text():
    import random
    tokens = ['Serial', 'S/N:', 'SN:', 'C02XK1ABJG5H', '5CD0123ABC', 'PF3K9X2M', 'KB5034441', '0x80070005', 'and', ',',
              '/', '.', 'IT', 'Error', 'jsmith@corp.com', "'''a@b.co'''", '+44 7700 900123', 'ext 12', '(555) 012-3456',
              'https://x.com/home/a?t=1', '/home/jsmith', 'C:\\Users\\jdoe', '10.0.0.1', 'fe80::1', '00:1A:2B:3C:4D:5E',
              'INC0012345', 'user', 'replaced', 'with', 'by', 'vendor', '[', ']', '\n']
    rng = random.Random(7)
    for _ in range(3000):
        text = ' '.join(rng.choice(tokens) for _ in range(rng.randint(3, 14)))
        once = scrub(text)
        assert scrub(once) == once, text


@pytest.mark.parametrize('text,want', [
    ('Serial: C02XK1ZZJGH5\nRMA12345678 opened with Apple', 'Serial: [SERIAL]\nRMA12345678 opened with Apple'),
    ('Serial: C02XK1ZZJGH5\r\nPO45001234 shipped', 'Serial: [SERIAL]\r\nPO45001234 shipped'),
    ('Serial numbers:\n- C02XK1ZZJGH5\n- C02XK1ZZJGH6', 'Serial numbers:\n- [SERIAL]\n- [SERIAL]'),
    ('Serial numbers:\n1. C02XK1ZZJGH5\n2. C02XK1ZZJGH6', 'Serial numbers:\n1. [SERIAL]\n2. [SERIAL]'),
    ('Serial Number\nC02XK1ZZJGH5', 'Serial Number\n[SERIAL]'),
    ('Serial numbers: C02XK1ABJG5H, C02XK1ABJG5J', 'Serial numbers: [SERIAL], [SERIAL]'),
    ('serials were checked\nPO45001234 raised', 'serials were checked\nPO45001234 raised'),
    ('555-123-4567:555-123-4568:555-123-4569:555-123-4570', '[PHONE]:[PHONE]:[PHONE]:[PHONE]'),
    ('meeting 555-0123 at 12:30', 'meeting [PHONE] at 12:30'),
    ('https://intranet/a|/Users/jsmith/Desktop', 'https://intranet/a|/Users/[USER_PATH]/Desktop'),
])
def test_serial_lists_keep_their_layout_and_phone_chains_scrub(text, want):
    assert scrub(text) == want


def test_scrub_frame_handles_unhashable_cells_and_duplicate_names():
    df = pd.DataFrame([[['a'], 'x a@b.com', 1], [{'k': 1}, 'y a@b.com', 2]], columns=['l', 't', 't'])
    out = scrub_frame(df)
    assert out.iloc[:, 0].tolist() == [['a'], {'k': 1}]
    assert out.iloc[:, 1].tolist() == ['x [EMAIL]', 'y [EMAIL]'] and out.iloc[:, 2].tolist() == [1, 2]


@pytest.mark.parametrize('text', ['Serial number\nOffice365 reinstalled for user',
                                  'Check serial number\nWindows11 update pending',
                                  'Need serial number\n1. Office365 repair\n2. Reboot',
                                  'Serial number\nWIN10UPGRADE then reboot', 'window 1800-2000 tonight', '0900-1730 Mon-Fri',
                                  'Serial number:\nOffice365 reinstalled', 'Serial:\nWindows10 upgrade done'])
def test_next_line_words_and_clock_ranges_kept(text):
    assert scrub(text) == text


@pytest.mark.parametrize('text', ['Serial: C02ſK1ABJG5H', 'Serial: C02KK1ABJG5H'])
def test_serial_with_case_folding_letters_scrubbed(text):
    assert scrub(text) == 'Serial: [SERIAL]'


def test_scrub_frame_rebuilds_categories():
    df = pd.DataFrame({'c': pd.Categorical(['a@b.com', 'x'], categories=['a@b.com', 'x', 'secret@c.com'])})
    out = scrub_frame(df)['c']
    assert isinstance(out.dtype, pd.CategoricalDtype) and list(out.cat.categories) == ['[EMAIL]', 'x']


@pytest.mark.parametrize('text,want', [
    ('Serial number\nC02XK1ZZJGH5 (from box)', 'Serial number\n[SERIAL] (from box)'),
    ('Serial number\nC02XK1ZZJGH5.', 'Serial number\n[SERIAL].'),
    ('Serial number\nc02xk1zzjgh5', 'Serial number\n[SERIAL]'),
    ('Serial Number (system):\nC02XK1ABJG5H', 'Serial Number (system):\n[SERIAL]'),
    ('Serial number:\n\nC02XK1ABJG5H', 'Serial number:\n\n[SERIAL]'),
    ('SerialNumber\r\n------------\r\n5CD1234XYZ', 'SerialNumber\r\n------------\r\n[SERIAL]'),
    ('<td>Serial Number</td>\n<td>C02XK1ABJG5H</td>', '<td>Serial Number</td>\n<td>[SERIAL]</td>'),
    ('Serial number:\n\nOffice365 reinstalled', 'Serial number:\n\nOffice365 reinstalled'),
    ('Serial:\n\n5CD1234XYZ\n\n5CD1234XYA', 'Serial:\n\n[SERIAL]\n\n[SERIAL]'),
    ('Serial numbers:\n\n- 5CD1234XYZ\n\n- 5CD1234XYA', 'Serial numbers:\n\n- [SERIAL]\n\n- [SERIAL]'),
    ('SerialNumber  \r\r\n5CD1234XYZ  \r\r\n', 'SerialNumber  \r\r\n[SERIAL]  \r\r\n'),
    ('Serial port (COM1):\n\nUSB3HUB12 connected', 'Serial port (COM1):\n\nUSB3HUB12 connected'),
    ('Serial: 5CD1234XYZ\nC02XK1ABJG5H\r', 'Serial: [SERIAL]\n[SERIAL]\r'),
    ('Serial:\r\nc02xk1abjg5h\r', 'Serial:\r\n[SERIAL]\r'),
    ('Serial: 5CD1234XYZ\nC02XK1ABJG5H\r more', 'Serial: [SERIAL]\n[SERIAL]\r more'),
])
def test_serial_on_the_next_line_without_colon(text, want):
    assert scrub(text) == want


def test_cli_refuses_a_new_file_in_the_rules_folder(tmp_path, capsys):
    import shutil
    from ticket_analysis import DEFAULT_RULES_DIR
    from ticket_analysis.__main__ import _main
    rules = tmp_path / 'rules'
    shutil.copytree(DEFAULT_RULES_DIR, rules)
    out = rules / 'mobile_new.yaml'
    assert _main(['snapshot', '--export', str(EXPORT), '--rules', str(rules), '--out', str(out)]) == 2
    assert 'rules folder' in capsys.readouterr().err
    assert not out.exists()


def test_legacy_windows_profile_path():
    assert scrub(r'C:\Documents and Settings\jsmith\Desktop') == r'C:\Documents and Settings\[USER_PATH]\Desktop'
    assert scrub(r'C:\Documents and Settings\All Users\x') == r'C:\Documents and Settings\All Users\x'


def test_cli_rules_folder_check_ignores_case(tmp_path, capsys):
    import shutil
    from ticket_analysis import DEFAULT_RULES_DIR
    from ticket_analysis.__main__ import _main
    rules = tmp_path / 'rcli'
    shutil.copytree(DEFAULT_RULES_DIR, rules)
    if not (tmp_path / 'RCLI').exists():
        pytest.skip('case-sensitive file system')
    out = tmp_path / 'RCLI' / 'mobile_new.yaml'
    assert _main(['methodology', '--export', str(EXPORT), '--rules', str(rules), '--out', str(out)]) == 2
    assert 'rules folder' in capsys.readouterr().err



def test_span_replay_gives_the_same_text_as_scrub():
    import random
    from ticket_analysis.pipeline.privacy import _replay
    rnd = random.Random(57)
    pieces = ['jane.doe@example.com', '+44 7700 900123', '10.1.2.3', 'a4-83-e7-01-02-03', 'https://u:pw@intranet/x?t=1',
              r'C:\Users\jsmith\x', '/home/jsmith', 'jsmith@CORP', 'INC0012345', 'Serial numbers for a@b.com:',
              'S/N: C02XK1ABJG5H', 'C02XK1ABJG5H', '\n', 'word', '2031-03-03 10:30', 'DB_PASSWORD=Hunter2!',
              'Cookie: a=1; b=2', 'ABCD-EFGH-IJKL-MNOP-QRST-UVWX', '"password": "x1"', 'Password:', 'Hunter2!',
              'token: expired', 'x.example.com/cb#code=abc1']
    for _ in range(2000):
        text = rnd.choice([' ', '', ', ']).join(rnd.choice(pieces) for _ in range(rnd.randint(1, 14)))
        assert _replay(text)[0] == scrub(text), text


def test_fmt_edge_values():
    from ticket_analysis.export.static_html import fmt
    assert [fmt(x) for x in (0.001, -0.001, 1.5, 3.0, pd.NA, float('nan'))] == ['0', '0', '1.5', '3', '', '']


def test_release_named_like_a_password_label_does_not_block_the_snapshot(analyzed, package_rules):
    """"LAPS password: change by theme" read to the privacy check as a disclosed password."""
    name = 'Configuration Change Charlie'
    assert name in package_rules.texts['releases']
    out, info = analyzed
    for new in ('LAPS password', 'iOS passcode'):
        texts = dict(package_rules.texts, releases=package_rules.texts['releases'].replace(name, new))
        assert f'Change by theme for {new}' in build_snapshot(ExportContext.build(out, info, rules_from_texts(texts)))


def test_export_checks_do_not_read_html_escapes_as_values():
    """html.escape writes an apostrophe as &#x27;, which looked like a credential after a label."""
    import html
    for name in ("Password won't sync", "Token won't refresh", "API token: don't paste it into chat."):
        check_snapshot(f'<p>{html.escape(name)}</p>', set())


def test_export_refusal_names_each_kind_once():
    with pytest.raises(SnapshotPrivacyError) as e:
        check_snapshot('<p>ISO-27001 and ISO-27001</p>', set())
    assert str(e.value).startswith("snapshot blocked: 'ISO-27001' reads as an asset ID. The snapshot repeats the "
                                   'names of themes')


@pytest.mark.parametrize('doc, markup', [
    ('<p>&quot;password&quot;: &quot;Pa55word!&quot;</p>', 'html'), ('<p>&lt;password&gt;Pa55word&lt;/password&gt;</p>', 'html'),
    ('- Enrol with CORP\\\\svc_jamf first', 'md'), ('- Password \\(LAPS\\): Xyz12345 stays', 'md'),
    ('- \\<password\\>Pa55word\\</password\\>', 'md'),
])
def test_export_checks_read_through_escapes(doc, markup):
    """Escaping splits a pattern that the rendered page shows whole."""
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot(doc, set(), markup=markup)


def test_snapshot_shows_an_unranked_release_with_a_blank_rank(analyzed, package_rules):
    last = '  - {name: Configuration Change Charlie, start: 2031-11-04, rollout_business_days: 7}\n'
    assert last in package_rules.texts['releases']
    texts = dict(package_rules.texts, releases=package_rules.texts['releases'].replace(
        last, last + '  - {name: Far Future, start: 2040-01-02, rollout_business_days: 5}\n'))
    out, info = analyzed
    html = build_snapshot(ExportContext.build(out, info, rules_from_texts(texts)))
    assert 'Far Future' in html and '&lt;NA&gt;' not in html


def test_model_filter_asset_dropped_by_other_filters_is_redacted(analyzed, package_rules):
    out, info = analyzed
    full = out.copy()
    i = full.index[full['platform'] == 'macOS'][0]
    full.loc[i, ['asset_id', 'model']] = ['LT-0045219', 'lt-0045219']
    base = full.drop(index=i)  # another sidebar filter removed that ticket
    ctx = ExportContext.build(base, info, package_rules, filters=['Device model: lt-0045219, MacBook Pro'],
                              asset_ids=set(full['asset_id']) - {''})
    assert ctx.filters == ['Device model: [ASSET], MacBook Pro']
    assert 'lt-0045219' not in build_snapshot(ctx)


def test_snapshot_check_catches_loaded_ids_in_any_case_or_format():
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot('<p>Device lt-0045219.</p>', {'LT-0045219'})
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot('<p>X7Q9Z</p>', {'X7Q9Z'})
    check_snapshot('<p>2031 Standard</p>', {'2031', 'STANDARD'})  # no letter-and-digit IDs: left to the pattern


def test_asset_id_with_a_comma_is_redacted_in_filters_and_caught_by_the_gate():
    ids = {'C02XK1ABJG5H, MACBOOK PRO'}
    full = pd.DataFrame({'asset_id': list(ids)})
    assert safe_filters(['Device model: C02XK1ABJG5H, MacBook Pro, Standard Laptop'], full, ids) == \
        ['Device model: [ASSET], Standard Laptop']
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot('<p>C02XK1ABJG5H, MacBook Pro</p>', ids)


def test_numeric_asset_tags_survive_the_workbook_scrub():
    t = pd.DataFrame({'asset_id': ['1000101'], 'model': ['call 07700 900123']})
    out = scrub_frame(t, keep=('asset_id',))
    assert out.at[0, 'asset_id'] == '1000101' and '07700' not in out.at[0, 'model']


def test_snapshot_tables_are_not_cut():
    from ticket_analysis.export.static_html import table
    html = table(pd.DataFrame({'week': range(300), 'tickets': range(300)}))
    assert '>299<' in html


_RED_TEAM_CANARIES = [
    (r'contact CORP\zqacct06 please', 'zqacct06'),
    (r'signed in as corp.example.com\jsmith', 'jsmith'),
    ('www.example.com/reset?token=zqtoken7abc', 'zqtoken7abc'),
    ('portal.example.com/sso?code=abc123xyz', 'abc123xyz'),
    ('password: Hunter2!', 'Hunter2'),
    ('Authorization: Bearer abc.def-ghi', 'abc.def'),
    ('eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJl', 'eyJhbGci'),
    ('switch port shows a483.e79a.bc03', 'a483'),
    ('MAC address: A483E79ABC04', 'A483E79ABC04'),
    ('see INC#900099994, INC_900099995 and INC:900099996', '90009999'),
    ('SN C02ZQ5SER5 on the case', 'C02ZQ5SER5'),
    (r'"path": "C:\\Users\\zqhome5\\AppData"', 'zqhome5'),
    ('url=%2FUsers%2Fjsmith%2FDesktop', 'jsmith'),
]


@pytest.mark.parametrize('raw, gone', _RED_TEAM_CANARIES)
def test_red_team_canaries_are_scrubbed(raw, gone):
    out = scrub(raw)
    assert gone not in out
    assert scrub(out) == out


@pytest.mark.parametrize('text', [r'C:\Program Files\Microsoft Office', r'HKLM\SOFTWARE\Apple', r'NT AUTHORITY\SYSTEM',
                                  r'\\fs01\share\dept', 'macOS 14.2.1 update', 'error code 0x80070005',
                                  'User forgot password and reset it'])
def test_ordinary_paths_and_words_are_kept(text):
    assert scrub(text) == text


def test_asset_id_in_a_file_name_is_redacted_in_the_methodology(analyzed, package_rules):
    out, info = analyzed
    aid = out.loc[out['asset_id'] != '', 'asset_id'].iloc[0]
    info = type(info)(**{**info.__dict__, 'source_files': [f'export_{aid.lower()}.xlsx', f'{aid} history.xlsx']})
    ctx = ExportContext.build(out, info, package_rules)
    note = methodology_note(ctx)
    assert aid.casefold() not in note.casefold()
    assert aid.casefold() not in build_snapshot(ctx).casefold()


@pytest.mark.parametrize('text', [
    r'SOFTWARE\Microsoft\Windows NT\CurrentVersion', r'SYSTEM\CurrentControlSet\Services\Tcpip',
    r'NT SERVICE\TrustedInstaller', r'IIS APPPOOL\DefaultAppPool', r'WORKGROUP\Administrator',
    r'Microsoft.PowerShell.Core\FileSystem', r'com.microsoft.teams\Cache', r'v1.2\bin',
    'Installer exited with code=127', 'error code=-36 in Finder', 'plist key=CFBundleVersion', 'session=2 sessions open',
    'Password: reset via self-service portal', 'Keychain password: mismatch', 'LAPS password: rotated', 'pwd: /var/log',
    'Bearer token expired, re-authenticated', 'Bearer authentication failed', '%2FUsers%2FShared',
])
def test_new_patterns_keep_ordinary_it_text(text):
    assert scrub(text) == text


@pytest.mark.parametrize('name', ['mac-000101-tickets.xlsx', 'export-mac-000101.xlsx', 'c02zq5ser5-2026-12-01.xlsx',
                                  '2026-12-01-c02zq5ser5.xlsx'])
def test_asset_ids_joined_by_dashes_are_found(name):
    from ticket_analysis.export.common import redact_asset_ids
    ids = {'MAC-000101', 'C02ZQ5SER5'}
    assert '[ASSET]' in redact_asset_ids(name, ids)
    with pytest.raises(SnapshotPrivacyError):
        check_snapshot(f'<p>{name}</p>', ids)


_NARROWED_CREDENTIALS = [
    ('password: Reset!2026', 'Reset!2026'), ('password: none#1', 'none#1'), ('Password: Same-as-before1', 'Same-as'),
    ('pwd: Summer2026', 'Summer2026'), ('Temporary password:\nWelcome2026!', 'Welcome2026'),
    ('Password:\n  Summer2026', 'Summer2026'), ('x.example.com/cb#code=abc123def', 'abc123def'),
    ('https://app.example.com/login;jsessionid=ABC123', 'ABC123'),
    ('Authorization: Basic dXNlcjpwYXNzd29yZA==', 'dXNlcjpw'), ('client_secret=abcXYZ123', 'abcXYZ123'),
    ('x-api-key=abc123', 'abc123'), ('api-key: abc123def', 'abc123def'), ('secret: hunter2', 'hunter2'),
    ('token: ghp_abcdef123', 'ghp_'), ('runas /user:jsmith cmd', 'jsmith'),
    (r'net use Z: \\fs\s /user:Corp\jsmith', 'jsmith'),
]


@pytest.mark.parametrize('raw, gone', _NARROWED_CREDENTIALS)
def test_narrowed_patterns_still_catch_credentials(raw, gone):
    out = scrub(raw)
    assert gone not in out
    assert scrub(out) == out


@pytest.mark.parametrize('text', [
    'password: expired.', 'Password: reset. New one sent', 'token: expired', 'Password:\nThe user called', 'secret: none',
    'api key: pending', 'Password: 0x80070056 error', 'token: 0x80070005', 'MDM enrollment token: 14 days left',
    'Password: 2 attempts left', 'Password: 8 chars minimum per policy', 'password: emailed to manager', 'password: TBD',
    '/user:current flag not supported', '"password": "expired"', '<password>expired</password>',
    'FileVault recovery key escrowed to Jamf', 'BitLocker recovery key stored in AD', 'Password Sync failed for FileVault',
    'api key rotation scheduled', 'token was expired', 'API key (prod): rotated', 'token for user jdoe123 locked',
    'Recovery key (FV2) escrowed to Jamf', 'set the API key to expire', 'update the token to v2.1.0',
    'reset the token to default',
])
def test_credential_labels_keep_status_words(text):
    assert scrub(text) == text


_GLUED_AND_QUOTED = [
    ('DB_PASSWORD=Hunter2!', 'Hunter2'), ('MYSQL_ROOT_PASSWORD=Hunter2', 'Hunter2'), ('newPassword=Hunter2', 'Hunter2'),
    ('AdminPassword: Hunter2!', 'Hunter2'), ('API_TOKEN=abc123', 'abc123'), ('AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI', 'wJalr'),
    ('"password": "Hunter2!"', 'Hunter2'), ('{"api_key": "abc123"}', 'abc123'), ('<password>Hunter2!</password>', 'Hunter2'),
    ('--password Hunter2!', 'Hunter2'), ('-Password Hunter2!', 'Hunter2'), ('Password is Hunter2!', 'Hunter2'),
    ('temp password - Hunter2!', 'Hunter2'), ("password: 'Hunter2!'", 'Hunter2'), ('Password:\n\nHunter2!', 'Hunter2'),
    ('API key: AKIAABCDEF123', 'AKIAABCDEF123'), ('passphrase: correct1horse', 'correct1'), ('Wi-Fi key: abc12345', 'abc12345'),
    ('BitLocker recovery key 123456-654321-111111-222222-333333-444444-555555-666666', '654321'),
    ('FileVault recovery key: ABCD-EFGH-IJKL-MNOP-QRST-UVWX', 'EFGH'),
    ('Authorization: NTLM TlRMTVNTUAABAAAA', 'TlRMTVNT'), ('Authorization: Negotiate YIIGhgYJKoZIhvcSAQICAQBuggZ1', 'YIIGhg'),
    ('Cookie: JSESSIONID=ABC123; session=xyz', 'ABC123'),
    ('password => Hunter2!', 'Hunter2'), ("'api_key' => 'abc123'", 'abc123'), ("PASSWORD := 'Hunter2!'", 'Hunter2'),
    ('Password :: Hunter2!', 'Hunter2'), ('password — Hunter2!', 'Hunter2'), ('password -> Hunter2!', 'Hunter2'),
    ('export DB_PASS=Hunter2!', 'Hunter2'), ('PW=Hunter2!', 'Hunter2'), ('| Password | Hunter2! |', 'Hunter2'),
    ('<td>Password</td><td>Hunter2!</td>', 'Hunter2'), ('curl -u admin:S3cret https://x', 'S3cret'),
    ('psk: abc12345', 'abc12345'), ('session id: a1b2c3d4e5', 'a1b2c3d4e5'), ('AKIAIOSFODNN7EXAMPLE', 'AKIAIOSFODNN7'),
    ('password: set to Hunter2!', 'Hunter2'), ('password was reset to Welcome1', 'Welcome1'),
    ('Password (temp): Abc12345', 'Abc12345'), ('LAPS password for MAC-001: Xy7#kq92Lm', 'Xy7#kq92Lm'),
    ('Password for the guest network: Guest2024!', 'Guest2024'), ('Temporary password for jdoe is Tr0ub4dor&3', 'Tr0ub4dor'),
    ('User said their password was Winter2025', 'Winter2025'), ('Okta: set temp password to Welcome123 for user', 'Welcome123'),
    ('Password updated to Abc12345 in AD', 'Abc12345'), ('password changed to: Abc12345', 'Abc12345'),
    ("-NewPassword (ConvertTo-SecureString 'P@ssw0rd1' -AsPlainText -Force)", 'P@ssw0rd1'),
    ('mount -t smbfs //jdoe:Secret123@fs01/share /mnt', 'jdoe:Secret123'),
    ('net user jdoe NewPass123! /domain', 'NewPass123'), ('dscl . -passwd /Users/jdoe oldpw NewPass2024', 'oldpw NewPass2024'),
    ('security add-generic-password -a jdoe -s wifi -w S3cretW1fi', 'S3cretW1fi'), ('SessionId=a1b2c3d4e5f6', 'a1b2c3d4e5f6'),
    ('password is: Winter2025!', 'Winter2025'), ('Password is now Winter2025!', 'Winter2025'),
    ("Reset user's password to Winter2025!", 'Winter2025'), ('Changed the local admin password to Winter2025!', 'Winter2025'),
    ('I have set the password for jsmith to Winter2025!', 'Winter2025'), ('Admin password (LAPS) - Winter2025!', 'Winter2025'),
    (r'net use Z: \\fs01\share Winter2025! /user:CORP\jsmith', 'Winter2025'),
    (r'net use Z: \\fs01\share /user:CORP\jsmith Winter2025!', 'Winter2025'), ("net user jsmith 'Hunter22!'", 'Hunter22'),
    ('net user "John Smith" Hunter22!', 'Hunter22'), ('sshpass -p Winter2025! ssh host', 'Winter2025'),
    ('Recovery key 123456 223456 323456 423456 523456 623456 723456 823456', '223456 323456'),
    ('<password value="Winter2025!"/>', 'Winter2025'), ("<passphrase value='Winter2025!'>", 'Winter2025'), ('curl -ujsmith:Winter2025!', 'Winter2025'),
    ('password: Windows11!', 'Windows11!'), ('password: macOS14.2+', 'macOS14.2+'), ('password: 1.2.3+', '1.2.3+'),
]


@pytest.mark.parametrize('raw, gone', _GLUED_AND_QUOTED)
def test_glued_quoted_and_header_credentials_are_scrubbed(raw, gone):
    out = scrub(raw)
    assert gone not in out
    assert scrub(out) == out


# Text pasted from mail or a web page, and line ends from old Mac text or wmic (CR CR LF).
_UNICODE_SPACES_AND_LINE_ENDS = [
    ('temp password:\xa0Pa55word!7', 'Pa55word'), ('Call +44\xa07700\xa0900123', '900123'),
    ('Authorization:\xa0Basic\xa0dXNlcjpwYXNz', 'dXNlcjpw'), ('MAC\xa0address:\xa0a483e79abc03', 'a483e79abc03'),
    ('Password:\u202fSummer2026!', 'Summer2026'), ('Password:\rPa55word', 'Pa55word'),
    ('Password:\r\r\nPa55word', 'Pa55word'),
]
# Qualifiers and set verbs, as the password pattern reads them.
_OTHER_SECRET_LABELS = [
    ('Wi-Fi key (guest): Gu3st!net2026', 'Gu3st'), ('API key (prod): abcd1234efgh5678', 'abcd1234'),
    ('PSK (lobby): Gu3st!net2026', 'Gu3st'), ('Token (temp): abc123def456', 'abc123'),
    ('Wi-Fi key for guests: Gu3st!net2026', 'Gu3st'), ('API key was reset to abcd1234efgh5678', 'abcd1234'),
    ('token was changed to abc123def456', 'abc123'), ('set the API key to Abc123xyz!', 'Abc123'),
    ('reset Wi-Fi key to Guest2026!', 'Guest2026'), ('changed the client secret for prod to Abc123xyz!', 'Abc123'),
]


@pytest.mark.parametrize('raw, gone', _UNICODE_SPACES_AND_LINE_ENDS + _OTHER_SECRET_LABELS)
def test_unicode_spaces_line_ends_and_qualified_secret_labels_are_scrubbed(raw, gone):
    assert pii_in_text(raw), raw   # the export checks see it too
    out = scrub(raw)
    assert gone not in out
    assert scrub(out) == out


@pytest.mark.parametrize('raw, gone', _NETWORK_IDS_PATHS_SERIALS + _QUOTED_BRACKETED_LISTED + _RED_TEAM_CANARIES
                         + _NARROWED_CREDENTIALS + _GLUED_AND_QUOTED + _UNICODE_SPACES_AND_LINE_ENDS
                         + _OTHER_SECRET_LABELS)
def test_snippet_ranges_cover_every_scrubbed_value(raw, gone):
    # An evidence snippet is cut at pii_spans; a value outside every range would show in it unscrubbed.
    from ticket_analysis.pipeline.privacy import pii_spans
    start = raw.index(gone)
    assert any(a <= start and start + len(gone) <= b for a, b in pii_spans(raw))


@pytest.mark.parametrize('raw, want', [('password = Hunter2!', 'password = [SECRET]'), ('token = abc123', 'token = [SECRET]'),
                                       ('password := Hunter2!', 'password := [SECRET]'),
                                       ('password :: Hunter2!', 'password :: [SECRET]'),
                                       ('LAPS password for MAC-001 := x9Kd!', 'LAPS password for MAC-001 := [SECRET]'),
                                       ('$password = "Hunter2!";', '$password = "[SECRET]";')])
def test_spaced_equals_keeps_its_sign(raw, want):
    assert scrub(raw) == want


@pytest.mark.parametrize('text', [
    'User forgot password 3 times', 'Password 2FA enabled', 'token is 401', 'login keychain password: out of sync',
    'Office 16.80 (23121017)', 'Edge build 20231215', 'pass the ticket to L2', 'password reset to default',
    'curl -u admin https://x', 'token -> expired', '| Password | Expired |',
    'token expiry=3600 refresh_token_lifetime=90d', 'SessionId=3', 'password was expired', 'net user jdoe /add',
    'net user jdoe *', 'mount_smbfs //fs01/share', 'Password for the guest network: rotated', 'set the password to expire',
    'Password complexity (AD): enabled', 'ran net user jsmith to check last logon', 'The browser cookie: cleared',
    'Compliance: pass=12 fail=1', '| Password | 2024-05-01 |', 'Password | Windows11 | Reset',
    'FileVault password - macOS14.2 prompts at boot', 'Wi-Fi key is WPA2-Enterprise', 'network key - 802.1x',
    'Password is 12characters long', 'password set to 90-days expiry', 'Password for Wi-Fi: see poster',
    'sshpass -p "$PW" ssh host',
])
def test_prose_builds_and_status_values_are_kept(text):
    assert scrub(text) == text


@pytest.mark.parametrize('text', ['Updated Outlook to 16.89.24091630 and restarted', 'MAU 4.76.24091630'])
def test_office_build_versions_are_not_phone_numbers(text):
    assert scrub(text) == text
    check_snapshot(f'<p>{text}</p>', set())


def test_snapshot_says_why_a_short_window_has_no_trend_chart(analyzed, package_rules):
    df, info = analyzed
    day = df['Created'].max().normalize()
    ctx = ExportContext.build(df, info, package_rules, day, day)
    assert 'Fewer than two full weeks of Mac tickets in the window' in build_snapshot(ctx)


def test_tagless_selection_gets_the_no_data_tag_matrix_sheet(analyzed, package_rules):
    df, info = analyzed
    df = df.assign(tags=[() for _ in range(len(df))])
    ctx = ExportContext.build(df, info, package_rules)
    sheet = pd.read_excel(io.BytesIO(build_workbook(ctx)), sheet_name='Tag matrix')
    assert sheet.columns.tolist() == ['note']


def test_snapshot_without_mac_tickets_says_so_in_the_theme_card(analyzed, package_rules):
    df, info = analyzed
    ctx = ExportContext.build(df[df['platform'] != 'macOS'], info, package_rules)
    assert 'No Mac tickets in this selection.' in build_snapshot(ctx)


def _string_constants() -> set[str]:
    """Every string written in the tests: the hand-made hard cases for the scrub."""
    import ast
    from pathlib import Path
    out = set()
    for f in Path(__file__).parent.glob('test_*.py'):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) < 4000:
                out.add(node.value)
    return out


def test_scrub_skips_only_patterns_that_cannot_match(raw):
    """Each pattern runs only on text holding what all its matches hold (privacy.NEEDS), so a skip never changes
    the result."""
    import random

    from ticket_analysis.pipeline import privacy as P
    frags = ['@', '://', '//', '?', '#', '=', ':', ' is ', '-', 'password', 'pw', 'secret', 'KEY', 'token',
             'session_id', 'Authorization: ', 'Bearer ', 'Cookie: ', '/user:', 'eyJ', 'AKIA', '-u ', 'net use ',
             'sshpass -p ', '/Users/', 'C:\\Users\\', '%2fUsers%2f', '%40', 'CORP\\', '10.0.0.1', '::1', 'serial',
             'S/N ', 'C02ZQ5SER5', '555-012-3456', '123456-123456', 'ABCD-EFGH', ' ', '\n', '\xa0', 'ſ', 'K',
             'https://', 'Ab1!xyz9', '<password ', 'value="']
    rng = random.Random(7)
    texts = _string_constants() | {''.join(rng.choice(frags) for _ in range(rng.randint(1, 10))) for _ in range(4000)}
    texts |= set(raw['Close notes'].head(2000)) | set(raw['Work notes'].head(1000))

    def every_pattern(text):
        text = text.translate(P._SPACES)
        for _ in range(5):
            before = text
            for name, pat in P.SCRUB_PATTERNS.items():
                text = pat.sub(P.KEEP_PREFIX.get(name, f'[{name.upper()}]'), text)
            if text == before:
                break
        return text

    for t in texts:
        flat = t.translate(P._SPACES)
        for name, needs in P.NEEDS.items():
            for m in P.SCRUB_PATTERNS[name].finditer(flat):
                assert needs(m.group(0)), (name, m.group(0))
        assert P.scrub(t) == every_pattern(t), t


def test_methodology_defines_escalated_and_says_analysis_window(ctx):
    note = methodology_note(ctx)
    flat = ' '.join(note.split())
    assert M.ESCALATION_DEFINITION + '.' in flat
    assert '- Analysis window: ' in note and 'Data window' not in note
    assert 'category_map' not in note and 'regex' not in note and 'repeat_share' not in note
    # Generated reads as a date and a time, not an ISO stamp with a T in it.
    import re
    assert re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', ctx.generated)


def test_snapshot_names_rollout_tags_and_matched_by_in_words(ctx):
    doc = build_snapshot(ctx)
    flat = ' '.join(doc.split())
    assert 'Releases are measured on all loaded tickets, not only this report\'s analysis window' in flat
    assert '>Rollout days</th>' in doc and '>Rollout tickets</th>' in doc and 'Window tickets' not in doc
    assert 'analysis window' in flat and 'data window' not in flat
    assert '>Keyword in short description</th>' in doc and '>keyword-short</th>' not in doc
    tags = ctx.aggregate_tables()['Tag rates']['tag']
    snake = [t for t in tags.unique() if '_' in t]
    assert snake and not any(f'<td>{t}</td>' in doc for t in snake)
    assert any(f'<td>{t.replace("_", " ")}</td>' in doc for t in snake)
    assert '>Escalated (all platforms)</span>' in doc


# Plan M5: phone numbers glued to a word, with en-dash separators, or glued to a time.
@pytest.mark.parametrize('text, want', [
    ('call07700900123 today', 'call[PHONE] today'), ('ring+447700900123', 'ring[PHONE]'),
    ('0161–496–0000', '[PHONE]'), ('desk 555–0123', 'desk [PHONE]'), ('555-0123:30', '[PHONE]:30'),
])
def test_glued_and_en_dash_phone_numbers_scrubbed(text, want):
    assert scrub(text) == want


@pytest.mark.parametrize('text', ['SN07700900123', 'KB0712345 applied', '0900–1730 shift', '01–02–2031',
                                  'meet 12:30', 'call 555 0123:30 later', 'build 22631.3155'])
def test_glued_phone_forms_keep_codes_dates_and_times(text):
    assert scrub(text) == text


# Plan M2: names after a greeting, a sign-off or a contact field, and the account forms bugs 62 left.
@pytest.mark.parametrize('text, want', [
    ('Hi Jane,\nPlease restart.', 'Hi [NAME],\nPlease restart.'), ('Hello J. Smith,', 'Hello [NAME],'),
    ('Thanks,\nJane Smith', 'Thanks,\n[NAME]'), ('Thanks again, Tom!', 'Thanks again, [NAME]!'),
    ("Kind regards\nJohn O'Brien\nIT", 'Kind regards\n[NAME]\nIT'),
    ('Best regards,\nAnn-Marie McDonald', 'Best regards,\n[NAME]'),
    ('Caller: Smith, Jane', 'Caller: [NAME]'), ('Contact: Jane Smith (ext 22)', 'Contact: [NAME] (ext 22)'),
    ('Requested for: j.smith2', 'Requested for: [NAME]'), ('User name: jdoe1', 'User name: [NAME]'),
    (r'contoso\jsmith signed in', '[ACCOUNT] signed in'), (r'Contoso\jsmith', '[ACCOUNT]'),
    (r'SAM\jsmith', '[ACCOUNT]'), (r'corp.contoso\jsmith', '[ACCOUNT]'),
])
def test_person_names_and_account_forms_scrubbed(text, want):
    assert scrub(text) == want


@pytest.mark.parametrize('text', ['Hello Team,\nupdate', 'Thanks\nResolved', 'Thanks for your help', 'Dear Customer,',
                                  'Cheers\nIT Support', 'Caller: Unknown', 'Contact: phone only', 'Thanks\nJOHN',
                                  'Model name: MacBook Pro', 'Contact: [EMAIL]', r'appdata\local\temp', r'etc\hosts',
                                  r'com.microsoft.teams\cache', r'Windows\System32'])
def test_name_and_account_patterns_keep_ordinary_text(text):
    assert scrub(text) == text


# Plan M8: a serial column in a multi-column table.
@pytest.mark.parametrize('text, want', [
    ('SerialNumber Manufacturer\n------------ ------------\n5CD1234XYZ   HP\nC02ABC12345  Apple',
     'SerialNumber Manufacturer\n------------ ------------\n[SERIAL]     HP\n[SERIAL]     Apple'),
    ('Name  SerialNumber  Model\r\n----  ------------  -----\r\nmac1  C02ABC12345   A2141\r\n',
     'Name  SerialNumber  Model\r\n----  ------------  -----\r\nmac1  [SERIAL]      A2141\r\n'),
    ('| Device | Serial | Model |\n|---|---|---|\n| MBP | C02ABC123 | A2141 |\n| Air | N/A | A2337 |',
     '| Device | Serial | Model |\n|---|---|---|\n| MBP | [SERIAL] | A2141 |\n| Air | N/A | A2337 |'),
    ('Device | Serial\n--- | ---\nMBP | C02ABC1234', 'Device | Serial\n--- | ---\nMBP | [SERIAL]'),
    ('<tr><th>Serial</th><th>Model</th></tr><tr><td>C02ABC123XY</td><td>A2141</td></tr>'
     '<tr><td>FVFAB12CDE</td><td>A2337</td></tr>',
     '<tr><th>Serial</th><th>Model</th></tr><tr><td>[SERIAL]</td><td>A2141</td></tr>'
     '<tr><td>[SERIAL]</td><td>A2337</td></tr>'),
])
def test_serial_columns_in_tables_scrubbed(text, want):
    assert scrub(text) == want
    assert scrub(want) == want
    assert pii_spans(text)


@pytest.mark.parametrize('text', ['Name Model\n---- -----\nmac1 A2141', '| Device | Model |\n|---|---|\n| MBP | A2141 |',
                                  '<tr><th>Model</th></tr><tr><td>A2141</td></tr>'])
def test_tables_without_a_serial_column_kept(text):
    assert scrub(text) == text


@pytest.mark.parametrize('cell', ['Thanks\n' * 4600, 'Hi Jane ' * 4000, 'Caller: ' * 4000, 'Thanks, ' + 'Jane ' * 6000,
                                  '<tr>serial' * 3000, '<tr><td>Serial</td></tr>' * 1300, '| serial |' * 3000,
                                  '| Serial |\n|---|\n' + '| x |\n' * 5000, 'call' + '0' * 30000, '0–' * 16000,
                                  'a\\' * 16000, 'corp.' * 6000 + '\\x', 'x\n--- ---\n' * 4000])
def test_name_table_and_phone_patterns_stay_fast(cell):
    t = time.perf_counter()
    scrub(cell)
    assert time.perf_counter() - t < 0.1
