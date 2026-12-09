"""Session state, on-disk cache and global filters shared by every screen."""
from __future__ import annotations

import hashlib
import os
import pickle
import shutil
import stat
import tempfile
import datetime as dt
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from .. import CACHE_DIR, DEFAULT_RULES_DIR, PACKAGE_DIR
from .. import example_notice as EX
from .. import settings
from .. import labels as L
from ..labels import LABELS, PERCENT
from ..export.common import apply_filters, filter_text
from ..mdtext import escape
from ..pipeline import focus as F
from ..pipeline import metrics as M
from ..pipeline.load import load_exports
from ..pipeline.releases import coverage as coverage_of
from ..pipeline.rules import Rules, RulesError, load_rules
from ..pipeline.run import analyze

DEFAULT_WINDOW_DAYS = 180
CACHE_KEEP = 3
LAST_FILES = 'last_files.pkl'
# The set LAST_FILES held before the last load replaced it, so a click on the wrong load button can be undone.
PREVIOUS_FILES = 'previous_files.pkl'
# Built from the loaded data, so stale once new data arrives (rt_ are Rule tuning's kept previews).
DERIVED_KEYS = ('xlsx', 'html', 'findings', 'rt_preview', 'rt_focus_preview', 'rt_draft_frame', 'rt_phrases',
                'fo_ranked', 'fo_earlier', 'rt_draft_rules')


def rules_dir() -> Path:
    """This session's rules folder; a new session starts from the one chosen last time (settings), else the
    organization's rules in local/rules, so they need not be chosen again on every visit."""
    return Path(st.session_state.get('rules_dir') or settings.default_rules_dir())


def current_rules() -> Rules:
    if 'rules' not in st.session_state:
        d = rules_dir()
        try:
            st.session_state['rules'] = load_rules(d)
        except (RulesError, OSError) as e:
            if st.session_state.get('rules_dir') or d == DEFAULT_RULES_DIR:
                raise
            # The folder kept from an earlier session no longer loads (edited or moved since): every screen
            # would fail, so the shipped rules stand in (outside Demo mode only to say the rules need setting up)
            # and Load data says why.
            st.session_state['rules_note'] = (f'The rules folder {d} could not be loaded ({e}). '
                                              + ('The shipped example rules are used instead.' if settings.demo_mode()
                                                 else 'Set up the rules folder again below.'))
            st.session_state['rules_dir'] = str(DEFAULT_RULES_DIR)
            st.session_state['rules'] = load_rules(DEFAULT_RULES_DIR)
    return st.session_state['rules']


def rules_ready() -> bool:
    """Rules of the organization's own are in use, or Demo mode lets the shipped example rules run. Until then
    Load data asks for the rules folder and no screen loads data."""
    if settings.demo_mode():
        return True
    try:
        return not EX.is_example(current_rules().version)
    except (RulesError, OSError):
        return False


def kept_filters() -> dict:
    """The filters the last report built in the app used (keep_report_filters), which the view keeps."""
    if '_kept_filters' not in st.session_state:
        v = settings.read().get('view')
        st.session_state['_kept_filters'] = (v.get('filters') if isinstance(v, dict) else None) or {}
    return st.session_state['_kept_filters']


def keep_report_filters() -> None:
    """Keep the sidebar filters a report was just built with. Only then: kept on every run, a site picked for a
    quick look became the next session's filters and the next monthly CLI run's, its files named for that site."""
    st.session_state['_kept_filters'] = filter_values()


def view_settings() -> dict:
    """What the exports depend on besides the data and the rules. Kept between sessions and applied again when a
    new session loads data, so this month's report is set up like last month's. The filters are those of the
    last report built here; a window of the default length is not kept, so a short first export does not fix
    the length for longer ones."""
    win = st.session_state.get('window')
    own = bool(win) and data() is not None and tuple(win) != default_window(data())
    return {'filters': kept_filters(), 'window_days': (win[1] - win[0]).days + 1 if own else None,
            'window_preset': kept_preset(data(), win),
            'focus_by': st.session_state.get('focus_by'), 'focus_top': st.session_state.get('focus_top'),
            # 0 kept as itself: "Nothing" chosen on purpose is not the never-chosen None, which compares with last
            # month's list when it can.
            'focus_cmp': st.session_state.get('focus_cmp'),
            'ri_base': st.session_state.get('ri_base_value'), 'ri_after': st.session_state.get('ri_after_value'),
            'ri_pick': st.session_state.get('ri_pick_value') if st.session_state.get('ri_pick_value') != 'Custom date…'
            else None}


def save_view() -> None:
    """Write the view settings when they changed since the last write in this session."""
    if data() is None:
        return
    view = view_settings()
    if view != st.session_state.get('_saved_view'):
        st.session_state['_saved_view'] = view
        settings.update(view=view)


