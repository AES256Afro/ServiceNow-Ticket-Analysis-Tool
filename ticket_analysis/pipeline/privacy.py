"""PII detection and scrubbing. Every CSV, workbook and HTML export passes through here."""
from __future__ import annotations

import re
from collections import Counter

import pandas as pd

PII_PATTERNS = {
    'email': re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'),
    'phone': re.compile(r'\(?\b\d{3}\)?[ .-]?\d{3}[ .-]\d{4}\b'),
    'ticket_number': re.compile(r'\b(?:INC|RITM|REQ|PRB|CHG)\d{7,}\b'),
}
# PII_PATTERNS are the spec's three detectors; the acceptance report counts rows with them, so they
# stay fixed. Scrubbing uses the wider set below, which also catches what real exports carry:
# international and unseparated numbers, URL-encoded or apostrophe addresses, lower-case or
# spaced ticket numbers and more record prefixes. It over-redacts some plain numbers on purpose.
SCRUB_PATTERNS = {
    'email': re.compile(r"(?:mailto:)?[\w.+'%-]+(?:@|%40)[\w-]+(?:\.[\w-]+)+", re.IGNORECASE),
    'ticket_number': re.compile(r'\b(?:INC|RITM|REQ|PRB|CHG|SCTASK|TASK|CTASK|PTASK)[ -]?\d{6,}\b', re.IGNORECASE),
    'phone': re.compile(r"""
        (?<![\w.-])
        (?!\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b)          # a day-first date is not a number to hide
        (?:
            (?:\+\d{1,3}(?:\ ?\(0\))?|00\d{1,3}|0)(?:[ .-]?\d){8,13}   # +44 (0)7700 900123, 0044 ..., 07700 900123
          | (?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)[ .-]?|\d{2,4}[ .-])?\d{3,4}[ .-]?\d{4}   # (555) 012-3456, 555-0123
          | \+?\d{10,13}                                                   # 5550123456
        )
        (?:\ ?(?:x|ext\.?)\ ?\d{1,5})?                  # extension
        (?![\w:-])
        """, re.VERBOSE | re.IGNORECASE),
}
FREE_TEXT_COLUMNS = ['Short description', 'Description', 'Additional comments', 'Work notes', 'Close notes']


def scrub(text):
    """Replace personal data and ticket numbers with placeholders. Non-strings pass through."""
    if not isinstance(text, str):
        return text
    for name, pat in SCRUB_PATTERNS.items():
        text = pat.sub(f'[{name.upper()}]', text)
    return text


def scrub_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if out[c].dtype == object or pd.api.types.is_string_dtype(out[c]):
            out[c] = out[c].map(scrub)
    return out


def pii_hits(df: pd.DataFrame, cols=None) -> Counter:
    """Rows (per column) containing each kind of PII."""
    c: Counter = Counter()
    for col in cols if cols is not None else df.columns:
        for v in df[col].dropna().astype(str):
            for name, pat in PII_PATTERNS.items():
                if pat.search(v):
                    c[name] += 1
    return c


def pii_in_text(text: str, patterns: dict = SCRUB_PATTERNS) -> dict[str, list[str]]:
    return {name: pat.findall(text)[:5] for name, pat in patterns.items() if pat.search(text)}
