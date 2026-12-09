"""Tables shared by the workbook, the static snapshot, the findings report and the methodology note."""
from __future__ import annotations

import datetime as dt
import os
import re
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import pandas as pd

from .. import example_notice as EX
from .. import labels as L
from ..pipeline import actions as A
from ..pipeline import focus as F
from ..pipeline import metrics as M
from ..pipeline.privacy import scrub
from ..pipeline.releases import DEFAULT_BASELINE_DAYS, as_ranges, breakdown, gaps, rank_releases, release_impact
from ..pipeline.rules import Rules
from ..pipeline.run import RunInfo


def window(df: pd.DataFrame, start=None, end=None) -> pd.DataFrame:
    out = df
    if start is not None and str(start):
        out = out[out['Created'] >= pd.Timestamp(start)]
    if end is not None and str(end):
        out = out[out['Created'] < pd.Timestamp(end) + pd.Timedelta(days=1)]
    return out


def carries(df: pd.DataFrame, tags) -> pd.Series:
    """Rows carrying any of the tags."""
    want = set(tags)
    # astype: on no rows map gives an object Series, which pandas reads as a list of column names and returns a
    # frame with no columns, so the next screen fails on a missing 'theme'.
    return df['tags'].map(lambda ts: bool(want.intersection(ts))).astype(bool)


def apply_filters(df: pd.DataFrame, values: dict[str, list]) -> pd.DataFrame:
    """The sidebar filters, {column: values}: a ticket is kept when it has one of the values of every column."""
    out = df
    for col, _ in L.FILTER_FIELDS:
        if values.get(col):
            out = out[out[col].isin(values[col])]
    if values.get(L.TAG_FILTER[0]):
        out = out[carries(out, values[L.TAG_FILTER[0]])]
    return out


def filter_text(values: dict[str, list]) -> list[str]:
    """The filters as the files record them, one "Label: values" line per column, in sidebar order."""
    out = []
    for col, label in L.FILTER_FIELDS + [L.TAG_FILTER]:
        if values.get(col):
            name = L.tag_name if col == L.TAG_FILTER[0] else (lambda v: L.PLATFORMS.get(v, str(v)))
            out.append(f'{label}: {", ".join(map(name, values[col]))}')
    return out


def filter_slug(values: dict[str, list]) -> str:
    """The filter values, for the file names: reports for two sites in one window would otherwise share one."""
    picked = [str(v) for vs in values.values() for v in vs]
    return re.sub(r'[^A-Za-z0-9]+', '-', '_'.join(picked)).strip('-')[:40].rstrip('-')


# Every file the Export screen and the CLI write: ticket_<kind>_<rules version>_<start>_<end>, then whatever else
# makes two files of the same window differ, so a folder of them sorts by kind and no download needs renaming.
OUTPUT_EXT = {'findings': 'md', 'workbook': 'xlsx', 'snapshot': 'html', 'methodology': 'md', 'reports': 'zip',
              'share': 'zip'}


def output_name(kind: str, ctx: 'ExportContext', slug: str = '') -> str:
    parts = [f'ticket_{kind}', ctx.rules.version, str(ctx.start), str(ctx.end)]
    if ctx.focus_by != F.DEFAULT_LEVEL:
        parts.append(f'{ctx.focus_by}s')
    if ctx.focus_top != F.TOP:
        parts.append(f'top{ctx.focus_top}')
    if slug:
        parts.append(slug)
    return EX.file_name('_'.join(parts) + '.' + OUTPUT_EXT[kind], ctx.example_rules)


def same_file(a: Path, b: Path) -> bool:
    try:
        return a.exists() and os.path.samefile(a, b)
    except OSError:
        return False


def in_folder(target: Path, folder: Path) -> bool:
    """target is folder or below it. samefile on each parent, as resolve() keeps the typed case and macOS folders
    ignore it (RULES/ is rules/)."""
    return folder.is_dir() and any(same_file(p, folder) for p in (target.resolve(), *target.resolve().parents))


def write_files(folder: Path, files: dict[str, str | bytes], rules_dir: Path) -> list[Path]:
    """Write the built files into folder (made if missing). Refused inside the rules folder, which every load
    reads, so a report there would break the next one."""
    if in_folder(folder, rules_dir):
        raise OSError(f'{folder} is inside the rules folder {rules_dir}, which every load reads')
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for name, body in files.items():
        target = folder / name
        if isinstance(body, bytes):
            target.write_bytes(body)
        else:
            target.write_text(body, encoding='utf-8')
        out.append(target)
    return out


