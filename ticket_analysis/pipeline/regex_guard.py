"""Rule patterns that can backtrack for minutes on one ticket.

Python's re has no time limit, and a pattern such as (a+)+$ takes time that doubles with every character of a
text it fails on, so one long work note can stop the app or the CLI. Patterns are read before they are used:
a repeated group whose body can match the same text in more than one way is refused, with the place to change.
The check reads the parsed pattern, not the text, so it costs nothing per ticket and does not depend on which
tickets are loaded.

It looks for the two shapes that give exponential time: a repeat inside a repeat that can hand characters to
each other ((a+)+, (\\w+\\s*)+, (.*,)+), and a repeat over alternatives that can match the same characters
((a|aa)+, (\\w|\\d)+). A possessive (a++) or atomic ((?>...)) inner part, or a possessive outer repeat, cannot
be re-split and is accepted. Alternatives that are fixed words, none the start of another ((a |the |them )*),
match each round one way and are accepted; the same word twice ((the |the )*) matches every round two ways and is
refused. Patterns that are only slow (quadratic) on long texts are not caught.
"""
from __future__ import annotations

import re
import string

# The parser re itself uses (Python 3.11+): the same reading of a pattern as the one that will run it. _sre and
# _casefix are the case folding it compiles (?i) literals with, so two words are told apart as re tells them apart.
import _sre
from re import _casefix
from re import _constants as C
from re import _parser as P

# Characters that stand in for every character: a set of them per pattern part says which characters it can
# match, and two parts that share one can hand it to each other.
_ALPHABET = frozenset(string.printable + ' éÉ–’')
# A bounded repeat with more than this many rounds backtracks like an unbounded one.
_MANY = 50
_REPEATS = (C.MAX_REPEAT, C.MIN_REPEAT)
_CATEGORY = {
    C.CATEGORY_DIGIT: re.compile(r'\d'), C.CATEGORY_NOT_DIGIT: re.compile(r'\D'),
    C.CATEGORY_SPACE: re.compile(r'\s'), C.CATEGORY_NOT_SPACE: re.compile(r'\S'),
    C.CATEGORY_WORD: re.compile(r'\w'), C.CATEGORY_NOT_WORD: re.compile(r'\W'),
}
HELP = ('a repeated group holds a part that can match the same characters as the group\'s next round, so a long '
        'ticket it fails on can take minutes; make the inner part possessive (a++ or \\s*+) or atomic ((?>...)), or '
        'the outer repeat possessive ((...)++)')


def backtracking_problem(pattern: str, flags: int = 0) -> str | None:
    """Why the pattern can backtrack without end, or None. The pattern must compile."""
    parsed = P.parse(pattern, flags)
    fold = bool((parsed.state.flags | flags) & re.IGNORECASE) or '(?i' in pattern
    found = _Walk(fold).visit(list(parsed))
    if found:
        return f'{found!r} in it can backtrack without end: {HELP}'
    return None