def apply_view(view: dict, everything: bool = True) -> tuple[list[str], list[str]]:
    """Set view settings again on the loaded data: (what was set, as text; filter values the data lacks).
    everything=False sets only the filters and the window length, for other files in the same session."""
    df = data()
    said, missing = [], []
    if view.get('filters'):
        missing = restore_filters(view['filters'])
        said += [f'{dict(FILTER_FIELDS + [TAG_FILTER]).get(c, c)}: {", ".join(map(str, v))}'
                 for c, v in view['filters'].items() if any(x not in missing for x in map(str, v))]
    days = view.get('window_days')
    if view.get('window_preset') in KEPT_PRESETS:
        if set_window_preset(df, view['window_preset']):
            said.append(f'window: {WINDOWS[view["window_preset"]].lower()}')
        else:
            said.append('the default window, as these files cover no full calendar month')
    elif isinstance(days, int) and days > 0 and days != DEFAULT_WINDOW_DAYS:
        set_window_days(df, days)
        said.append(f'window of {days} days ending on the last day of data')
    if everything:
        by = view.get('focus_by')
        for key, value_key, text in (('focus_by', 'focus_by', 'Focus ranks ' + (
                                         F.LEVEL_NOUNS[by][1] if by in F.LEVEL_NOUNS else '{}')),
                                     ('focus_top', 'focus_top', 'Focus shows the top {}'),
                                     ('focus_cmp', 'focus_cmp', 'Focus compares with the list {} days earlier'),
                                     ('ri_base', 'ri_base_value', 'release baseline {} business days'),
                                     ('ri_after', 'ri_after_value', 'release after phase {} business days')):
            v = view.get(key)
            if v is not None:
                st.session_state[value_key] = v
                said.append('Focus compares with nothing' if key == 'focus_cmp' and v == 0 else text.format(v))
        # A release kept from last month is set again only while these files reach it; otherwise Release impact
        # opens on the latest one they hold.
        rel = next((r for r in current_rules().release_list if r['name'] == view.get('ri_pick')), None)
        cov = coverage()
        if rel and cov and cov[0][0] <= pd.Timestamp(rel['start']).date() <= cov[-1][1]:
            st.session_state['ri_pick_value'] = rel['name']
            said.append(f'release {rel["name"]}')
    return said, missing


# The quick windows kept by name between sessions and loads: as a day count, the last full month of next month's
# data would end on its last ticket and cover parts of two months.
KEPT_PRESETS = ('month', 'all')


def kept_preset(df: pd.DataFrame | None, win) -> str | None:
    """'month' or 'all' when the window is that quick length and not the default one, else None."""
    if df is None or not win or tuple(win) == default_window(df):
        return None
    p = window_preset(df, win)
    return p if p in KEPT_PRESETS else None


def set_window_preset(df: pd.DataFrame, preset: str) -> bool:
    """Set the last full month or all data; False, and the default window, when the data covers no whole month."""
    lo, hi = df['Created'].min().date(), df['Created'].max().date()
    win = M.last_full_month(lo, hi) if preset == 'month' else (lo, hi)
    st.session_state['window'] = win or default_window(df)
    st.session_state.pop('window_input', None)
    return win is not None


def set_window_days(df: pd.DataFrame, days: int) -> None:
    """An analysis window of this many days ending on the last day of df."""
    end = df['Created'].max().date()
    st.session_state['window'] = (max(df['Created'].min().date(), end - dt.timedelta(days=days - 1)), end)
    st.session_state.pop('window_input', None)


def restore_last_view() -> None:
    """On a session's first load, set the view settings kept from the last session again (Load data says so)."""
    if st.session_state.get('_view_restored') or data() is None:
        return
    st.session_state['_view_restored'] = True
    view = settings.read().get('view')
    if isinstance(view, dict):
        said, missing = apply_view(view)
        if said or missing:
            st.session_state['view_note'] = (said, missing)
            st.session_state['view_toast'] = 'Settings from the last session applied: ' + '; '.join(said) + '.'


def default_view() -> None:
    """Undo restore_last_view: default filters, window, Focus list and release phases."""
    reset_filters()
    st.session_state['_kept_filters'] = {}
    for k in ('focus_by', 'focus_top', 'focus_cmp', 'ri_base_value', 'ri_after_value', 'ri_pick_value'):
        st.session_state.pop(k, None)


def _cache_key(files: list[tuple[str, bytes]], rules: Rules) -> str:
    h = hashlib.sha256()
    # A pandas upgrade can change the pickled frame layout; an old entry is then a miss, not an error.
    h.update(f'{pd.__version__}\0'.encode())
    # The pipeline source is part of the key, so a code change never reads a pickle with old columns.
    for src in sorted((PACKAGE_DIR / 'pipeline').glob('*.py')):
        h.update(src.read_bytes())
    # In load order: between files that reach the same date, the first copy of a duplicate number wins.
    for name, data in files:
        h.update(name.encode())
        h.update(hashlib.sha256(data).digest())
    # Name and length keep a line moved from one rules file to the next from hashing the same.
    for n in sorted(rules.texts):
        text = rules.texts[n].encode()
        h.update(f'{n}\0{len(text)}\0'.encode())
        h.update(text)
    return h.hexdigest()[:24]


