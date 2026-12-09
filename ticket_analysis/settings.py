"""Choices kept between sessions on this machine: the rules folder, the view settings the exports depend on and a
Rule tuning draft not yet saved.

Never ticket data: the file holds a folder path, filter values (site, group, model, platform and tag names),
numbers and rule file text. It lives in local/, which git ignores, and not in .cache, which "Clear cached data"
removes.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from . import PROJECT_DIR

# Overridable like the cache, so tests and scripted runs leave the user's own choices alone.
SETTINGS_FILE = Path(os.environ.get('TICKET_ANALYSIS_SETTINGS') or PROJECT_DIR / 'local' / 'settings.json')


def read() -> dict:
    try:
        got = json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def update(**values) -> None:
    """Merge values into the file. A failed write loses only the convenience, so it is not an error."""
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


def folder(text) -> Path:
    """A folder as typed: quotes and spaces around it dropped (a path pasted from Finder) and ~ expanded."""
    return Path(str(text).strip().strip('"\'').strip()).expanduser()


def rules_dir() -> Path | None:
    """The rules folder last chosen in the app, while it still exists."""
    p = read().get('rules_dir')
    return Path(p) if isinstance(p, str) and Path(p).is_dir() else None
