"""Where the rules give no specific answer: Mac tickets no rule placed (the unclassified theme) and tickets left in
their theme's catch-all sub-theme. The phrases those tickets' short descriptions share are offered as starting
points for a keyword rule or a sub-theme."""
from __future__ import annotations

import re
from collections import defaultdict

import pandas as pd

from .classify import BASIS_CATEGORY, BASIS_LONG, BASIS_SHORT
from .privacy import scrub
from .subthemes import UNSPECIFIED

MIN_TICKETS = 5
TOP = 15
MAX_WORDS = 3
# Phrases counted by their rule pattern, most frequent first: enough that the pruning below still leaves TOP.
CANDIDATES = 80
# A phrase may hold these but not start or end with one: "unable to log" names something, "to log in" repeats it.
STOP = frozenset(
    'a about after again all also am an and any are as at be been before but by can cannot could did do does for '
    'from get gets got had has have he her his how i if in into is it its just me my no not now of on or our out '
    'over please she so still than that the their them then there they this to too up us was we were what when '
    "where which while who will with would you your can't won't don't doesn't isn't".split())
# Phrase breaks: punctuation that is not part of a word, a full stop that ends a sentence, and the placeholders
# scrub puts in for personal data. A phrase that ran across one would not match the text as written.
_BREAK = re.compile(r"\[[A-Z_]+\]|[^\w\s'+.-]|_|\.(?![a-z0-9])", re.IGNORECASE)
_WORD = re.compile(r"[a-z0-9][a-z0-9'+.-]*[a-z0-9+]|[a-z0-9]")
_LETTER = re.compile(r'[a-z]')


def catch_all(subthemes: dict) -> dict[str, str]:
    """Per theme with sub-theme rules, the sub-theme its tickets end in when no specific rule matches: the first
    rule whose pattern matches any text ('.*' does), else Unspecified. A theme without rules is all Unspecified."""
    out = {}
    for theme, rules in (subthemes.get('subthemes') or {}).items():
        out[theme] = next((s['name'] for s in rules or [] if re.compile(s['pattern']).search('') is not None),
                          UNSPECIFIED)
    return out


def table(df: pd.DataFrame, unclassified: str, catch: dict[str, str]) -> pd.DataFrame:
    """Per theme of the Mac tickets: tickets, how many their Category 3 value placed and how many a keyword rule
    placed, and how many are in its catch-all sub-theme. Most in the catch-all first."""
    mac = df[df['platform'] == 'macOS']
    rows = []
    for theme, g in mac.groupby('theme', sort=False):
        if theme == unclassified:
            continue
        name = catch.get(theme, UNSPECIFIED)
        rows.append({'theme': theme, 'tickets': len(g),
                     'by_category': int((g['theme_basis'] == BASIS_CATEGORY).sum()),
                     'by_keyword': int(g['theme_basis'].isin([BASIS_SHORT, BASIS_LONG]).sum()),
                     'catch_all': name, 'in_catch_all': int((g['subtheme'] == name).sum())})
    cols = ['theme', 'tickets', 'by_category', 'by_keyword', 'catch_all', 'in_catch_all']
    return (pd.DataFrame(rows, columns=cols)
            .sort_values(['in_catch_all', 'tickets', 'theme'], ascending=[False, False, True], ignore_index=True))


def gap(df: pd.DataFrame, theme: str, unclassified: str, catch: dict[str, str]) -> pd.Index:
    """Row labels of the Mac tickets of one gap: those of the unclassified theme, or those of theme in its
    catch-all sub-theme."""
    mac = df[(df['platform'] == 'macOS') & (df['theme'] == theme)]
    if theme != unclassified:
        mac = mac[mac['subtheme'] == catch.get(theme, UNSPECIFIED)]
    return mac.index


def phrase_pattern(phrase: str) -> str:
    """A rule pattern for phrase, written as the shipped rules write theirs: case-insensitive, whole words."""
    # Of the characters a phrase can hold, only . and + mean something in a pattern.
    body = re.sub(r'([.+])', r'\\\1', phrase)
    return rf'(?i)\b{body}' + (r'\b' if phrase[-1].isalnum() else r'(?!\w)')


def _grams(text: str):
    for part in _BREAK.split(scrub(text)):
        words = _WORD.findall(part.lower())
        for n in range(1, MAX_WORDS + 1):
            for j in range(len(words) - n + 1):
                g = words[j:j + n]
                if g[0] in STOP or g[-1] in STOP or not (_LETTER.search(g[0]) and _LETTER.search(g[-1])):
                    continue
                yield ' '.join(g)


def _join_overlaps(found: dict, strings: list) -> None:
    """Join two phrases that match the same texts and overlap word for word ("dock not detecting" and "not
    detecting monitors") into the longer phrase, when it still matches those texts: three words at most would
    otherwise split one repeated sentence into several rows of the same count."""
    while True:
        sets = {p: frozenset(rows) for p, (_, rows) in found.items()}
        joined = None
        for a in found:
            for b in found:
                if a == b or sets[a] != sets[b]:
                    continue
                wa, wb = a.split(), b.split()
                k = next((k for k in range(min(len(wa), len(wb)) - 1, 0, -1) if wa[-k:] == wb[:k]), 0)
                if not k:
                    continue
                m = ' '.join(wa + wb[k:])
                pat = phrase_pattern(m)
                rx = re.compile(pat)
                rows = [label for label, t in strings if rx.search(t)]
                if frozenset(rows) == sets[a]:
                    joined = (a, b, m, pat, rows)
                    break
            if joined:
                break
        if not joined:
            return
        a, b, m, pat, rows = joined
        del found[a], found[b]
        found[m] = (pat, rows)


def phrases(texts: pd.Series, min_tickets: int = MIN_TICKETS, top: int = TOP) -> list[dict]:
    """Phrases of one to three words that at least min_tickets of texts hold, as {phrase, pattern, rows}: rows are
    the labels of the texts the pattern matches, which is what a rule with it would catch among them. Words come
    from the text with personal data replaced; a phrase inside a longer one that matches nearly the same texts is
    left out."""
    seen = defaultdict(set)
    for label, text in texts.items():
        if isinstance(text, str):
            for g in set(_grams(text)):
                seen[g].add(label)
    cands = sorted((p for p, s in seen.items() if len(s) >= min_tickets),
                   key=lambda p: (-len(seen[p]), -p.count(' '), p))[:CANDIDATES]
    strings = [(label, t) for label, t in texts.items() if isinstance(t, str)]
    found = {}
    for p in cands:
        pat = phrase_pattern(p)
        rx = re.compile(pat)
        rows = [label for label, t in strings if rx.search(t)]
        if len(rows) >= min_tickets:
            found[p] = (pat, rows)
    _join_overlaps(found, strings)
    out = []
    for p, (pat, rows) in found.items():
        if any(q != p and f' {p} ' in f' {q} ' and len(r) >= 0.9 * len(rows) for q, (_, r) in found.items()):
            continue
        out.append({'phrase': p, 'pattern': pat, 'rows': rows})
    out.sort(key=lambda x: (-len(x['rows']), -x['phrase'].count(' '), x['phrase']))
    return out[:top]
