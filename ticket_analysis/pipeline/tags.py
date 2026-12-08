"""Root-cause and resolution tags with evidence snippets, plus low-information detection."""
from __future__ import annotations

import re

from .load import NULL_WORDS

DEFAULT_LOW_INFO = r'(?i)^\W*+(resolved|closed|fixed|done|completed?|n/?a|see (work )?notes)?\W*$'
SNIPPET_CHARS = 60
# The title sits on the same line or the next one; \s* here used to run across blank lines and
# take the next sentence of the note (names, numbers) as the title.
KB_RE = re.compile(r'Knowledge article (KB\d+):?[ \t]*(?:\r?\n[ \t]*)?([^\n]*)')


def _word_edges(text: str, a: int, b: int, lo: int, hi: int) -> tuple[int, int]:
    """Move a snippet's edges off the middle of a word. The snippet is scrubbed after cutting, and a cut
    address (john.smith@co…) no longer looks like one; a whole word does. A word longer than SNIPPET_CHARS is
    dropped from the edge instead, never past the match itself."""
    if a > 0 and not text[a - 1].isspace():
        back = max(text.rfind(c, max(0, a - SNIPPET_CHARS), a) for c in ' \t\r\n')
        a = back + 1 if back >= 0 else min(_next_space(text, a, lo), lo)
    if b < len(text) and not text[b].isspace():
        fwd = _next_space(text, b, min(len(text), b + SNIPPET_CHARS))
        if fwd < min(len(text), b + SNIPPET_CHARS) or fwd == len(text):
            b = fwd
        else:
            back = max(text.rfind(c, hi, b) for c in ' \t\r\n')
            b = back if back >= 0 else hi
    return a, b


def _next_space(text: str, start: int, stop: int) -> int:
    m = re.compile(r'\s').search(text, start, stop)
    return m.start() if m else stop


class Tagger:
    def __init__(self, tags_doc: dict):
        self.tags = [(name, re.compile(pat)) for name, pat in (tags_doc.get('tags') or {}).items()]
        self.low_info = re.compile(tags_doc.get('low_information_pattern') or DEFAULT_LOW_INFO)

    def __call__(self, text: str) -> tuple[tuple[str, ...], dict[str, str]]:
        found, evidence = [], {}
        for name, pat in self.tags:
            m = pat.search(text)
            if m:
                found.append(name)
                a, b = _word_edges(text, max(0, m.start() - SNIPPET_CHARS), min(len(text), m.end() + SNIPPET_CHARS),
                                   m.start(), m.end())
                evidence[name] = ('…' if a else '') + re.sub(r'\r?\n|\r', ' ⏎ ', text[a:b]) + ('…' if b < len(text) else '')
        return tuple(sorted(found)), evidence

    def is_low_information(self, close_notes: str) -> bool:
        note = close_notes.strip()
        # "None" or "NULL" as the whole close note says nothing, like an empty one.
        return bool(self.low_info.search('' if note.lower() in NULL_WORDS else note))


def knowledge_articles(raw_notes: str) -> tuple[tuple[str, str], ...]:
    """KB articles cited in the raw notes, as (id, title). Read before template cleaning drops them."""
    return tuple(dict.fromkeys((kb, title.strip()) for kb, title in KB_RE.findall(raw_notes or '')))