def load_and_analyze(files: list[tuple[str, bytes]], rules: Rules, loaded=None):
    """Load, validate and classify. Results are cached in the project folder, never in system temp.

    loaded, (frame, load report) of these same files analyzed with other rules, saves reading the Excel again:
    analyze() rewrites every column it derives, so the result is the one a fresh load gives.
    """
    key = _cache_key(files, rules)
    path = CACHE_DIR / f'{key}.pkl'
    if path.exists():
        try:
            hit = _read_private(path)
        # A cut-off, foreign, outdated or bit-flipped pickle can fail inside pandas' own unpickling with almost
        # any exception (KeyError, AssertionError, NotImplementedError among them); it is a cache, so recompute.
        except Exception:  # noqa: BLE001
            hit = None
            path.unlink(missing_ok=True)
        if hit is not None:
            path.touch()  # recently used entries survive pruning
            return hit
    df, rep = loaded if loaded is not None else load_exports(files)
    if df is None:
        return None, None, rep
    out, info = analyze(df, rules, rep.files)
    out = M.add_repeat_flags(out)
    try:
        _write_private(path, (out, info, rep))
    except OSError:
        pass  # caching is only a speed-up: a write racing "Clear cached data" must not fail the load
    prune_cache()
    return out, info, rep


def _mtime(p: Path) -> float | None:
    try:
        return p.stat().st_mtime
    except OSError:
        return None  # removed by another session's prune since the glob


def prune_cache(keep: int = CACHE_KEEP) -> None:
    """Each analysis pickle holds the full ticket text; keep only the most recent few."""
    runs = [(m, p) for p in CACHE_DIR.glob('*.pkl') if p.name not in (LAST_FILES, PREVIOUS_FILES)
            and (m := _mtime(p)) is not None]
    for _, old in sorted(runs, reverse=True)[keep:]:
        old.unlink(missing_ok=True)
    # A process killed mid-write leaves its temp file, which holds full ticket text. An hour is far longer than
    # any write, so a live write is never removed.
    cutoff = time.time() - 3600
    for tmp in CACHE_DIR.glob('.*.tmp'):
        m = _mtime(tmp)
        if m is not None and m < cutoff:
            tmp.unlink(missing_ok=True)


def default_window(df: pd.DataFrame) -> tuple:
    end = df['Created'].max().date()
    return max(df['Created'].min().date(), end - pd.Timedelta(days=DEFAULT_WINDOW_DAYS - 1)), end


def remember_files(files: list[tuple[str, bytes]], rep=None, view_before: dict | None = None) -> None:
    """Keep the last loaded files in the project cache, so a browser refresh does not mean re-uploading. rep, the
    load report, adds what the Reopen button says about them: every ServiceNow export is called incident.xlsx.
    view_before, the filters and window the replaced files had, goes with them for Go back."""
    about = {} if rep is None else {'rows': rep.rows, 'first': rep.date_min.date(), 'last': rep.date_max.date(),
                                    'loaded': dt.date.today()}
    try:
        old = last_load()
        if old and [EX.sha256(b) for _, b in old['files']] != [EX.sha256(b) for _, b in files]:
            _write_private(CACHE_DIR / PREVIOUS_FILES, {**old, **({'view': view_before} if view_before else {})})
        _write_private(CACHE_DIR / LAST_FILES, {'files': files, **about})
    except OSError:
        pass  # only a convenience; the loaded data is already in the session


def _write_private(path: Path, obj) -> None:
    # The cache holds full ticket text; other accounts on the machine should not read it.
    CACHE_DIR.mkdir(mode=0o700, exist_ok=True)
    os.chmod(CACHE_DIR, 0o700)
    # Write a temp file and rename it, so a crash or a second session never leaves a cut-off pickle in place.
    # mkstemp gives each write its own 0600 file: app sessions are threads of one process and share a pid.
    fd, name = tempfile.mkstemp(dir=CACHE_DIR, prefix=f'.{path.name}.', suffix='.tmp')
    tmp = Path(name)
    try:
        with os.fdopen(fd, 'wb') as fh:
            pickle.dump(obj, fh)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def last_load(name: str = LAST_FILES) -> dict | None:
    """The last loaded files ('files') and, when kept with them, their rows, first and last day and load date.
    name=PREVIOUS_FILES gives the set loaded before those."""
    path = CACHE_DIR / name
    if not path.exists():
        return None
    try:
        got = _read_private(path)
    except Exception:  # noqa: BLE001 - damaged like a cache entry above; the user just picks the files again
        return None
    # A file kept before the description was added holds the list of files alone.
    return {'files': got} if isinstance(got, list) else got if isinstance(got, dict) and got.get('files') else None


def last_files() -> list[tuple[str, bytes]] | None:
    return (last_load() or {}).get('files')


# One store for every load: a mark judges a ticket's classification (number, short description, theme, sub-theme),
# which next month's export carries again. Kept per set of files before, adding a month dropped every mark.
MARKS_FILE = 'spot_marks.marks'


def _marks_path() -> Path | None:
    return CACHE_DIR / MARKS_FILE if st.session_state.get('file_hashes') else None


def _old_marks() -> dict:
    """Marks kept per set of files by earlier versions, for the files loaded now, keyed as the store keys them."""
    hashes = st.session_state.get('file_hashes') or []
    path = CACHE_DIR / f'spot_marks_{hashlib.sha256(chr(0).join(hashes).encode()).hexdigest()[:24]}.marks'
    try:
        got = _read_private(path) if path.exists() else None
    except Exception:  # noqa: BLE001 - damaged like a cache entry; the marks are a convenience
        return {}
    return {k[1:]: v for k, v in got.items() if isinstance(k, tuple) and len(k) == 5} if isinstance(got, dict) else {}


