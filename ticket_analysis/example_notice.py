"""Example rules on data they were not written for: the notice on every screen and every export.

A snapshot made from a real export while the shipped example rules were active looked like a real result: the
ticket total was right and the ranking plausible, but every theme count was wrong. The rules version in small
type was the only sign. So whenever the active rules version starts with "example-" and the loaded files are
anything other than the bundled synthetic export, the app says so on every screen, every export is stamped, and
the export commands refuse to run without --allow-example-rules.
"""
from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from . import PROJECT_DIR

EXAMPLE_PREFIX = 'example-'
NOTICE = 'Example rules are active. These results do not describe real data.'
# Short form for titles, sheet cells and file names.
MARK = 'EXAMPLE RULES: NOT REAL RESULTS'
FILE_PREFIX = 'EXAMPLE_RULES_'
CSV_COLUMN = 'example_rules_notice'
# The snapshot's banner and the first row of every workbook sheet.
BANNER = f'{MARK}. {NOTICE}'
HOW_TO_CLEAR = (f'Load your organization\'s rules, saved under a version that does not start with "{EXAMPLE_PREFIX}", '
                'and the notice goes away.')
BUNDLED_EXPORT = PROJECT_DIR / 'synthetic_data' / 'synthetic_export.xlsx'


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


# mtime_ns and size are only part of the cache key: a file replaced in place is hashed again.
@lru_cache(maxsize=4)
def _hash_at(path: str, mtime_ns: int, size: int) -> str:
    return file_hash(path)


def bundled_hash() -> str | None:
    """Hash of the bundled synthetic export, or None when this copy of the project ships without it."""
    try:
        info = BUNDLED_EXPORT.stat()
    except OSError:
        return None
    return _hash_at(str(BUNDLED_EXPORT), info.st_mtime_ns, info.st_size)


def is_example(version) -> bool:
    return str(version).lower().startswith(EXAMPLE_PREFIX)


def applies(version, hashes: Iterable[str]) -> bool:
    """True when example rules ran on anything but the bundled synthetic export.

    hashes are the sha256 of every loaded file. No hashes means the files are unknown, which counts as not the
    bundled export: the notice is cheap, and a real result passed off under example rules is not.
    """
    if not is_example(version):
        return False
    bundled = bundled_hash()
    hashes = list(hashes)
    return not (bundled and hashes and all(h == bundled for h in hashes))


def file_name(name: str, on: bool) -> str:
    return f'{FILE_PREFIX}{name}' if on else name


def title(text: str, on: bool) -> str:
    """A document or file title, led by the mark when the notice applies."""
    return f'{MARK}: {text}' if on else text


def markdown_notice(on: bool) -> str:
    """The block under a Markdown document's title when the notice applies."""
    return f'\n> **{NOTICE}** {HOW_TO_CLEAR}\n' if on else ''