class _Walk:
    def __init__(self, fold: bool):
        self.fold = fold

    # --- what a part can match -------------------------------------------------------------------------------
    def _one(self, op, av) -> frozenset | None:
        """The characters a single-character part matches, or None when the part is not one."""
        if op is C.LITERAL:
            c = chr(av)
            return frozenset({c, c.lower(), c.upper()} if self.fold else {c})
        if op is C.NOT_LITERAL:
            return _ALPHABET - {chr(av), chr(av).lower(), chr(av).upper()}
        if op is C.ANY:
            return _ALPHABET - {'\n'}
        if op is C.IN:
            negate, got = False, set()
            for iop, iav in av:
                if iop is C.NEGATE:
                    negate = True
                elif iop is C.LITERAL:
                    got.add(chr(iav))
                elif iop is C.RANGE:
                    got |= {c for c in _ALPHABET if iav[0] <= ord(c) <= iav[1]}
                elif iop is C.CATEGORY and iav in _CATEGORY:
                    got |= {c for c in _ALPHABET if _CATEGORY[iav].match(c)}
                else:
                    got |= _ALPHABET
            if self.fold:
                got |= {c.lower() for c in got} | {c.upper() for c in got}
            return frozenset(_ALPHABET - got if negate else got & _ALPHABET)
        return None

    def chars(self, seq) -> frozenset:
        """Every character the sequence can consume."""
        out: set = set()
        for op, av in seq:
            one = self._one(op, av)
            if one is not None:
                out |= one
            elif op in _REPEATS or op is C.POSSESSIVE_REPEAT:
                out |= self.chars(av[2])
            elif op is C.SUBPATTERN:
                out |= self.chars(av[3])
            elif op is C.ATOMIC_GROUP:
                out |= self.chars(av)
            elif op is C.BRANCH:
                for alt in av[1]:
                    out |= self.chars(alt)
            elif op is C.GROUPREF or op is C.GROUPREF_EXISTS:
                out |= _ALPHABET
        return frozenset(out)

    def nullable(self, seq) -> bool:
        for op, av in seq:
            if self._one(op, av) is not None:
                return False
            if op in _REPEATS or op is C.POSSESSIVE_REPEAT:
                if av[0] > 0 and not self.nullable(av[2]):
                    return False
            elif op is C.SUBPATTERN:
                if not self.nullable(av[3]):
                    return False
            elif op is C.ATOMIC_GROUP:
                if not self.nullable(av):
                    return False
            elif op is C.BRANCH:
                if not any(self.nullable(alt) for alt in av[1]):
                    return False
        return True

    def first(self, seq) -> frozenset:
        """The characters the sequence can start with."""
        out: set = set()
        for op, av in seq:
            one = self._one(op, av)
            if one is not None:
                return frozenset(out | one)
            if op in _REPEATS or op is C.POSSESSIVE_REPEAT:
                out |= self.first(av[2])
                if av[0] > 0 and not self.nullable(av[2]):
                    return frozenset(out)
            elif op is C.SUBPATTERN or op is C.ATOMIC_GROUP:
                body = av[3] if op is C.SUBPATTERN else av
                out |= self.first(body)
                if not self.nullable(body):
                    return frozenset(out)
            elif op is C.BRANCH:
                for alt in av[1]:
                    out |= self.first(alt)
                if not any(self.nullable(alt) for alt in av[1]):
                    return frozenset(out)
            elif op is C.GROUPREF or op is C.GROUPREF_EXISTS:
                return frozenset(out | _ALPHABET)
        return frozenset(out)

    # --- the shapes ------------------------------------------------------------------------------------------
    def _ambiguous(self, body, start=None) -> bool:
        """Whether one round of the body can match a text in more than one way that the next round can take up:
        a part of varying length followed only by optional parts, sharing a character with the body's start, or
        sharing one with what follows it."""
        seq = _flat(body)
        if start is None:
            start = self.first(seq)
        for k, (op, av) in enumerate(seq):
            rest = seq[k + 1:]
            if op in _REPEATS and av[0] != av[1]:
                got = self.chars(av[2])
                if (self.nullable(rest) and got & start) or got & self.first(rest):
                    return True
                if self._ambiguous(list(av[2]) + rest, start):
                    return True
            elif op is C.BRANCH:
                words = self._words(av[1])
                if words is not None:
                    # At most one of several fixed words, none the start of another, matches at any place, so the
                    # round matches one way and a failing text gives back whole rounds: linear time.
                    if len(set(words)) < len(words):
                        return True
                    if not any(a != b and b.startswith(a) for a in words for b in words):
                        continue
                widths = {alt.getwidth() for alt in av[1]}
                got = self.chars([(op, av)])
                if len(widths) > 1 and ((self.nullable(rest) and got & start) or got & self.first(rest)):
                    return True
                plain = [self.chars(a) for a in av[1] if self._uniform(a)]
                if any(x & y for i, x in enumerate(plain) for y in plain[i + 1:]):
                    return True
                if any(self._ambiguous(list(alt) + rest, start) for alt in av[1]):
                    return True
        return False

    def _words(self, alts) -> list[str] | None:
        """The alternatives as fixed words, or None when one holds more than literal characters. A word can be
        empty: re moves a start every alternative shares out of the branch, so (?:the |the ) is "the " followed by
        a branch of two empty words."""
        if any(op is not C.LITERAL for alt in alts for op, _ in alt):
            return None
        return [''.join(self._key(av) for _, av in alt) for alt in alts]

    def _key(self, code: int) -> str:
        """The character as a (?i) literal matches it: re lowers both sides and also takes a few other letters as
        the same one (s and ſ), so The and the, or sa and ſa, are one word."""
        if not self.fold:
            return chr(code)
        lo = _sre.unicode_tolower(code)
        return chr(min((lo, *_casefix._EXTRA_CASES.get(lo, ()))))

    def _uniform(self, alt) -> bool:
        """Every part of the alternative is one character class (a, aa, \\w+), so two such alternatives that share
        a character can split one text in many ways."""
        sets = []
        for op, av in alt:
            if op in _REPEATS or op is C.POSSESSIVE_REPEAT:
                if len(av[2]) != 1:
                    return False
                op, av = av[2][0]
            one = self._one(op, av)
            if one is None:
                return False
            sets.append(one)
        return bool(sets) and all(s == sets[0] for s in sets)

    def visit(self, seq):
        """The first repeated part that can backtrack without end, as the pattern text would show it, or None."""
        for op, av in seq:
            if op in _REPEATS:
                if (av[1] == C.MAXREPEAT or av[1] > _MANY) and self._ambiguous(av[2]):
                    return _show(op, av)
                found = self.visit(av[2])
            elif op is C.POSSESSIVE_REPEAT:
                found = self.visit(av[2])
            elif op is C.SUBPATTERN:
                found = self.visit(av[3])
            elif op is C.ATOMIC_GROUP:
                found = self.visit(av)
            elif op is C.BRANCH:
                found = next((f for alt in av[1] if (f := self.visit(alt))), None)
            elif op in (C.ASSERT, C.ASSERT_NOT):
                found = self.visit(av[1])
            else:
                found = None
            if found:
                return found
        return None


def _flat(seq) -> list:
    """The sequence with its groups opened: (ab)c matches as abc does."""
    out = []
    for op, av in seq:
        if op is C.SUBPATTERN:
            out += _flat(av[3])
        else:
            out.append((op, av))
    return out


def _show(op, av) -> str:
    lo, hi = av[0], av[1]
    count = {(0, C.MAXREPEAT): '*', (1, C.MAXREPEAT): '+'}.get((lo, hi), f'{{{lo},{"" if hi == C.MAXREPEAT else hi}}}')
    return f'a repeated group ({count}{"?" if op is C.MIN_REPEAT else ""})'