def kept_marks() -> dict:
    """Spot-check marks kept from earlier sessions. In the cache, not local/: they name tickets, and "Clear cached
    data" removes them with the rest of the ticket data."""
    path = _marks_path()
    if path is None:
        return {}
    if not path.exists():
        return _old_marks()
    try:
        got = _read_private(path)
    except Exception:  # noqa: BLE001 - damaged like a cache entry; the marks are a convenience
        return {}
    return got if isinstance(got, dict) else {}


def spot_marks() -> dict:
    """The Spot-check marks: this session's, or those kept for the loaded files when Rule tuning has not been
    opened yet."""
    if 'spot_marks' not in st.session_state:
        st.session_state['spot_marks'] = kept_marks()
    return st.session_state['spot_marks']


def keep_marks(marks: dict) -> None:
    path = _marks_path()
    if path is None:
        return
    try:
        _write_private(path, dict(marks))
    except OSError:
        pass


def _read_private(path: Path):
    """Unpickle a cache file, or None when it may not be the app's own.

    Unpickling runs code, so only a regular file in a folder that both belong to this user and that no one else
    can write is read: a project folder that is shared, synced or copied from someone else could otherwise
    plant a file that runs on opening Load data.
    """
    uid = os.geteuid() if hasattr(os, 'geteuid') else None
    folder = os.lstat(CACHE_DIR)
    if not stat.S_ISDIR(folder.st_mode) or not _owned_private(folder, uid):
        return None
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as fh:
        info = os.fstat(fh.fileno())
        if not stat.S_ISREG(info.st_mode) or not _owned_private(info, uid):
            return None
        return pickle.load(fh)


def _owned_private(info: os.stat_result, uid: int | None) -> bool:
    if uid is None:  # Windows: no POSIX owner or mode bits to check
        return True
    return info.st_uid == uid and not info.st_mode & 0o077


def set_data(df, info, rep, files) -> None:
    hashes = [EX.sha256(data) for _, data in files]
    # Other files start unfiltered, even where a filtered site or model is in both: a filter set for one export
    # would quietly hide tickets in the next. Compared by content: every ServiceNow incident export is called
    # incident.xlsx, so next month's file has last month's name. A reload of the same files keeps the filters and
    # the window, which reanalyze relies on after a rules save or a switch of rules folder.
    old, old_df, win = st.session_state.get('file_hashes') or [], data(), st.session_state.get('window')
    same = hashes == old and win
    # Files added to the loaded ones keep the filters: they were chosen for tickets that are all still loaded.
    extends = bool(old) and len(hashes) > len(old) and hashes[:len(old)] == old and win
    # A window of the default length follows the data; a length of its own (90 days, say) carries over, and so
    # does the last full month or all data, as itself.
    own = bool(win) and old_df is not None and win != default_window(old_df)
    quick = window_preset(old_df, win) if own else None
    days = (win[1] - win[0]).days + 1 if own else None
    st.session_state['data'] = df
    st.session_state['info'] = info
    st.session_state['report'] = rep
    st.session_state['files'] = files
    # Hashed once per load: example_rules() compares them with the bundled export on every run.
    st.session_state['file_hashes'] = hashes
    if extends:
        # Dates picked by hand still fall inside the loaded data, so they stay; a quick length follows the new last
        # day, as its name says.
        if quick in KEPT_PRESETS:
            set_window_preset(df, quick)
        elif quick and quick.isdigit():
            set_window_days(df, int(quick))
        elif not days:
            st.session_state['window'] = default_window(df)
            st.session_state.pop('window_input', None)
    elif not same:
        reset_filters()
        if quick in KEPT_PRESETS:
            set_window_preset(df, quick)
        elif days:
            set_window_days(df, days)
    if not same:
        # Row labels and marks belong to the files they were made on: the explorer would open another file's
        # ticket under the same label, and Spot-check would count and write the old files' marks as these.
        for k in ('ex_table', 'ex_table_value', 'spot_marks', 'drill'):
            st.session_state.pop(k, None)
        if not extends:
            for k in EXPLORER_KEYS:
                st.session_state.pop(k, None)
                st.session_state.pop(f'{k}_value', None)
    # New data (a reload, or rules edited under the same version) makes any built export outdated,
    # and the Export screen's signature cannot see a change inside the rules. A drill stays on a reload of the
    # same files (a rules save): the explorer names what it narrows to.
    for k in DERIVED_KEYS:
        st.session_state.pop(k, None)


def reanalyze() -> None:
    """Rerun classification on the loaded files with the current rules (after a rules save or a switch of rules
    folder)."""
    files = st.session_state.get('files')
    if not files:
        return
    loaded = (data(), st.session_state['report']) if data() is not None and st.session_state.get('report') else None
    df, info, rep = load_and_analyze(files, current_rules(), loaded)
    if df is not None:
        set_data(df, info, rep, files)