def safe_filters(filters: list[str], full: pd.DataFrame, asset_ids: set[str] | None = None) -> list[str]:
    """Filter labels as they may appear in an export: asset IDs and personal data replaced.

    A model filter value is an asset ID when the asset field had no " - " model part. asset_ids is every ID
    loaded: a picked model can be an asset that the other filters have removed from `full`.
    """
    ids = asset_ids if asset_ids is not None else loaded_asset_ids(full)
    out = []
    for f in filters:
        label, sep, values = f.partition(': ')
        if sep:
            # Distinctive IDs anywhere in the values, then any ID (a bare number too) that is a whole value.
            values = redact_asset_ids(values, ids)
            f = label + sep + ', '.join('[ASSET]' if v.upper() in ids else v for v in values.split(', '))
        out.append(scrub(f))
    return out


# An ID is matched as a run of letters, digits and dashes, so one glued to a file name (export_MAC-000101.xlsx)
# is found; an ID holding any other character (a space, the ", " filter labels join on) is searched for whole.
_ID_RUN = re.compile(r'[A-Za-z0-9-]+')


def _distinctive(a: str) -> bool:
    # Without both a letter and a digit an ID could equal an ordinary word or a year.
    return bool(re.search(r'[A-Za-z]', a) and re.search(r'\d', a))


def find_asset_ids(text: str, ids) -> list[str]:
    """Loaded asset IDs that occur in text, in any case."""
    known = {a.casefold() for a in ids if _distinctive(a)}
    if not known:
        return []
    # A run may join an ID to other words with dashes (export-mac-000101-tickets.xlsx): every stretch of
    # whole dash-separated parts is tried, up to the most parts any ID has, so this stays linear.
    span = max(a.count('-') for a in known) + 1
    found = set()
    for run in _ID_RUN.findall(text):
        parts = run.casefold().split('-')
        for i in range(len(parts)):
            for j in range(i + 1, min(i + span, len(parts)) + 1):
                if '-'.join(parts[i:j]) in known:
                    found.add('-'.join(parts[i:j]))
    folded = text.casefold()
    found |= {a for a in known if not _ID_RUN.fullmatch(a) and a in folded}
    return sorted(found)


def redact_asset_ids(text: str, ids) -> str:
    """text with every loaded asset ID (letters and digits, any case) replaced by [ASSET]."""
    for a in sorted(find_asset_ids(text, ids), key=len, reverse=True):
        text = re.sub(rf'(?<![A-Za-z0-9]){re.escape(a)}(?![A-Za-z0-9])', '[ASSET]', text, flags=re.IGNORECASE)
    return text


def field_list(names) -> str:
    """Export field names as running text: "close notes, work notes and additional comments"."""
    words = [str(n).lower() for n in names]
    return ' and '.join(filter(None, [', '.join(words[:-1]), words[-1]])) if words else 'no field'


def loaded_asset_ids(df: pd.DataFrame) -> set[str]:
    return set(df['asset_id'].unique()) - {''} if 'asset_id' in df else set()


