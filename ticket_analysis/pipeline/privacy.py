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
FREE_TEXT_COLUMNS = ['Short description', 'Description', 'Additional comments', 'Work notes', 'Close notes']


def scrub(text):
    """Replace personal data and ticket numbers with placeholders. Non-strings pass through."""
    if not isinstance(text, str):
        return text
    for name, pat in PII_PATTERNS.items():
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


def pii_in_text(text: str) -> dict[str, list[str]]:
    return {name: pat.findall(text)[:5] for name, pat in PII_PATTERNS.items() if pat.search(text)}