DATA_KEYS = ('data', 'info', 'report', 'files', 'file_hashes', 'window', 'ld_reset_note', 'view_note') + DERIVED_KEYS
# Streamlit drops the state of a widget that a run does not draw (a drill to the explorer, the Load data screen), so a
# screen choice that should come back is copied into a key no widget uses. Two ways of doing it:
# - Seed index= or value= from the copy and write the result back after the call (release_impact, repeat_devices'
#   platform, pair and typed ID, theme_detail's interval, rule_tuning's Spot-check seed and marks).
# - Set the widget's own key from the copy before drawing it and copy back in on_change (the sidebar filters, the
#   theme and asset boxes, Focus's focus_by, focus_top and focus_cmp). Needed where code must move the widget (a drill, a newly selected row), since a keyed
#   widget that has state ignores index=, and where a filter can take the pick away and bring it back: the copy is
#   only written by the user, so the fallback shown meanwhile does not replace it.
# Each screen checks its copy against the options it has now, which is what keeps a choice from other data out.
# These are the copies forget_data drops with the data. The ones other screens read stay: ri_base_value and
# ri_after_value (Focus and the export), focus_by, focus_top and focus_cmp (the export).
VIEW_KEYS = ('ri_pick_value', 'ri_date_value', 'ri_label_value', 'ri_win_values', 'ri_rank_row', 'rd_plat_value',
             'rd_pair_value', 'rd_asset_value', 'rd_typed_value', 'td_theme_value', 'td_from', 'td_freq_value',
             'spot_seed_value', 'spot_theme_value', 'spot_from', 'spot_marks', 'ex_q_value', 'ex_theme_value', 'ex_sub_value',
             'ex_basis_value', 'ex_tag_value', 'ex_low_value', 'ex_table_value', 'ex_rule_value', 'ex_regex_value')


def shown_last(last: dict | None) -> dict | None:
    """Kept files to offer again: outside Demo mode not the bundled synthetic export, loaded in a demo."""
    if last and not settings.demo_mode() and EX.bundled_hash() in {EX.sha256(b) for _, b in last['files']}:
        return None
    return last


def forget_data() -> None:
    """Drop the loaded data and everything derived from it (sidebar summary, built exports, screen choices)."""
    for k in DATA_KEYS + VIEW_KEYS:
        st.session_state.pop(k, None)


def clear_cache() -> None:
    if CACHE_DIR.exists():
        shutil.rmtree(CACHE_DIR)
    forget_data()
    reset_filters()


def data() -> pd.DataFrame | None:
    return st.session_state.get('data')


def coverage() -> list:
    """Day ranges the loaded exports cover (all platforms, no filters); see releases.coverage."""
    df = data()
    if df is None:
        return []
    # The load report's ranges are taken before duplicates are dropped, so they are preferred; data set without
    # a report has only its rows to go by.
    return getattr(st.session_state.get('report'), 'coverage', None) or coverage_of(df)


def partial_day_caption() -> str:
    """A sentence for trend captions when the last loaded day is partial (see releases.partial_last_day), else ''."""
    part = getattr(st.session_state.get('report'), 'partial_day', None)
    if not part:
        return ''
    return (f' The last day, {part[0]}, looks partial (last ticket at {part[1]:%H:%M}), so its week counts as '
            'partly covered.')


def last_label(last: dict) -> str:
    """The kept files, described: every ServiceNow export is called incident.xlsx."""
    names = ', '.join(n for n, _ in last['files'])
    if 'rows' not in last:
        return names
    return f'{names} ({last["rows"]:,} tickets, {last["first"]} to {last["last"]}, loaded {last["loaded"]})'


def require_data() -> pd.DataFrame:
    df = data()
    if df is None:
        page = (st.session_state.get('pages') or {}).get('load')
        if not rules_ready():
            st.info('Set up your rules folder on Load data first.')
            if page is not None:
                st.page_link(page, label='Go to Load data', icon=':material/upload_file:')
            st.stop()
        st.info('No data loaded yet. Load an export' + (', or the bundled synthetic one,' if settings.demo_mode()
                                                         else '') + ' first.')
        if page is not None:
            st.page_link(page, label='Go to Load data', icon=':material/upload_file:')
        last = shown_last(last_load())
        # After a refresh or in a new session the kept files reopen here and this screen comes back, instead of a
        # trip to Load data and back.
        if last:
            st.caption('Last files: ' + md(last_label(last)) + '.')
        if last and st.button('Reopen last files', type='primary', key='rq_reopen', shortcut='Alt+O'):
            with st.spinner('Loading and classifying…'):
                df, info, rep = load_and_analyze(last['files'], current_rules())
            if df is None:
                # (report, files kept) as Load data stores it: no data is loaded on this path.
                st.session_state['ld_failed_report'] = (rep, False)
                if page is not None:
                    st.switch_page(page)
                st.error('The last files could not be analyzed: ' + md('; '.join(rep.problems())))
                st.stop()
            set_data(df, info, rep, last['files'])
            restore_last_view()
            st.rerun()
        st.stop()
    return df


FILTER_FIELDS, TAG_FILTER = L.FILTER_FIELDS, L.TAG_FILTER


def reset_filters() -> None:
    for col, _ in FILTER_FIELDS + [TAG_FILTER]:
        st.session_state.pop(f'f_{col}', None)
        st.session_state.pop(f'w_{col}', None)
    st.session_state.pop('window_input', None)
    df = data()
    if df is not None:
        st.session_state['window'] = default_window(df)


def no_match(what: str = 'tickets', note: str = '', use_window: bool = True) -> None:
    """Say which filters left nothing to show, and offer the reset, instead of a bare warning."""
    win = st.session_state.get('window') if use_window else None
    parts = active_filters() + ([f'Window: {win[0]} to {win[1]}'] if win else [])
    st.warning(f'No {what} match the current filters. {note}'.strip() + '\n\n' + '\n'.join(f'- {md(p)}' for p in parts))
    st.button('Reset filters', on_click=reset_filters, key='no_match_reset')


