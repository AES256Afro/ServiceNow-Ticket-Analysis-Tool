"""Command line: acceptance check, rule conversion, findings report, workbook and static snapshot. Needs only
pandas, openpyxl and pyyaml."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

from . import DEFAULT_RULES_DIR, PROJECT_DIR
from . import example_notice as EX
from . import settings
from .pipeline.rules import RulesError

SYN = PROJECT_DIR / 'synthetic_data'
# The file each export command writes, and its name under `all --out-dir` (the names the Export screen gives).
OUTPUTS = {'findings': ('ticket_findings', 'md'), 'snapshot': ('ticket_snapshot', 'html'),
           'workbook': ('ticket_analysis', 'xlsx'), 'methodology': ('methodology', 'md')}


def _load(args):
    from .pipeline.load import load_exports
    from .pipeline.rules import load_rules
    from .pipeline.run import analyze
    rules = load_rules(args.rules)
    df, rep = load_exports(args.export)
    for w in rep.warnings():
        print('warning:', w, file=sys.stderr)
    if df is None:
        print('error: cannot analyze: ' + '; '.join(rep.problems()), file=sys.stderr)
        return None
    out, info = analyze(df, rules, rep.files)
    return out, info, rules, rep.coverage


def _json_safe(o):
    """NaN (a release with no window in the data) is not JSON; write null instead."""
    if isinstance(o, dict):
        return {k: _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(v) for v in o]
    return None if isinstance(o, float) and o != o else o


def _date(s: str) -> str:
    try:
        d = dt.date.fromisoformat(s)
    except ValueError as e:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', s):
            raise argparse.ArgumentTypeError(f'{s!r} is not a date ({e})') from None
        raise argparse.ArgumentTypeError(f'{s!r} is not a date in YYYY-MM-DD form') from None
    # fromisoformat also reads 20310105 and 2031-W10-1; the rest of the CLI compares and parses YYYY-MM-DD.
    return d.isoformat()


def _actions() -> list:
    """The action log the app keeps (local/actions.yaml, or TICKET_ANALYSIS_ACTIONS); a broken one is left out."""
    from .pipeline import actions as A
    try:
        return A.read()
    except A.ActionError as e:
        print(f'warning: {e}; the action log is left out', file=sys.stderr)
        return []


def _count(lo: int, hi: int):
    def parse(s: str) -> int:
        try:
            n = int(s)
        except ValueError:
            n = lo - 1
        if not lo <= n <= hi:
            raise argparse.ArgumentTypeError(f'{s!r} is not a whole number from {lo} to {hi}')
        return n
    return parse


def _example_rules(a) -> str | None:
    """The rules version, when it is an example version and the exports are not the bundled synthetic one.

    Asked before anything is loaded, so a refusal costs no time. A rules folder or export that cannot be read
    is left to the load, which reports it properly.
    """
    from .pipeline.rules import load_rules
    try:
        version = load_rules(a.rules).version
        hashes = [EX.file_hash(p) for p in a.export]
    except (RulesError, OSError):
        return None
    return str(version) if EX.applies(version, hashes) else None


def main(argv=None):
    from .acceptance import CheckInputError
    from .export.static_html import SnapshotPrivacyError
    try:
        return _main(argv)
    except (RulesError, OSError, SnapshotPrivacyError, CheckInputError) as e:
        # Expected operator mistakes (wrong folder, unwritable output) get one line, not a traceback.
        print(f'error: {e}', file=sys.stderr)
        return 2


def _same(a: Path, b: Path) -> bool:
    try:
        return a.exists() and os.path.samefile(a, b)
    except OSError:
        return False


def _overwrites_input(a, target=None) -> str | None:
    """Why the output path would damage an input, if it would."""
    target = target or getattr(a, 'out', None) or getattr(a, 'json', None)
    if not target:
        return None
    t = Path(target)
    rules = Path(a.rules)
    # Any new file in the rules folder is read on the next load, so an export there breaks it even when the
    # name is new. samefile on each parent, as resolve() keeps the typed case and macOS folders ignore it
    # (RULES/ is rules/).
    if rules.is_dir() and any(_same(parent, rules) for parent in t.resolve().parents):
        return f'the output would go into the rules folder {rules}, which every load reads: {t}'
    if not t.exists():
        return None
    inputs = [Path(e) for e in a.export] + [Path(getattr(a, n)) for n in ('truth', 'expected') if hasattr(a, n)]
    if rules.is_dir():
        inputs += [p for p in rules.rglob('*') if p.is_file()]
    # samefile compares device and inode, so another case on macOS or a hard link is caught too.
    for p in inputs:
        if _same(p, t):
            return f'the output would overwrite an input file: {p}'
    return None


# --top for a file; the Focus screen offers 3 to 30.
TOP_RANGE = (1, 50)


def _main(argv=None):
    # Only the Focus constants; every export command loads pandas anyway.
    from .pipeline import focus as F
    ap = argparse.ArgumentParser(prog='python -m ticket_analysis')
    sub = ap.add_subparsers(dest='cmd', required=True)

    c = sub.add_parser('check', help='score the pipeline against synthetic ground truth, or compare its counts '
                                     'with pinned reference counts')
    c.add_argument('--export', nargs='+', default=[str(EX.BUNDLED_EXPORT)],
                   help='export(s) to score (default: the bundled synthetic export)')
    c.add_argument('--truth', default=str(SYN / 'ground_truth.csv'), help='ground-truth CSV')
    c.add_argument('--expected', default=str(SYN / 'expected_results.json'),
                   help='planted values JSON for the synthetic check, or a YAML or JSON file of pinned counts '
                        '(theme_counts or subtheme_counts; optional tag_counts, rows, mac_tickets and window): with '
                        'pinned counts the run is compared with them and every difference is listed')
    c.add_argument('--rules',
                   help='rules folder (default: rules_example, which the reference results use; with pinned counts, '
                        'the active rules)')
    c.add_argument('--json', help='also write the full result, per-tag scores included, to this file')

    cv = sub.add_parser('convert-rules', help="convert a rule folder from the onsite tool's schema to this tool's")
    cv.add_argument('--from', dest='src', required=True, metavar='DIR',
                    help='folder with themes.yaml, tags.yaml, subthemes.yaml and releases.yaml in the onsite schema')
    cv.add_argument('--to', dest='dst', required=True, metavar='DIR',
                    help='folder for the converted rules and CONVERSION_NOTES.md')
    cv.add_argument('--version', help='version of the converted rules (default: <source version>-repo; '
                                      'needed when the source has none)')
    cv.add_argument('--overwrite', action='store_true', help='replace converted files already in --to')

    for name, hlp in (('findings', 'write the findings report: top themes, suggested actions, settings to check'),
                      ('snapshot', 'write the aggregates-only static HTML snapshot'),
                      ('workbook', 'write the multi-sheet xlsx of every table'),
                      ('methodology', 'write the methodology note'),
                      ('all', 'write all four (findings report, snapshot, workbook, methodology note) into one '
                              'folder, named like the Export screen names them')):
        p = sub.add_parser(name, help=hlp)
        p.add_argument('--export', nargs='+', required=True, help='one or more incident exports (.xlsx)')
        p.add_argument('--rules', help='rules folder (default: the folder last chosen in the app, kept in '
                                       'local/settings.json; else the shipped rules)')
        if name == 'all':
            p.add_argument('--out-dir', required=True, help='folder for the four files (made if missing)')
        else:
            p.add_argument('--out', required=True, help='file to write')
        p.add_argument('--start', type=_date, help='analysis window start (YYYY-MM-DD); default: all data')
        p.add_argument('--end', type=_date, help='analysis window end (YYYY-MM-DD)')
        p.add_argument('--last-days', type=_count(1, 3660), metavar='N',
                       help='analysis window: the N days up to --end, or up to the last ticket (the app uses 180)')
        p.add_argument('--focus-by', choices=F.LEVELS, default=F.DEFAULT_LEVEL,
                       help='what the Focus list ranks (default: %(default)s)')
        p.add_argument('--top', type=_count(*TOP_RANGE), default=F.TOP, metavar='N',
                       help='how many problems the Focus list holds (default: %(default)s)')
        p.add_argument('--compare-days', type=_count(1, 3660), metavar='N',
                       help='compare the Focus list with the list ranked on the same window N days earlier, from '
                            'the loaded files (the Focus screen offers 7, 30 and 91)')
        p.add_argument('--allow-example-rules', action='store_true',
                       help='write the file, marked as not a real result, when the rules version starts with '
                            '"example-" and the export is not the bundled synthetic one')

    a = ap.parse_args(argv)
    if a.cmd == 'convert-rules':
        from .convert_rules import NOTES_FILE, convert_folder
        notes, version = convert_folder(a.src, a.dst, a.version, a.overwrite)
        for w in notes.warnings:
            print('warning:', w, file=sys.stderr)
        print(f'wrote the converted rules, version {version}, and {NOTES_FILE} to {a.dst}')
        print(f'{len(notes.dropped)} fields not carried over, {len(notes.behavior)} behavior differences, '
              f'{len(notes.warnings)} warnings: see {NOTES_FILE}')
        return 0
    if a.cmd == 'check':
        from .acceptance import pinned_counts
        pinned = pinned_counts(a.expected)
        if a.rules is None:
            a.rules = str(DEFAULT_RULES_DIR if pinned is not None else PROJECT_DIR / 'rules_example')
    elif a.cmd in OUTPUTS or a.cmd == 'all':
        # The app's choice, so the monthly CLI run classifies with the rules the app shows.
        a.rules = str(settings.folder(a.rules) if a.rules else settings.rules_dir() or DEFAULT_RULES_DIR)
        # Checked before the load, which takes a while: a result that cannot be written would be lost.
        out = Path(a.out_dir if a.cmd == 'all' else a.out).expanduser()
        if a.cmd == 'all' and out.exists() and not out.is_dir():
            print(f'error: --out-dir {out} is a file, not a folder', file=sys.stderr)
            return 2
        if a.cmd != 'all' and (out.is_dir() or not out.resolve().parent.is_dir()):
            print(f'error: --out {out} must name a file in a folder that exists', file=sys.stderr)
            return 2
        if a.cmd == 'all' and not out.exists() and not out.resolve().parent.is_dir():
            print(f'error: --out-dir {out}: the folder above it does not exist', file=sys.stderr)
            return 2
    clash = _overwrites_input(a, Path(a.out_dir).expanduser() / OUTPUTS['findings'][0] if a.cmd == 'all' else None)
    if clash:
        print(f'error: {clash}', file=sys.stderr)
        return 2
    if a.cmd == 'check':
        from .acceptance import run_check, run_count_check
        # Checked first: the check takes a while, and a result that cannot be written would be lost.
        if a.json and (Path(a.json).is_dir() or not Path(a.json).resolve().parent.is_dir()):
            print(f'error: --json {a.json} must name a file in a folder that exists', file=sys.stderr)
            return 2
        if pinned is not None:
            res = run_count_check(a.export, pinned, a.rules, a.expected)
        else:
            res = _json_safe(run_check(a.export, a.truth, a.expected, a.rules))
        if a.json:
            Path(a.json).write_text(json.dumps(res, indent=2, default=str, allow_nan=False))
        print(json.dumps({k: v for k, v in res.items() if k not in ('per_tag', 'mac_by_theme')}, indent=2, default=str,
                         allow_nan=False))
        return 0 if res['passed'] else 1

    from .export.common import ExportContext
    if a.start and a.end and a.start > a.end:
        print(f'error: --start {a.start} is after --end {a.end}', file=sys.stderr)
        return 2
    if a.start and a.last_days:
        print('error: give --start or --last-days, not both', file=sys.stderr)
        return 2
    example = _example_rules(a)
    if example and not a.allow_example_rules:
        print(f'error: {EX.NOTICE} The rules in {a.rules} are version {example} and the export is not the bundled '
              f'synthetic one. Pass --rules with the folder of your own rules (or choose it once in the app, under '
              f'Load data, Rules). To write a file marked "{EX.MARK}" anyway, pass --allow-example-rules.',
              file=sys.stderr)
        return 2
    loaded = _load(a)
    if loaded is None:
        return 2
    out, info, rules, cov = loaded
    start = a.start
    if a.last_days:
        last = dt.date.fromisoformat(a.end) if a.end else out['Created'].max().date()
        start = (last - dt.timedelta(days=a.last_days - 1)).isoformat()
    ctx = ExportContext.build(out, info, rules, start, a.end, data_range=cov, focus_by=a.focus_by, focus_top=a.top,
                              compare_days=a.compare_days or 0,
                              actions=_actions(),
                              example_rules=bool(example))
    covers = f'data covers {out["Created"].min():%Y-%m-%d} to {out["Created"].max():%Y-%m-%d}'
    if ctx.start > ctx.end:
        print(f'error: the window {ctx.start} to {ctx.end} is reversed ({covers})', file=sys.stderr)
        return 2
    if ctx.df.empty:
        print(f'error: no tickets between {ctx.start} and {ctx.end} ({covers})', file=sys.stderr)
        return 2
    if a.cmd != 'all':
        jobs = [(a.cmd, Path(a.out).expanduser())]
    else:
        folder = Path(a.out_dir).expanduser()
        stamp = f'{ctx.rules.version}_{ctx.start}_{ctx.end}'
        jobs = [(k, folder / EX.file_name(f'{prefix}_{stamp}.{ext}', ctx.example_rules))
                for k, (prefix, ext) in OUTPUTS.items()]
        for _, target in jobs:
            clash = _overwrites_input(a, target)
            if clash:
                print(f'error: {clash}', file=sys.stderr)
                return 2
        folder.mkdir(parents=True, exist_ok=True)
    # Built before any is written, so a privacy refusal of one leaves no half set behind.
    built = [(target, _build(kind, ctx)) for kind, target in jobs]
    for target, body in built:
        if isinstance(body, bytes):
            target.write_bytes(body)
        else:
            target.write_text(body, encoding='utf-8')
        print(f'wrote {target}')
    print(f'rules {ctx.rules.version} from {a.rules}; window {ctx.start} to {ctx.end}', file=sys.stderr)
    return 0


def _build(kind: str, ctx):
    if kind == 'findings':
        from .export.findings import findings_report
        return findings_report(ctx)
    if kind == 'snapshot':
        from .export.static_html import build_snapshot
        return build_snapshot(ctx)
    if kind == 'workbook':
        from .export.workbook import build_workbook
        return build_workbook(ctx)
    from .export.methodology import methodology_note
    return methodology_note(ctx)


if __name__ == '__main__':
    sys.exit(main())