@dataclass
class ExportContext:
    df: pd.DataFrame            # tickets inside the analysis window
    full: pd.DataFrame          # all loaded tickets (release baselines can reach before the window)
    info: RunInfo
    rules: Rules
    start: dt.date | None
    end: dt.date | None
    baseline_days: int = DEFAULT_BASELINE_DAYS
    window_days: int | None = None
    after_days: int | None = None     # None: the same length as the baseline
    filters: list[str] = field(default_factory=list)
    data_range: list | None = None    # (first, last) day pairs the loaded exports cover, all platforms
    generated: str = field(default_factory=lambda: f'{dt.datetime.now():%Y-%m-%d %H:%M}')
    asset_ids: set[str] = field(default_factory=set)   # every loaded ID, for the snapshot's last check
    focus_by: str = F.DEFAULT_LEVEL   # 'theme' or 'subtheme': what the Focus list ranks
    focus_top: int = F.TOP
    compare_days: int = 0             # compare the Focus list with the one this many days earlier (0: no)
    actions: list = field(default_factory=list)   # the action log (pipeline.actions), normalised entries
    kept_lists: list = field(default_factory=list)   # lists kept from earlier findings reports (F.from_kept)
    # {theme: (right, marked)} from Spot-check (F.spot_results); None where no marks are read (the command line).
    spot: dict | None = None
    # Example rules ran on files that are not the bundled synthetic export (example_notice.applies): every
    # export is then stamped. The caller knows the files' hashes; this class only sees their rows.
    example_rules: bool = False

    @classmethod
    def build(cls, full: pd.DataFrame, info: RunInfo, rules: Rules, start=None, end=None,
              baseline_days: int = DEFAULT_BASELINE_DAYS, window_days: int | None = None, after_days: int | None = None,
              filters: list[str] | None = None, data_range: list | None = None,
              asset_ids: set[str] | None = None, focus_by: str = F.DEFAULT_LEVEL,
              focus_top: int = F.TOP, compare_days: int = 0, actions: list | None = None,
              example_rules: bool = False, kept_lists: list | None = None,
              spot: dict | None = None) -> 'ExportContext':
        if focus_by not in F.LEVELS:
            raise ValueError(f'focus_by must be one of {F.LEVELS}, got {focus_by!r}')
        full = M.add_repeat_flags(full) if 'repeat_30d' not in full else full
        ids = asset_ids if asset_ids is not None else loaded_asset_ids(full)
        df = window(full, start, end)
        first, last = (full['Created'].min().date(), full['Created'].max().date()) if len(full) else (None, None)
        s = pd.Timestamp(start).date() if start else first
        e = pd.Timestamp(end).date() if end else last
        # The app and the CLI pass the load report's coverage, taken before duplicates are dropped; without one,
        # full's own rows give the day ranges (all platforms, not the Mac tickets').
        return cls(df=df, full=full, info=info, rules=rules, start=s, end=e,
                   baseline_days=baseline_days, window_days=window_days, after_days=after_days,
                   filters=safe_filters(list(filters or []), full, ids),
                   data_range=as_ranges(data_range, full) or None, asset_ids=ids,
                   focus_by=focus_by, focus_top=max(1, int(focus_top)), compare_days=max(0, int(compare_days or 0)),
                   actions=[A.normal(a) for a in actions or []], example_rules=bool(example_rules),
                   kept_lists=list(kept_lists or []), spot=None if spot is None else dict(spot))

    # Cached: each access copied every Mac ticket with its note fields, and one export reads them a dozen times.
    # Nothing writes to a context after build(), nor to these frames.
    @cached_property
    def mac(self) -> pd.DataFrame:
        return self.df[self.df['platform'] == 'macOS']

    @cached_property
    def mac_all(self) -> pd.DataFrame:
        """Mac tickets in all loaded data: release baselines and after-phases can reach outside the window."""
        return self.full[self.full['platform'] == 'macOS']

    def releases(self) -> pd.DataFrame:
        rel = self.rules.release_list
        if not rel:
            return pd.DataFrame()
        return rank_releases(release_impact(self.mac_all, rel, self.baseline_days, self.window_days,
                                            self.after_days, data_range=self.data_range))

    def _release_breakdown(self, by) -> pd.DataFrame:
        rel, mac_all = self.rules.release_list, self.mac_all
        parts = []
        for r in rel:
            b = breakdown(mac_all, r, rel, by, self.baseline_days, self.window_days, self.data_range)
            b.insert(0, 'release', r['name'])
            parts.append(b)
        return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()

    def release_by_theme(self) -> pd.DataFrame:
        return self._release_breakdown('theme')

    def release_by_subtheme(self) -> pd.DataFrame:
        return self._release_breakdown(['theme', 'subtheme'])

    def focus(self) -> pd.DataFrame:
        """Top Mac problems with reasons, suggested actions and checks (pipeline.focus). Worked out once: the
        snapshot reads it for its tables and again for its cards."""
        return self._focus

    @cached_property
    def _focus(self) -> pd.DataFrame:
        return F.focus(self.df, self.full, self.rules, end=self.end, ranges=self.data_range,
                       top=self.focus_top, by=self.focus_by,
                       baseline_days=self.baseline_days, window_days=self.window_days)

    def more_evidence(self, r: dict) -> list[str]:
        """An item's lines after its main evidence: F.evidence's, then its theme's spot-check result."""
        return r['evidence'] + [x for x in [F.spot_line(r['theme'], self.spot)] if x]

    @cached_property
    def changes(self) -> tuple[str, dict, list[str]] | None:
        """The Focus list against the one compare_days earlier (F.earlier, F.compare): (the earlier window as text,
        each item's line, the items no longer on the list), or (why there is no comparison, {}, []). None when no
        comparison was asked for."""
        if not self.compare_days or self.start is None:
            return None
        args = dict(ranges=self.data_range, baseline_days=self.baseline_days, window_days=self.window_days,
                    by=self.focus_by)
        before, when = F.earlier(self.full, self.rules, self.start, self.end, self.compare_days, **args)
        kept = ''
        if before is None:
            before, kept = F.from_kept(self.kept_lists, self.focus_by, self.start, self.end, self.compare_days,
                                       self.filters, self.rules.version)
            if before is None:
                return when, {}, []
            when = kept
        return (when, *F.compare(self.focus(), self.ranked, before, self.compare_days, kept=bool(kept),
                                 name=self.compare_name))

    @property
    def compare_name(self) -> str:
        """What the earlier list is called: the month before for a whole calendar month (F.earlier_name)."""
        return F.earlier_name(self.start, self.end, self.compare_days)

    @cached_property
    def ranked(self) -> pd.DataFrame:
        """Every Mac item the Focus list ranks, not only the top ones."""
        return F.problems(self.df, self.full, self.rules.release_list, self.end, self.data_range, self.baseline_days,
                          self.window_days, self.focus_by)

    def kept_entry(self) -> dict | None:
        """This window's ranked list, to keep for next month's comparison; None with example rules on real data,
        whose ranks are not real."""
        if self.example_rules or self.start is None or self.df.empty:
            return None
        return F.kept_entry(self.ranked, self.focus_by, self.start, self.end, self.rules.version, self.filters,
                            dt.date.today())

    def change_of(self, r: dict) -> str:
        """An item's line from changes, or ''."""
        return self.changes[1].get((r['theme'], r['subtheme'] or ''), '') if self.changes else ''

    def action_table(self, owner: bool = True) -> pd.DataFrame:
        """The action log with each action's measured effect (all loaded Mac tickets, sidebar filters applied)."""
        return A.table(self.mac_all, self.actions, self.data_range or as_ranges(None, self.full), owner)

    def aggregate_tables(self) -> dict[str, pd.DataFrame]:
        """Aggregates only: no ticket text, no asset IDs, no incident numbers."""
        df, mac = self.df, self.mac
        stats = M.overview_stats(df)
        summary = pd.DataFrame([
            ('Tickets', stats['tickets']), ('Mac tickets', stats['mac_tickets']),
            ('Unique Mac assets', stats['unique_mac_assets']), ('Mobile tickets', stats['mobile_tickets']),
            *[(f'Mobile: {k}', v) for k, v in sorted(stats['mobile_by_device'].items())],
            ('Windows tickets', stats['windows_tickets']), ('Escalated (all platforms)', stats['escalated_share']),
            ('No usable close note (all platforms)', stats['low_info_tickets']),
        ], columns=['measure', 'value'])
        mob = df[df['platform'] == 'mobile']
        subthemes = mac.groupby(['theme', 'subtheme']).size().rename('tickets').reset_index() \
            .sort_values(['theme', 'tickets'], ascending=[True, False])
        weekly = M.trend(mac, 'week', start=self.start, end=self.end, ranges=self.data_range)
        weekly['week'] = weekly['week'].dt.date
        # Months from the plain trend, so quiet months show as 0 and partial months are marked as on the weekly sheet.
        months = M.trend(mac, 'month', start=self.start, end=self.end, ranges=self.data_range).set_index('month')
        monthly = (M.trend(mac, 'month', 'theme').pivot(index='month', columns='theme', values='tickets')
                   .reindex(months.index).fillna(0).astype(int))
        if 'partial' in months:
            monthly['partial'] = months['partial']
        monthly = monthly.rename_axis(index='month', columns=None).reset_index()
        monthly['month'] = monthly['month'].dt.strftime('%Y-%m')
        fm = M.followup_matrix(M.followup_pairs(mac))
        kb = M.kb_table(mac)
        kb_counts = kb.groupby('article')['tickets'].sum().sort_values(ascending=False).reset_index() if len(kb) else kb
        focus = self.focus()

        by_kind = focus['suggestions'].map(F.split)

        def lines(i):
            return by_kind.map(lambda kinds: '\n'.join(F.as_text(s) for s in kinds[i]))
        focus = focus[['rank', 'theme', 'subtheme', 'tickets', 'share', 'score', 'why']].assign(
            more_evidence=[('\n'.join(self.more_evidence(r))) for r in focus.to_dict('records')],
            largest_subthemes=focus['drivers'].map(F.drivers_text), actions=lines(0), checks=lines(1))
        if self.changes:
            focus.insert(6, 'Since ' + self.compare_name.removeprefix('the list ').removeprefix('for '),
                         [self.change_of(r) for r in focus.to_dict('records')])
        if self.focus_by == 'theme':
            focus = focus.drop(columns='subtheme')
        else:
            focus = focus.drop(columns='largest_subthemes')
        return {
            'Summary': summary,
            'Focus': focus,
            'Platforms': df['platform'].value_counts().rename_axis('platform').rename('tickets').reset_index(),
            'Mobile themes': mob.groupby(['mobile_theme', 'subtheme']).size().rename('tickets').reset_index()
                .rename(columns={'subtheme': 'device'}),
            'Themes': M.theme_table(mac),
            **({'Theme groups': M.group_table(mac, self.rules.theme_groups)} if self.rules.theme_groups else {}),
            'Sub-themes': subthemes,
            'Classification basis': M.basis_table(mac),
            'Tag rates': M.tag_rates(mac, 'theme'),
            'Weekly trend': weekly,
            'Monthly by theme': monthly,
            'Releases': self.releases(),
            'Release by theme': self.release_by_theme(),
            'Release by sub-theme': self.release_by_subtheme(),
            'Follow-up 30d': fm.reset_index().rename(columns={'from': 'from \\ to'}) if len(fm) else fm,
            'Tickets per asset': M.tickets_per_asset(mac),
            'Repeat assets': M.repeat_assets(mac),
            'Documentation gaps': M.documentation_gaps(mac, self.rules.expected_tags).assign(
                most_missed=lambda g: g['most_missed'].map(lambda t: L.tag_name(t) if t else t)),
            **({'Expected tags': M.expected_gaps(df, self.rules.expected_tags).assign(
                tag=lambda g: g['tag'].map(L.tag_name))} if self.rules.expected_tags else {}),
            'KB articles': kb_counts,
            **({'Actions': self.action_table()} if self.actions else {}),
        }

    def methodology(self) -> dict:
        return {
            **({'notice': EX.NOTICE} if self.example_rules else {}),
            'rules_version': self.rules.version,
            'data_window': f'{self.start} to {self.end}',
            # File names are free text typed by whoever saved the export, and can carry an asset ID.
            'source_files': [redact_asset_ids(scrub(f), self.asset_ids) for f in self.info.source_files],
            'rows_loaded': self.info.rows,
            'rows_in_window': len(self.df),
            'template_lines': self.info.template_lines,
            'cleaned_fields': field_list(self.rules.themes['template_cleaning']['applies_to']),
            'release_baseline_days': self.baseline_days,
            'release_window_days': self.window_days or 'set per release in releases.yaml',
            'release_after_days': self.baseline_days if self.after_days is None else self.after_days,
            # Every gap between the loaded files, inside the analysis window or not: release phases read
            # all loaded data, so a gap before the window can still shorten a baseline.
            'data_gaps': [f'{a} to {b}' for a, b in gaps(self.data_range or [])] or ['none'],
            'repeat_30d': M.REPEAT_DEFINITION,
            'repeat_assets': M.REPEAT_ASSET_DEFINITION,
            'documentation_gap': M.DOC_GAP_DEFINITION,
            'concentration': F.CONCENTRATION_NOTE,
            'spot_check': (F.SPOT_NOTE if self.spot else
                           F.SPOT_NOTE + '. No spot-check marks for these files' if self.spot is not None else
                           'Spot-check results are not included: the command line does not read the marks'),
            'expected_tags': [f'{k}: {", ".join(map(L.tag_name, v))}' for k, v in self.rules.expected_tags.items()]
            or ['none'],
            'escalated': M.ESCALATION_DEFINITION,
            'release_link': F.release_note(self.baseline_days),
            'focus_level': F.LEVEL_NOUNS[self.focus_by][1],
            'focus_score': F.SCORE_NOTE,
            'focus_suggestions': F.suggestions_note(self.rules.playbook),
            'focus_compare': (f'Compared with {self.compare_name}: the list ranked the same way on that window '
                              'from the loaded tickets, or the list a findings report kept for it when the loaded '
                              'files do not reach back. ' + F.COMPARE_HELP if self.compare_days and self.start
                              else 'Not compared with an earlier list.'),
            'filters': self.filters or ['none'],
            'generated': self.generated,
        }