def restore_filters(prev: dict[str, list]) -> list[str]:
    """Set the filters in prev ({column: values}) again, with the values the loaded data has; returns the others."""
    df = data()
    missing = []
    for col, values in prev.items():
        opts = tags_in(df) if col == TAG_FILTER[0] else set(df[col].unique())
        st.session_state[f'f_{col}'] = [v for v in values if v in opts]
        missing += [str(v) for v in values if v not in opts]
    return missing


def filter_values() -> dict[str, list]:
    """The sidebar filters that are set, as {column: values}."""
    return {col: list(st.session_state[f'f_{col}']) for col, _ in FILTER_FIELDS + [TAG_FILTER]
            if st.session_state.get(f'f_{col}')}


def active_filters() -> list[str]:
    return filter_text(filter_values())


def copy_back(copy: str, widget: str) -> None:
    """on_change for a widget whose choice lives in a copy (the second way described above VIEW_KEYS)."""
    st.session_state[copy] = st.session_state[widget]


def _filter_widget(label: str, opts: list, col: str, show=None) -> None:
    # The second way described above VIEW_KEYS: the selection lives in f_<col>. Values no longer offered (a tag
    # removed by a rules save) are dropped.
    keep = [v for v in st.session_state.get(f'f_{col}') or [] if v in opts]
    st.session_state[f'f_{col}'] = keep
    st.session_state[f'w_{col}'] = keep
    st.sidebar.multiselect(label, opts, key=f'w_{col}', on_change=copy_back, args=(f'f_{col}', f'w_{col}'),
                           format_func=show or str,
                           help='Tags record a cause, a fix or a status found in the notes.' if col == TAG_FILTER[0]
                           else None)


# Quick window lengths; each ends on the last day of data, as the window kept between sessions does.
WINDOWS = {'30': 'Last 30 days', '90': 'Last 90 days', '180': 'Last 180 days', '365': 'Last 365 days',
           'month': 'Last full calendar month', 'all': 'All loaded data', 'custom': 'Custom dates'}


def window_preset(df: pd.DataFrame, win) -> str:
    """Which quick length the window is, or custom."""
    lo, hi = df['Created'].min().date(), df['Created'].max().date()
    if tuple(win) == (lo, hi):
        return 'all'
    if tuple(win) == M.last_full_month(lo, hi):
        return 'month'
    return next((k for k in ('30', '90', '180', '365')
                 if tuple(win) == (max(lo, hi - dt.timedelta(days=int(k) - 1)), hi)), 'custom')


def _set_preset(df: pd.DataFrame) -> None:
    pick = st.session_state['window_pick']
    if pick.isdigit():
        set_window_days(df, int(pick))
    elif pick in ('month', 'all'):
        set_window_preset(df, pick)


def sidebar_filters(df: pd.DataFrame) -> None:
    st.sidebar.markdown('### Filters')
    lo, hi = df['Created'].min().date(), df['Created'].max().date()
    win = st.session_state.get('window', (lo, hi))
    slot = st.sidebar.container()
    # Set through its state, not value=: a keyed date box keeps showing its old dates when only value= changes,
    # so a window set elsewhere (a quick length, Reset filters) would read wrong. Code that sets the window drops
    # the box's state, and it is refilled here.
    if 'window_input' not in st.session_state:
        st.session_state['window_input'] = win
    picked = st.sidebar.date_input('Analysis window', min_value=lo, max_value=hi, key='window_input')
    if isinstance(picked, (tuple, list)) and len(picked) == 2:
        st.session_state['window'] = tuple(picked)
    # Set from the window on every run (the second way above VIEW_KEYS), after the dates below are read, so dates
    # picked there show as custom at once.
    pick = st.session_state['window_pick'] = window_preset(df, st.session_state.get('window', (lo, hi)))
    # Custom dates is what the box reads when dates are picked below, not a choice: picked, it changed nothing and
    # the box went back to the length the dates still had. The last full month is left out when there is none.
    shown = [k for k in WINDOWS if (k != 'custom' or pick == 'custom')
             and (k != 'month' or M.last_full_month(lo, hi) is not None)]
    slot.selectbox('Window', shown, format_func=WINDOWS.get, key='window_pick', on_change=_set_preset,
                   args=(df,), help='Each number of days ends on the last day of the loaded data; Last full '
                                    'calendar month is the last month the data covers from its first day to its '
                                    'last. To set other dates, pick them below.')
    for col, label in FILTER_FIELDS:
        _filter_widget(label, sorted(df[col].unique().tolist()), col,
                       show=(lambda v: L.PLATFORMS.get(v, v)) if col == 'platform' else None)
    _filter_widget(TAG_FILTER[1], sorted(tags_in(df)), TAG_FILTER[0], show=L.tag_name)
    n = len(filtered(df))
    st.sidebar.caption(f'{n:,} of {len(df):,} loaded tickets match the window and filters.')
    st.sidebar.button('Reset filters', on_click=reset_filters, disabled=not active_filters()
                      and st.session_state.get('window') == default_window(df))


