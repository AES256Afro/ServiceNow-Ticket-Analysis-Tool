"""Remove template text (checklists, markers, knowledge-article titles) from the text fields
template_cleaning.applies_to names."""
from __future__ import annotations

import re
from collections import Counter

import pandas as pd


def find_template_lines(df: pd.DataFrame, tc: dict) -> set[str]:
    """Lines seen in at least min_repeat_tickets tickets and at least min_length long.

    A ticket counts once per line, even when the line repeats inside it or appears
    in more than one cleaned field.
    """
    seen: Counter = Counter()
    cols = [c for c in tc['applies_to'] if c in df.columns]
    for values in zip(*(df[c] for c in cols)):
        lines = set()
        for v in values:
            lines.update(ln.strip() for ln in str(v or '').splitlines() if ln.strip())
        seen.update(lines)
    return {ln for ln, n in seen.items() if n >= tc['min_repeat_tickets'] and len(ln) >= tc['min_length']}


class Cleaner:
    def __init__(self, template_lines: set[str], tc: dict):
        self.template_lines = template_lines
        pats = tc.get('always_drop_patterns') or []
        # Compiled one by one: joined into one regex, an inline (?i) is an error past the start, and a
        # backreference or group name would point into another pattern.
        self.drop = [re.compile(p) for p in pats]
        self.lines_removed = 0

    def __call__(self, text: str) -> str:
        kept = []
        for ln in str(text or '').splitlines():
            s = ln.strip()
            if not s:
                continue
            if s in self.template_lines or any(p.search(ln) for p in self.drop):
                self.lines_removed += 1
                continue
            kept.append(ln)
        return '\n'.join(kept)
