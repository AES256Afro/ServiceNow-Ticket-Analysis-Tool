"""Root-cause and resolution tags with evidence snippets, plus low-information detection."""
from __future__ import annotations

import bisect
import re

from .load import NULL_WORDS
from .privacy import pii_spans, scrub

DEFAULT_LOW_INFO = r'(?i)^\W*+(resolved|closed|fixed|done|completed?|n/?a|see (work )?notes)?\W*$'
SNIPPET_CHARS = 60
# Scrubbed around a match before cutting: more than the snippet plus the word-edge allowance on each side.
SCRUB_WINDOW = 4 * SNIPPET_CHARS
_SPACE = re.compile(r'\s')
# The title follows a colon (on that line or the next) or starts the next line. Without either, what follows
# the id is the note's own sentence ("KB0012345, then reset keychain"), not a title. \s* here used to run
# across blank lines. A lone CR counts as a line break, as it does for the cleaner.
_EOL = r'(?:\r\n|\r|\n)'
KB_RE = re.compile(rf'Knowledge article (KB\d+)\b(?:(?::[ \t]*(?:{_EOL}[ \t]*)?|[ \t]*{_EOL}[ \t]*)([^\r\n]*))?')


def _snippet(text: str, start: int, end: int, spans: list[tuple[int, int]]) -> str:
    """The match with SNIPPET_CHARS of context each side, personal data scrubbed.

    The context is scrubbed before it is cut: a label or a spaced number cut in half ("Serial Number: X" with the
    label outside, "+44 7700 900123" as "7700 900123") no longer matches the patterns. The text is scrubbed in
    three pieces (before, match, after), and no piece boundary may split a span a scrub pattern matches in the
    raw text: a URL whose query holds the tag word is scrubbed whole, and a long serial list keeps its label.
    """
    start, end = _cover(start, end, spans)
    lo_raw = _outside(max(0, start - SCRUB_WINDOW), spans)
    hi_raw = _outside(min(len(text), end + SCRUB_WINDOW), spans)
    pre, mid, post = scrub(text[lo_raw:start]), scrub(text[start:end]), scrub(text[end:hi_raw])
    t = pre + mid + post
    lo, hi = len(pre), len(pre) + len(mid)
    a, b = _word_edges(t, max(0, lo - SNIPPET_CHARS), min(len(t), hi + SNIPPET_CHARS), lo, hi)
    return (('…' if a or lo_raw else '') + re.sub(_EOL, ' ⏎ ', t[a:b])
            + ('…' if b < len(t) or hi_raw < len(text) else ''))


def _cover(a: int, b: int, spans: list[tuple[int, int]]) -> tuple[int, int]:
    """Widen [a, b) over every span it partly overlaps. spans are disjoint (pii_spans), so one widening never
    reaches into another span."""
    sa, sb = _span_around(a, spans), _span_around(b, spans)
    return (sa[0] if sa else a), (sb[1] if sb else b)


def _outside(i: int, spans: list[tuple[int, int]]) -> int:
    """Move a cut position back to the start of the span it falls inside, if any."""
    s = _span_around(i, spans)
    return s[0] if s else i


def _span_around(i: int, spans: list[tuple[int, int]]) -> tuple[int, int] | None:
    k = bisect.bisect_right(spans, (i, float('inf'))) - 1
    return spans[k] if k >= 0 and spans[k][0] < i < spans[k][1] else None


def _word_edges(text: str, a: int, b: int, lo: int, hi: int) -> tuple[int, int]:
    """Move a snippet's edges off the middle of a word. The snippet is scrubbed after cutting, and a cut
    address (john.smith@co…) no longer looks like one; a whole word does. A word longer than SNIPPET_CHARS is
    dropped from the edge instead, never past the match itself, unless the text starts or ends within reach."""
    if a > 0 and not text[a - 1].isspace():
        reach = max(0, a - SNIPPET_CHARS)
        back = _last_space(text, reach, a)
        # back is -1 when no space is in reach, so back + 1 is the start of the text when reach got there.
        if back >= 0 or reach == 0:
            a = back + 1
        else:
            a = _next_space(text, a, lo)
    if b < len(text) and not text[b].isspace():
        stop = min(len(text), b + SNIPPET_CHARS)
        fwd = _next_space(text, b, stop)
        if fwd < stop or stop == len(text):
            b = fwd
        else:
            back = _last_space(text, hi, b)
            b = back if back >= 0 else hi
    return a, b


def _next_space(text: str, start: int, stop: int) -> int:
    m = _SPACE.search(text, start, stop)
    return m.start() if m else stop


def _last_space(text: str, start: int, stop: int) -> int:
    # The same notion of space as _next_space and the isspace() edge checks, no-break space included.
    return max((m.start() for m in _SPACE.finditer(text, start, stop)), default=-1)


class Tagger:
    def __init__(self, tags_doc: dict, evidence: bool = True):
        self.tags = [(name, re.compile(pat)) for name, pat in (tags_doc.get('tags') or {}).items()]
        self.low_info = re.compile(tags_doc.get('low_information_pattern') or DEFAULT_LOW_INFO)
        # Evidence snippets cost more than the rest of the tagging (the scrub ranges of every tagged text), and
        # the app shows a handful; analyze leaves them to run.tag_evidence unless asked.
        self.with_evidence = evidence

    def __call__(self, text: str) -> tuple[tuple[str, ...], dict[str, str]]:
        found, evidence, spans = [], {}, None
        for name, pat in self.tags:
            m = pat.search(text)
            if m:
                found.append(name)
                if not self.with_evidence:
                    continue
                if spans is None:
                    spans = pii_spans(text)
                evidence[name] = _snippet(text, m.start(), m.end(), spans)
        return tuple(sorted(found)), evidence

    def evidence(self, text: str, names) -> dict[str, str]:
        """The snippets __call__ gives for the tags in names, in tags.yaml order, for text tagged earlier."""
        out, spans = {}, None
        for name, pat in self.tags:
            if name not in names:
                continue
            m = pat.search(text)
            if m:
                if spans is None:
                    spans = pii_spans(text)
                out[name] = _snippet(text, m.start(), m.end(), spans)
        return out

    def is_low_information(self, close_notes: str) -> bool:
        note = close_notes.strip()
        # "None" or "NULL" as the whole close note says nothing, like an empty one.
        return bool(self.low_info.search('' if note.lower() in NULL_WORDS else note))


def knowledge_articles(*raw_notes: str) -> tuple[tuple[str, str], ...]:
    """KB articles cited in the raw note fields, as (id, title), one per id. Read before template cleaning.

    Each field is searched on its own, so a citation on the last line of one field cannot take the first line
    of the next as its title. One entry per id, with the first non-empty title: a ticket citing an article
    twice, once without a title, is one ticket for that article in every count.
    """
    titles: dict[str, str] = {}
    for notes in raw_notes:
        for kb, title in KB_RE.findall(notes or ''):
            if not titles.get(kb):
                titles[kb] = title.strip()
    return tuple(titles.items())