def filtered(df: pd.DataFrame | None = None, use_window: bool = True) -> pd.DataFrame:
    df = require_data() if df is None else df
    out = df
    if use_window and st.session_state.get('window'):
        s, e = st.session_state['window']
        out = out[(out['Created'] >= pd.Timestamp(s)) & (out['Created'] < pd.Timestamp(e) + pd.Timedelta(days=1))]
    return apply_filters(out, filter_values())


def tags_in(df: pd.DataFrame) -> set[str]:
    return {t for ts in df['tags'] for t in ts}


ESCALATED_HELP = 'T' + M.ESCALATION_DEFINITION.removeprefix('Escalated: t') + '.'
REPEAT_HELP = M.REPEAT_DEFINITION[0].upper() + M.REPEAT_DEFINITION[1:] + '. A one-day window can still show repeats.'


EXPLORER_KEYS = ('ex_q', 'ex_regex', 'ex_theme', 'ex_sub', 'ex_basis', 'ex_tag', 'ex_low', 'ex_rule', 'ex_table')


def from_address(name: str) -> str | None:
    """A choice the page address carries (?theme=…, ?ticket=…, ?release=…), the first time a screen asks for it
    in this session: a refresh or a link sent to a colleague opens the same theme, ticket or release once the
    files are loaded, and later visits keep what was picked since."""
    seen = st.session_state.setdefault('_address_read', set())
    v = st.query_params.get(name)
    if not v or name in seen:
        return None
    seen.add(name)
    return v


def to_address(name: str, value: str | None) -> None:
    """Put a screen's main choice in the page address, or take it out."""
    st.session_state.setdefault('_address_read', set()).add(name)
    if value:
        if st.query_params.get(name) != str(value):
            st.query_params[name] = str(value)
    elif name in st.query_params:
        del st.query_params[name]


def drill(**filters) -> None:
    """Open the explorer filtered to what was clicked. Other screens are opened without a drill (see
    theme_detail.open_theme): the explorer applies any stored drill on its next visit."""
    st.session_state['drill'] = {k: v for k, v in filters.items() if v is not None}
    # Screens that preselect from a drill compare this, not the values: the same theme drilled twice is still new.
    st.session_state['drill_seq'] = st.session_state.get('drill_seq', 0) + 1
    # The explorer names the screen and links back to it, and tells a later visit that the drill still applies.
    st.session_state['drill_from'] = st.session_state.get('page')
    st.session_state['drill_fresh'] = True
    # The explorer's own filters from an earlier visit would silently narrow the drilled tickets.
    for k in EXPLORER_KEYS:
        st.session_state.pop(k, None)
        st.session_state.pop(f'{k}_value', None)
    st.switch_page(st.session_state['pages']['explorer'])


def bar_label(point: dict) -> str:
    """The category of a clicked bar. Axis labels may be wrapped for display; customdata keeps the name."""
    return point.get('customdata') or point['y']


def selected_points(event) -> list[dict]:
    try:
        return list(event.selection.points) if event and event.selection else []
    except AttributeError:
        return []


def md(text) -> str:
    """Ticket text for st.markdown: escaped, so an image link in a description never makes the browser fetch it."""
    return escape(text)


def csv_safe(v):
    """Cells a spreadsheet would run as a formula get a leading apostrophe."""
    return "'" + v if isinstance(v, str) and v[:1] in ('=', '+', '-', '@', '\t', '\r') else v


PER_DAY = L.PER_DAY


def column_config(df: pd.DataFrame, pinned: tuple = ()) -> dict:
    """Readable headers and number formats; pinned columns stay in view when a wide table scrolls sideways."""
    cfg = {}
    for c in df.columns:
        pin = True if c in pinned else None
        name = LABELS.get(c)
        if c in PERCENT:
            cfg[c] = st.column_config.NumberColumn(PERCENT[c], format='percent', pinned=pin)
        elif c == 'pct_change':
            cfg[c] = st.column_config.NumberColumn('Change %', format='%+.1f%%', pinned=pin)
        elif c in PER_DAY:
            cfg[c] = st.column_config.NumberColumn(name, format='%.2f', pinned=pin)
        elif c == 'score':
            # Whole numbers, as on the Focus cards and in the exports.
            cfg[c] = st.column_config.NumberColumn(name, format='%.0f', pinned=pin)
        elif pd.api.types.is_integer_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            # Thousands separators, as the charts and metrics print them.
            cfg[c] = st.column_config.NumberColumn(name, format='localized', pinned=pin)
        elif name or pin:
            cfg[c] = st.column_config.Column(name, pinned=pin)
    return cfg


def table(df: pd.DataFrame, pinned: tuple = (), **kw):
    """st.dataframe with readable headers and number formats; column_config in kw adds to them."""
    kw.setdefault('hide_index', True)
    kw.setdefault('width', 'stretch')
    return st.dataframe(df, column_config=column_config(df, pinned) | kw.pop('column_config', {}), **kw)


OPEN_ICON = ':material/open_in_new:'


def line_with_open(text: str, key: str, help: str, text_help: str | None = None, caption: bool = False,
                   label: str = 'Open') -> bool:
    """A sentence that states a count, with a button on its right that opens those tickets. The row does not
    wrap, so the text shrinks and wraps inside it: in a wrapping row a two-line sentence pushed the button onto a
    line of its own under it, at any text width."""
    row = st.container(horizontal=True, vertical_alignment='center', gap='small', wrap=False)
    with row:
        (st.caption if caption else st.markdown)(text, help=text_help, width='stretch')
        return st.button(label, key=key, type='tertiary', icon=OPEN_ICON, help=help)


