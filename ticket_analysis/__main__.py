"""Command line: acceptance check, rule conversion, findings report, workbook and static snapshot. Needs only
pandas, openpyxl and pyyaml."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

from . import PROJECT_DIR
from . import example_notice as EX
from . import settings
from .pipeline.rules import RulesError

SYN = PROJECT_DIR / 'synthetic_data'
# The export commands; `all` writes the four under the names the Export screen gives (export.common.output_name).
OUTPUTS = ('findings', 'snapshot', 'workbook', 'methodology')
# The app's default window (app.state.DEFAULT_WINDOW_DAYS), here so the CLI need not import Streamlit.
DEFAULT_WINDOW_DAYS = 180
# --filter FIELD names, besides the column names themselves.
FILTER_NAMES = {'site': 'Location', 'group': 'Assignment Group', 'model': 'model', 'platform': 'platform',
                'tag': 'tag'}
# The window the app keeps by name (local/settings.json view window_preset), as the app's Window box calls them.
WINDOW_PRESETS = {'month': 'last full calendar month', 'all': 'all loaded data'}


def _load(args):
    from .pipeline.load import load_exports
    from .pipeline.rules import load_rules
    from .pipeline.run import analyze
    try:
        rules = load_rules(args.rules)
    except RulesError as e:
        if getattr(args, 'rules_from', None):
            # Nothing on the command line named this folder, so the error alone did not say where it came from.
            raise RulesError(f'rules folder {args.rules} ({args.rules_from}; --rules picks another): '
                             f'{e}') from None
        raise
    df, rep = load_exports(args.export)
    for w in rep.warnings():
        print('warning:', w, file=sys.stderr)
    for n in rep.notes():
        print('note:', n, file=sys.stderr)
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


def _filter(s: str) -> tuple[str, str]:
    field, sep, value = s.partition('=')
    col = FILTER_NAMES.get(field.strip().lower()) or next(
        (c for c in FILTER_NAMES.values() if c.lower() == field.strip().lower()), None)
    if not sep or not col or not value.strip():
        raise argparse.ArgumentTypeError(f'{s!r} is not FIELD=VALUE with FIELD one of {", ".join(FILTER_NAMES)}')
    value = value.strip()
    if col == 'platform':
        from .labels import PLATFORMS
        value = next((k for k, v in PLATFORMS.items() if value.lower() in (k.lower(), v.lower())), value)
    elif col == 'tag':
        # As the app shows it ("vpn reinstall") or as tags.yaml names it (vpn_reinstall).
        value = re.sub(r'\s+', '_', value)
    return col, value


def _saved_view(a) -> list[str]:
    """Fill the options not given on the command line from the view the app keeps (local/settings.json), so the
    monthly CLI run writes what the Export screen would. Returns what was taken from it, as text."""
    from .pipeline import focus as F
    from .pipeline.releases import DEFAULT_BASELINE_DAYS
    view = {} if a.no_saved_view else settings.read().get('view')
    view = view if isinstance(view, dict) else {}

    def kept(key, ok):
        v = view.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and ok(v) else None
    said = []
    days = kept('window_days', lambda v: 1 <= v <= 3660)
    # The last full month and all data are kept by name: as a day count, next month's run would end on its last
    # ticket and cover part of two months.
    preset = view.get('window_preset') if view.get('window_preset') in WINDOW_PRESETS else None
    a.window_preset = None
    if preset and not (a.start or a.end or a.last_days):
        a.window_preset = preset
        said.append(f'window: {WINDOW_PRESETS[preset]}')
    elif days and not (a.start or a.last_days):
        a.last_days = days
        said.append(f'window of {days} days')
    by = view.get('focus_by') if view.get('focus_by') in F.LEVELS else None
    if a.focus_by is None:
        a.focus_by = by or F.DEFAULT_LEVEL
        if by:
            said.append(f'Focus ranks {F.LEVEL_NOUNS[by][1]}')
    top = kept('focus_top', lambda v: TOP_RANGE[0] <= v <= TOP_RANGE[1])
    if a.top is None:
        a.top = top or F.TOP
        if top:
            said.append(f'top {top}')
    cmp = kept('focus_cmp', lambda v: v in F.COMPARE_DAYS and v > 0)
    if a.compare_days is None and cmp:
        a.compare_days = cmp
        said.append(f'compared with the list {cmp} days earlier')
    # Never chosen on Focus ("Nothing" is a choice, kept as 0): last month's list when it can be had, as Focus
    # compares by default, decided once the window is known.
    a.compare_default = a.compare_days is None and view.get('focus_cmp') is None
    for attr, key, lo, text in (('baseline_days', 'ri_base', 5, 'release baseline {} business days'),
                                ('after_days', 'ri_after', 0, 'release after phase {} business days')):
        v = kept(key, lambda v, lo=lo: lo <= v <= 60)
        if getattr(a, attr) is None and v is not None:
            setattr(a, attr, v)
            said.append(text.format(v))
    if not (a.window_preset or a.start or a.last_days):
        # The app's default window, so a run with no saved view (another account's cron, --no-saved-view) writes
        # what the app shows; it covered all data before.
        a.last_days = DEFAULT_WINDOW_DAYS
    a.baseline_days = a.baseline_days or DEFAULT_BASELINE_DAYS
    if a.filter:
        a.filters = {}
        for col, value in a.filter:
            a.filters.setdefault(col, []).append(value)
    else:
        known = set(FILTER_NAMES.values())
        a.filters = {c: [str(v) for v in vs] for c, vs in (view.get('filters') or {}).items()
                     if c in known and isinstance(vs, list) and vs} if isinstance(view.get('filters'), dict) else {}
        if a.filters:
            from .export.common import filter_text
            said += filter_text(a.filters)
    return said


def _sources(a) -> list | str:
    """--export with each folder replaced by its .xlsx files in name order, then the app's last files with
    --last-files; or why there is nothing to read."""
    out: list = []
    for e in a.export:
        p = Path(e).expanduser()
        if p.is_dir():
            # Excel's own lock files (~$name.xlsx) are not exports.
            found = sorted(x for x in p.glob('*.xlsx') if not x.name.startswith('~$'))
            if not found:
                return f'--export {e} is a folder with no .xlsx file in it'
            out += [str(x) for x in found]
        else:
            out.append(e)
    if getattr(a, 'last_files', False):
        try:
            from .app import state
        except ImportError:
            # A core install (setup.sh --core) has no app, so it has no files the app kept either.
            return ('--last-files reads the files the app loaded last, and this install has no app (Streamlit is '
                    'not installed): give --export with the files instead')
        last = state.last_files()
        if not last:
            return ('--last-files: the app keeps no last files (load files in the app first, or "Clear cached data" '
                    'removed them)')
        out = list(last) + out
    if not out:
        return 'give --export with the incident exports, or --last-files for the files the app loaded last'
    return out


def _example_rules(a) -> str | None:
    """The rules version, when it is an example version and the exports are not the bundled synthetic one.

    Asked before anything is loaded, so a refusal costs no time. A rules folder or export that cannot be read
    is left to the load, which reports it properly.
    """
    from .pipeline.rules import load_rules
    try:
        version = load_rules(a.rules).version
        hashes = [hashlib.sha256(p[1]).hexdigest() if isinstance(p, tuple) else EX.file_hash(p) for p in a.export]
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


def _overwrites_input(a, target=None) -> str | None:
    """Why the output path would damage an input, if it would."""
    from .export.common import in_folder, same_file
    target = target or getattr(a, 'out', None) or getattr(a, 'json', None)
    if not target:
        return None
    t = Path(target)
    rules = Path(a.rules)
    # Any new file in the rules folder is read on the next load, so an export there breaks it even when the
    # name is new.
    if in_folder(t.parent, rules):
        return f'the output would go into the rules folder {rules}, which every load reads: {t}'
    if not t.exists():
        return None
    inputs = [Path(e) for e in a.export if not isinstance(e, tuple)] + [Path(getattr(a, n)) for n in ('truth', 'expected')
                                                                         if hasattr(a, n)]
    if rules.is_dir():
        inputs += [p for p in rules.rglob('*') if p.is_file()]
    # samefile compares device and inode, so another case on macOS or a hard link is caught too.
    for p in inputs:
        if same_file(p, t):
            return f'the output would overwrite an input file: {p}'
    return None


# --top for a file; the Focus screen offers 3 to 30.
TOP_RANGE = (1, 50)


def _main(argv=None):
    # Only the Focus constants; every export command loads pandas anyway.
    from .pipeline import focus as F
    from . import __version__
    ap = argparse.ArgumentParser(
        prog='python -m ticket_analysis',
        description='Rank recurring Mac incident themes in ServiceNow exports and write the reports the app '
                    'writes. Each command has its own --help.',
        epilog='Exit status: 0 done (check: every threshold passed); 1 check ran and a threshold or pinned count '
               'failed; 2 the command could not run (bad option, unreadable file or rules, nothing to analyse). '
               'Files on this machine: local/settings.json (TICKET_ANALYSIS_SETTINGS) holds what the app last set, '
               'local/actions.yaml (TICKET_ANALYSIS_ACTIONS) the action log, .cache/ (TICKET_ANALYSIS_CACHE) '
               'the app\'s cached runs.')
    ap.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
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
                        'the folder last chosen in the app, else local/rules, else the shipped rules)')
    c.add_argument('--json', help='also write the full result, per-tag scores included, to this file')

    cv = sub.add_parser('convert-rules', help="convert a rule folder from the onsite tool's schema to this tool's")
    cv.add_argument('--from', dest='src', required=True, metavar='DIR',
                    help='folder with themes.yaml, tags.yaml, subthemes.yaml and releases.yaml in the onsite schema')
    cv.add_argument('--to', dest='dst', default=str(settings.ORG_RULES_DIR), metavar='DIR',
                    help='folder for the converted rules and CONVERSION_NOTES.md (default: local/rules, which the '
                         'app and the export commands use when no other folder was chosen)')
    cv.add_argument('--version', help='version of the converted rules (default: <source version>-repo; '
                                      'needed when the source has none)')
    cv.add_argument('--overwrite', action='store_true', help='replace converted files already in --to')

    for name, hlp in (('findings', 'write the findings report: top themes, suggested actions, settings to check'),
                      ('snapshot', 'write the aggregates-only static HTML snapshot'),
                      ('workbook', 'write the multi-sheet xlsx of every table'),
                      ('methodology', 'write the methodology note'),
                      ('all', 'write the findings report, snapshot, workbook (unless --no-workbook) and '
                              'methodology note into one folder, named like the Export screen names them')):
        p = sub.add_parser(name, help=hlp)
        p.add_argument('--export', nargs='+', default=[],
                       help='one or more incident exports (.xlsx), or folders whose .xlsx files are all read')
        p.add_argument('--last-files', action='store_true',
                       help='also read the files the app loaded last (kept in the project .cache folder), as its '
                            'Reopen last files does; with --export, next month\'s export is added to them')
        p.add_argument('--rules', help='rules folder (default: the folder last chosen in the app, kept in '
                                       'local/settings.json; else the organization\'s rules in local/rules; else '
                                       'the shipped example rules, which run only on the bundled synthetic export)')
        if name == 'all':
            p.add_argument('--out-dir', help='folder for the files (made if missing); default: a folder named for '
                                             'the month the window ends in (such as reports/2031-12), inside the '
                                             'reports folder Save to a folder uses')
            p.add_argument('--no-workbook', action='store_true',
                           help='leave the workbook, which lists asset IDs, out: the other three hold aggregates only')
        else:
            p.add_argument('--out', required=True,
                           help='file to write (.xlsx)' if name == 'workbook' else
                           'file to write; - writes it to standard output')
        p.add_argument('--start', type=_date, help='analysis window start (YYYY-MM-DD); default: the window last '
                                                    'set in the app, else the last 180 days as in the app')
        p.add_argument('--end', type=_date, help='analysis window end (YYYY-MM-DD)')
        p.add_argument('--last-days', type=_count(1, 3660), metavar='N',
                       help='analysis window: the N days up to --end, or up to the last ticket (the app\'s '
                            'default is 180)')
        p.add_argument('--focus-by', choices=F.LEVELS,
                       help=f'what the Focus list ranks (default: as set in the app, else {F.DEFAULT_LEVEL})')
        p.add_argument('--top', type=_count(*TOP_RANGE), metavar='N',
                       help=f'how many themes or sub-themes the Focus list holds (default: as set in the app, '
                            f'else {F.TOP})')
        p.add_argument('--compare-days', type=_count(1, 3660), metavar='N',
                       help='compare the Focus list with the list ranked on the same window N days earlier, from '
                            'the loaded files or, when they do not reach back that far, the list an earlier '
                            'findings report kept (the Focus screen offers 7, 30 and 91). '
                            + F.COMPARE_HELP.replace('%', '%%') + ' Default: as chosen on Focus, else '
                            f'{F.DEFAULT_COMPARE} when the loaded files or a kept list reach it')
        p.add_argument('--filter', type=_filter, action='append', default=[], metavar='FIELD=VALUE',
                       help='keep the tickets with this value, as the sidebar filters do; FIELD is site, group, '
                            'model, platform or tag (as the app shows it or as tags.yaml names it). Repeat it: a '
                            'ticket is kept when it matches one of the values given for each field. Given, it '
                            'replaces the filters set in the app')
        p.add_argument('--baseline-days', type=_count(5, 60), metavar='N',
                       help='release baseline in business days (default: as set in the app, else 20)')
        p.add_argument('--after-days', type=_count(0, 60), metavar='N',
                       help='release after phase in business days (default: as set in the app, else the baseline '
                            'length)')
        p.add_argument('--no-saved-view', action='store_true',
                       help='ignore the window, Focus list, release lengths and filters last set in the app (kept in '
                            'local/settings.json) and the lists kept from earlier findings reports; the defaults are '
                            'then the last 180 days, theme, top 10, no filters')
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
            a.rules = str(settings.default_rules_dir() if pinned is not None else PROJECT_DIR / 'rules_example')
        # A folder as the export commands take it: the onsite check runs on the month's folder of exports too.
        sources = _sources(a)
        if isinstance(sources, str):
            print(f'error: {sources}', file=sys.stderr)
            return 2
        a.export = sources
    elif a.cmd in OUTPUTS or a.cmd == 'all':
        # The app's choice, so the monthly CLI run classifies with the rules the app shows.
        a.rules_from = (None if a.rules else 'last chosen in the app' if settings.rules_dir()
                        else 'the organization\'s rules' if settings.org_rules_dir() else None)
        a.rules = str(settings.folder(a.rules) if a.rules else settings.default_rules_dir())
        sources = _sources(a)
        if isinstance(sources, str):
            print(f'error: {sources}', file=sys.stderr)
            return 2
        a.export = sources
        if getattr(a, 'out', None) == '-':
            if a.cmd == 'workbook':
                print('error: --out - writes to standard output, which cannot take the workbook (a binary .xlsx); '
                      'name a file', file=sys.stderr)
                return 2
            a.out = None
        # Checked before the load, which takes a while: a result that cannot be written would be lost. The default
        # month folder is named once the window is known; write_files makes it.
        target = a.out_dir if a.cmd == 'all' else a.out
        out = Path(target).expanduser() if target else None
        if out and a.cmd == 'all' and out.exists() and not out.is_dir():
            print(f'error: --out-dir {out} is a file, not a folder', file=sys.stderr)
            return 2
        if out and a.cmd != 'all' and (out.is_dir() or not out.resolve().parent.is_dir()):
            print(f'error: --out {out} must name a file in a folder that exists', file=sys.stderr)
            return 2
        if out and a.cmd == 'all' and not out.exists() and not out.resolve().parent.is_dir():
            print(f'error: --out-dir {out}: the folder above it does not exist', file=sys.stderr)
            return 2
    clash = _overwrites_input(a, Path(a.out_dir).expanduser() / 'ticket_findings.md'
                              if a.cmd == 'all' and a.out_dir else None)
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

    from .export.common import ExportContext, apply_filters, filter_slug, filter_text, loaded_asset_ids, output_name
    from .pipeline.releases import as_ranges
    from .pipeline import metrics as M
    said = _saved_view(a)
    if a.start and a.end and a.start > a.end:
        print(f'error: --start {a.start} is after --end {a.end}', file=sys.stderr)
        return 2
    if a.start and a.last_days:
        print('error: give --start or --last-days, not both', file=sys.stderr)
        return 2
    example = _example_rules(a)
    if example and not a.allow_example_rules:
        print(f'error: {EX.NOTICE} The rules in {a.rules} are version {example} and the export is not the bundled '
              f"synthetic one. Convert your organization's rules into {settings.ORG_RULES_DIR} (convert-rules --from "
              f'<onsite rules folder>), or pass --rules with the folder of your own rules, or choose it once in the '
              f'app, under Load data, Rules. To write a file marked "{EX.MARK}" anyway, pass --allow-example-rules.',
              file=sys.stderr)
        return 2
    if said:
        print('from the app\'s last settings (--no-saved-view to ignore them): ' + '; '.join(said), file=sys.stderr)
    loaded = _load(a)
    if loaded is None:
        return 2
    out, info, rules, cov = loaded
    ids = loaded_asset_ids(out)
    for col, values in a.filters.items():
        have = {t for ts in out['tags'] for t in ts} if col == 'tag' else set(out[col].astype(str))
        lost = [v for v in values if v not in have]
        if lost:
            field = next(k for k, c in FILTER_NAMES.items() if c == col)
            print(f'warning: no loaded ticket has {field} {", ".join(lost)}', file=sys.stderr)
    covers = f'data covers {out["Created"].min():%Y-%m-%d} to {out["Created"].max():%Y-%m-%d}'
    # As in the app, --last-days ends on the last day of all loaded data, not of the filtered tickets.
    last = dt.date.fromisoformat(a.end) if a.end else out['Created'].max().date()
    first = out['Created'].min().date()
    # The window and release baselines are applied by ExportContext, which needs the tickets before the window.
    out = apply_filters(out, a.filters)
    if out.empty:
        print(f'error: no loaded ticket matches the filters {"; ".join(filter_text(a.filters))}', file=sys.stderr)
        return 2
    start = a.start
    if a.last_days:
        # Not before the first loaded day, as in the app (state.set_window_days): a December export run with the
        # 180-day default was headed "2031-07-05 to 2031-12-31 (180 days)" and named that way.
        start = max(first, last - dt.timedelta(days=a.last_days - 1)).isoformat()
    elif getattr(a, 'window_preset', None) == 'month':
        month = M.last_full_month(out['Created'].min().date(), last)
        if month:
            start, a.end = (d.isoformat() for d in month)
        else:
            print(f'warning: the loaded files cover no full calendar month ({covers}), so the window is all of them',
                  file=sys.stderr)
    kept_lists = [] if a.no_saved_view else settings.read().get('kept_lists')
    ctx = ExportContext.build(out, info, rules, start, a.end, baseline_days=a.baseline_days,
                              after_days=a.after_days, filters=filter_text(a.filters), data_range=cov,
                              asset_ids=ids, focus_by=a.focus_by, focus_top=a.top,
                              compare_days=a.compare_days or 0,
                              actions=_actions(),
                              example_rules=bool(example),
                              kept_lists=kept_lists)
    if getattr(a, 'compare_default', False) and ctx.start is not None and ctx.start <= ctx.end:
        days = F.DEFAULT_COMPARE
        s, e = F.earlier_window(ctx.start, ctx.end, days)
        if (not F.uncovered_days(s, e, as_ranges(ctx.data_range, ctx.full)) or
                F.from_kept(kept_lists, a.focus_by, ctx.start, ctx.end, days, filter_text(a.filters),
                            rules.version)[0] is not None):
            ctx.compare_days = days
            print(f'note: compared with {F.earlier_name(ctx.start, ctx.end, days)}, as Focus does when nothing '
                  'was chosen there; --compare-days or a choice on Focus changes it', file=sys.stderr)
    if ctx.start > ctx.end:
        print(f'error: the window {ctx.start} to {ctx.end} is reversed ({covers})', file=sys.stderr)
        return 2
    if ctx.df.empty:
        print(f'error: no tickets between {ctx.start} and {ctx.end} ({covers})', file=sys.stderr)
        return 2
    if a.cmd != 'all':
        jobs = [(a.cmd, Path(a.out).expanduser() if a.out else None)]
    else:
        # As Save to a folder files it: the month the window ends in, under the reports folder kept in the app.
        folder = Path(a.out_dir).expanduser() if a.out_dir else settings.reports_dir() / f'{ctx.end:%Y-%m}'
        slug = filter_slug(a.filters)
        jobs = [(k, folder / output_name(k, ctx, slug)) for k in OUTPUTS
                if not (a.no_workbook and k == 'workbook')]
        for _, target in jobs:
            clash = _overwrites_input(a, target)
            if clash:
                print(f'error: {clash}', file=sys.stderr)
                return 2
        folder.mkdir(parents=True, exist_ok=True)
    # Built before any is written, so a privacy refusal of one leaves no half set behind.
    built = [(target, _build(kind, ctx)) for kind, target in jobs]
    for target, body in built:
        if target is None:
            sys.stdout.write(body)
            continue
        if isinstance(body, bytes):
            target.write_bytes(body)
        else:
            target.write_text(body, encoding='utf-8')
        print(f'wrote {target}')
    if a.cmd in ('findings', 'all'):
        # As the Export screen does: next month's comparison can use this list without this export loaded.
        if not settings.keep_list(ctx.kept_entry()):
            print('warning: ' + settings.not_kept('The ranked list for next month\'s comparison'), file=sys.stderr)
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
