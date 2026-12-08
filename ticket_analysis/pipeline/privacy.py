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
# spaced ticket numbers and more record prefixes, and the network, device and account identifiers
# below. It over-redacts some plain numbers on purpose (a four-part version reads as an IP).
# Order matters: a URL query or path is cut before the email and phone patterns see its parts. The
# (?!\[...\]) guards let check_snapshot rescan scrubbed text without matching a placeholder.
# IPv4-mapped IPv6 goes first (::ffff:192.0.2.1), or the IPv6 branch would stop at the first octet.
_IPV4_MAPPED = r'(?<![\w:])(?=[0-9a-f:]*::)[0-9a-f:]*:(?:\d{1,3}\.){3}\d{1,3}(?!\w|\.\d)'
_IPV4 = r'(?<![\w.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\w|\.\d)'
# IPv6 needs "::" or eight groups, so a clock time (10:30:45) never matches; it needs a digit and cannot end
# on ":", so "Status :: Closed", "cafe::" and "12:00::" stay text.
_IPV6 = (r'(?<![\w:])(?=[0-9a-f:]*::|(?:[0-9a-f]{1,4}:){7})(?=[0-9a-f:]*\d)'
         r'[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7}(?<!:)(?![\w:])')
SCRUB_PATTERNS = {
    # A query string or fragment can carry a reset or OAuth token (#access_token=); the host and path stay,
    # they name the service. The path stops before another "://", so a cell of pasted URLs is scanned once,
    # not once per URL. The delimiter is kept, so a fragment still reads as a fragment.
    'url_query': re.compile(
        # An apostrophe inside a word (Bob's-guide) is part of the URL; one before a space or the end closes
        # a quote.
        r'(\bhttps?://(?:[^\s?#<>"\':]|:(?!//)|\'(?=\w))++)([?#])'
        r'(?!\[URL_QUERY\]'
        # a KB article number followed only by closing punctuation or the end of the URL
        r'|(?<=\?)sysparm_article=KB\d+(?=[\s"\'<>]|[).,;:!?]+(?:[\s"\'<>]|$)|$)'
        # a plain page anchor or app route (#Troubleshooting, #/route/view): no "=" or "&", so no token
        r'|(?<=#)[^\s<>"\'=&?]{0,64}(?=[\s<>"\']|$))'
        r'(?:[^\s<>"\']|\'(?=\w))+', re.IGNORECASE),
    # The folder after a home or profile root is the account name; the shared system folders are not.
    # A web page path (https://intranet/home/dashboard) is not a home folder; scrub() checks for that.
    'user_path': re.compile(r'(/Users/|/home/|\b[A-Z]:\\Users\\|\\\\[\w.$-]+\\(?:home|users)\$?\\)'
                           r'(?!\[USER_PATH\]|(?:Shared|Public|Default|All Users|Guest)(?:[/\\\s"\'<>]|$))'
                           r'(?:[^\s/\\<>"\']|\'(?=\w))+', re.IGNORECASE),
    # Upper-case NETBIOS-style domain (jsmith@CORP): no dot, so the email pattern does not see it.
    'account': re.compile(r'(?<![\w.+-])[\w.+-]+@[A-Z][A-Z0-9-]{1,14}\b(?!\.\w)'),
    # Colon form also without leading zeros, as macOS arp prints it (a4:83:e7:1:2:3).
    'mac_address': re.compile(r'(?<![\w:-])(?:[0-9a-f]{2}(?:-[0-9a-f]{2}){5}|[0-9a-f]{1,2}(?::[0-9a-f]{1,2}){5})'
                              r'(?![\w:-])', re.IGNORECASE),
    'ip': re.compile('|'.join((_IPV4_MAPPED, _IPV4, _IPV6)), re.IGNORECASE),
    # Only a labelled serial: a bare 12-character code is as likely a model or error code. Up to 40 characters
    # may sit between label and value ("Serial Number (system): ", "serial number of the device is "). The gap
    # may not cross a clause or a new sentence ("; ", ", ", ". Error"), so a code there is kept; punctuation
    # right before the value ("Serial number, C02...", "S/N. C02...") is part of the label.
    'serial': re.compile(r'((?<!\[)\b(?:serial(?:\s*(?:number|no\.?|#))?|s/n|sn(?=\s*[:#]))'
                         # the gap never crosses a placeholder, so a second scrub finds nothing new
                         r'(?:(?![;,]\s|\.\s+(?-i:[A-Z][a-z]|[A-Z]{2,}\b)|\[SERIAL\])[^\n]){0,40}?(?:[.;,:]\s*)?)'
                         r'\b(?=[A-Z]*\d)[A-Z0-9]{8,14}\b'
                         # More serials listed after one label: upper-case letters and digits mixed, not an error
                         # code (0x...) or KB number. A bare space separates only 10-12 character codes (Apple,
                         # HP), so a following model, image or error name stays.
                         r'(?:(?:\s*[,/]\s*|\s+(?:and|&)\s+)(?!0x|KB\d)(?-i:(?=[A-Z]*\d)(?=\d*[A-Z])[A-Z0-9]{8,14})\b'
                         r'|\s+(?!KB\d)(?-i:(?=[A-Z]*\d)(?=\d*[A-Z])[A-Z0-9]{10,12})\b)*',
                         re.IGNORECASE),
    # The lookbehind starts a match only at the start of a run; without it every position of a
    # long unbroken cell was tried, quadratic in its length (2.6 s on a full 32k-character cell).
    # An apostrophe may sit inside the local part (o'brien@) but never starts it, so a quoted address keeps
    # its quote. A match may start after one quote or an SQL-escaped pair ('') that opens a value, never after
    # one inside a run (x'y, x''y), which would make each such start rescan the run.
    'email': re.compile(r"(?:mailto:)?(?<![\w.+%-])(?:(?<![\w.+%'-]')|(?<=(?<![\w.+%'-])''))[\w.+%-][\w.+'%-]*(?:@|%40)[\w-]+(?:\.[\w-]+)+",
                        re.IGNORECASE),
    'ticket_number': re.compile(r'\b(?:INC|RITM|REQ|PRB|CHG|SCTASK|TASK|CTASK|PTASK)[ -]?\d{6,}\b', re.IGNORECASE),
    'phone': re.compile(r"""
        (?<![\w.-])
        (?!0{6})                                         # a run of zeros is a placeholder id, not a number
        (?!\d{1,2}[./-]\d{1,2}[./-]\d{2,4}(?![./-]?\d))  # a day-first date (not 01.23.45.67.89) is not a number
        (?:
            \+\d{1,3}\ ?(?:\(\d{1,4}\)\ ?)?(?:[ .-]?\d){6,13}            # +44 (0)7700 900123, +7 (495) 123-45-67
          | (?:00\d{1,3}|0)(?:[ .-]?\d){8,13}                          # 0044 7700 900123, 07700 900123, 01.23.45.67.89
          | (?:\d{1,3}[ .-])?(?:\(\d{2,4}\)[ .-]?|\d{2,4}[ .-])?\d{3,4}[ .-]?\d{4}   # 1-555-012-3456, 555-0123
          | \d{5}\ \d{5}                                               # 98765 43210
          | \d{10,13}                                                   # 5550123456
        )
        (?:\ ?(?:x|ext\.?)\ ?\d{1,5})?                  # extension
        (?![\w-]|:\d)                                    # stop before a time (12:30), not before "number: note"
        """, re.VERBOSE | re.IGNORECASE),
}
# Patterns whose first group is a label or prefix worth keeping (the URL, "Serial:", "/Users/").
KEEP_PREFIX = {'url_query': r'\1\2[URL_QUERY]', 'user_path': r'\1[USER_PATH]', 'serial': r'\1[SERIAL]'}
FREE_TEXT_COLUMNS = ['Short description', 'Description', 'Additional comments', 'Work notes', 'Close notes']


def scrub(text):
    """Replace personal data and ticket numbers with placeholders. Non-strings pass through."""
    if not isinstance(text, str):
        return text
    for name, pat in SCRUB_PATTERNS.items():
        repl = _user_path if name == 'user_path' else KEEP_PREFIX.get(name, f'[{name.upper()}]')
        text = pat.sub(repl, text)
    return text


def _user_path(m: re.Match) -> str:
    # /home/ or /Users/ inside an http(s) address is a page path; smb:// and plain paths stay home folders.
    # Only the 2 kB before the match are searched for the token start, so a long cell stays linear.
    before = m.string[max(0, m.start() - 2048):m.start()]
    start = max(before.rfind(c) for c in ' \t\r\n<>"\'') + 1
    if before[start:start + 8].lower().startswith(('http://', 'https://')):
        return m.group(0)
    return m.expand(KEEP_PREFIX['user_path'])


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
    # finditer, not findall: findall returns the capture group of patterns that have one, not the match.
    return {name: [m.group(0) for m in pat.finditer(text)][:5] for name, pat in patterns.items() if pat.search(text)}