def drill_bars(fig, key: str, field: str, **extra) -> None:
    """Bar chart whose bars open the explorer with {field: clicked bar} plus `extra`."""
    ev = st.plotly_chart(fig, on_select='rerun', selection_mode='points', key=key, width='stretch')
    pts = selected_points(ev)
    if pts:
        drill(**{field: bar_label(pts[0])}, **extra)


def drill_table(df: pd.DataFrame, key: str, field: str, column: str | None = None, row_fields: tuple = (),
                pinned: tuple = (), column_config: dict | None = None, show: dict | None = None,
                hint: str = 'Select a row to open its tickets.', **extra) -> None:
    """Table whose rows open the explorer: the keyboard route to the same drill a chart click gives.

    Selecting a row drills with {field: row[column]}, the row's own value of each name in row_fields, and `extra`.
    show maps a column to a function for its displayed values (tag names with spaces); the drill keeps the stored
    value. hint, the caption above the table, says what a row opens when "its tickets" would not.
    """
    st.caption(hint)
    shown = df.assign(**{c: df[c].map(f) for c, f in (show or {}).items()})
    ev = table(shown, pinned, on_select='rerun', selection_mode='single-row', key=key,
               column_config=column_config or {})
    rows = ev.selection.rows if ev and ev.selection else []
    if rows and rows[0] < len(df):
        row = df.iloc[rows[0]]
        v = row[column or field]
        drill(**{**{f: row[f] for f in row_fields}, field: str(v)[:10] if field == 'week' else v}, **extra)


def example_rules() -> bool:
    """Example rules produced the loaded results, and the files are not the bundled synthetic export."""
    info = st.session_state.get('info')
    if data() is None or info is None:
        return False
    return EX.applies(info.rules_version, st.session_state.get('file_hashes') or [])


def example_refused(version, hashes=None) -> bool:
    """Example rules outside Demo mode: they describe only the bundled synthetic export, and on other files the
    results would look real and describe nothing. hashes None asks about the rules alone."""
    if settings.demo_mode() or not EX.is_example(version):
        return False
    return hashes is None or EX.applies(version, hashes)


def example_refusal(version) -> str:
    return (f'**These are example rules (version {md(version)}).** They describe only the bundled synthetic '
            'export, so they run only in Demo mode (at the bottom of Load data). Choose your organization\'s '
            'rules folder instead.')


def example_banner() -> None:
    """The notice at the top of every screen; it stays until the results come from other rules."""
    if example_rules():
        st.error(f'**{EX.NOTICE}** Rules version {md(st.session_state["info"].rules_version)} ran on files that '
                 f'are not the bundled synthetic export. {EX.HOW_TO_CLEAR} Every export is marked until then.',
                 icon=':material/warning:')


def csv_export(df: pd.DataFrame, name: str) -> tuple[bytes, str]:
    """CSV bytes and file name for a download, with every cell passed through csv_safe. With example rules on
    other data both carry the notice: a first column on every row, since a CSV has no title and a comment line
    would break the programs that read it."""
    on = example_rules()
    return csv_bytes(df, on), EX.file_name(name, on)


def csv_bytes(df: pd.DataFrame, notice: bool) -> bytes:
    """csv_export's bytes. Reads no session state, so a download can build them when it is clicked."""
    df = df.map(csv_safe)
    if notice:
        df.insert(0, EX.CSV_COLUMN, EX.MARK)
    # With a byte order mark Excel opens the file as UTF-8; without one it reads curly quotes and accented names
    # from ServiceNow text in the system code page.
    return df.to_csv(index=False).encode('utf-8-sig')


def _pct_above(share: float, limit: float) -> str:
    """share as a percent with enough decimals to read as more than limit (3.04% against 3%, not 3.0%)."""
    for d in (1, 2, 3):
        if round(share * 100, d) > limit * 100:
            break
    return f'{share * 100:.{d}f}%'


def unclassified_warning() -> None:
    """Say so when more Mac tickets are unclassified than rules written for this data would leave.

    Measured on every loaded Mac ticket, not the window or filters: whether the rules fit is a property of the
    data, and a one-day window with one unclassified ticket would otherwise say they do not.
    """
    df = data()
    rules = current_rules()
    theme = rules.themes['unclassified_theme']
    n, share = M.unclassified(df, theme)
    limit = rules.unclassified_warning_share
    if share <= limit:
        return
    st.warning(f'**{_pct_above(share, limit)} of all loaded Mac tickets ({n:,}) are unclassified**, above the '
               f'{limit * 100:g}% these rules expect (unclassified_warning_share in themes.yaml, on Rule tuning under '
               'Raw YAML). The rules may not fit this data: counts for every theme are then too low. Check that the '
               'rules folder on Load data is the one for this data, or read the unclassified tickets and add keyword '
               'rules for them on Rule tuning.')
    if st.button('Open unclassified tickets', key='unclassified_open'):
        # The same tickets the count names: the explorer starts from all loaded data for this drill.
        drill(theme=theme, platform='macOS', all_loaded=True)
