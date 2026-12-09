"""Choices kept between sessions on this machine: the rules folder, the view settings the exports depend on, a
Rule tuning draft not yet saved, the reports folder and the ranked lists of built findings reports.

Never ticket data: the file holds folder paths, filter values (site, group, model, platform and tag names),
numbers, rule file text and theme names with their counts. It lives in local/, which git ignores, and not in .cache, which "Clear cached data"
removes.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from . import DEFAULT_RULES_DIR, PROJECT_DIR

# Overridable like the cache, so tests and scripted runs leave the user's own choices alone.
SETTINGS_FILE = Path(os.environ.get('TICKET_ANALYSIS_SETTINGS') or PROJECT_DIR / 'local' / 'settings.json')


def read() -> dict:
    try:
        got = json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def update(**values) -> bool:
    """Merge values into the file. False when it cannot be written: not an error, but a caller that promised to
    keep something (next month's comparison list, a draft, a folder) says it was not kept."""
    merged = read() | values
    tmp = None
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=SETTINGS_FILE.parent, prefix='.settings.', suffix='.tmp')
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            json.dump(merged, fh, indent=2, default=str)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        if tmp:
            Path(tmp).unlink(missing_ok=True)
        return False
    return True


def not_kept(what: str) -> str:
    """The warning when update() fails."""
    return f'{what} could not be kept: {SETTINGS_FILE} cannot be written (check the folder\'s permissions).'


def folder(text) -> Path:
    """A folder as typed: quotes and spaces around it dropped (a path pasted from Finder) and ~ expanded."""
    return Path(str(text).strip().strip('"\'').strip()).expanduser()


# Where the app's Save to a folder and the CLI's `all` put a month's files until another folder is chosen; git
# ignores it.
REPORTS_DIR = PROJECT_DIR / 'reports'


def reports_dir() -> Path:
    p = read().get('reports_dir')
    return folder(p) if isinstance(p, str) and p.strip() else REPORTS_DIR


def keep_list(entry: dict | None) -> bool:
    """Add a findings report's ranked list (pipeline.focus.kept_entry) for next month's comparison. False when it
    could not be written; True when written or when there is nothing to keep (example rules on real data)."""
    if entry:
        from .pipeline.focus import keep_list as add
        return update(kept_lists=add(read().get('kept_lists'), entry))
    return True


def rules_dir() -> Path | None:
    """The rules folder last chosen in the app, while it still exists."""
    p = read().get('rules_dir')
    return Path(p) if isinstance(p, str) and Path(p).is_dir() else None


# The organization's own rules, converted onsite with convert-rules (its default --to). local/ is git-ignored, so
# the rules never reach the public repository. Overridable like the settings file.
ORG_RULES_DIR = Path(os.environ.get('TICKET_ANALYSIS_RULES') or PROJECT_DIR / 'local' / 'rules')


def org_rules_dir() -> Path | None:
    """The organization's rules folder, once rules have been converted into it."""
    return ORG_RULES_DIR if (ORG_RULES_DIR / 'themes.yaml').is_file() else None


def demo_mode() -> bool:
    """Demo mode: the bundled synthetic export and the shipped example rules are offered. Off unless turned on in
    the app (Load data, Demo mode); TICKET_ANALYSIS_DEMO=1 turns it on where no choice was saved, for the tests, the
    screenshots and the browser demo."""
    got = read().get('demo_mode')
    return got if isinstance(got, bool) else os.environ.get('TICKET_ANALYSIS_DEMO') == '1'


def default_rules_dir() -> Path:
    """The rules a run uses when none is named: the folder last chosen in the app, else the organization's rules,
    else the shipped example rules, which the tool runs only on the bundled synthetic export (example_notice)."""
    return rules_dir() or org_rules_dir() or DEFAULT_RULES_DIR
