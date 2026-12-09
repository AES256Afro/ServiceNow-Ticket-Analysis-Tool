"""Escaping export text for Markdown, shared by the app screens and the methodology note."""
from __future__ import annotations

import re

# Everything Markdown treats as syntax: for one-line text shown in the app, where a stray * or _
# from a ticket would otherwise change the formatting around it.
_ALL = re.compile(r'([\\`*_{}\[\]()#+\-.!|<>~$])')
# Only inline syntax (links, images, HTML, code spans, emphasis): for the .md note, where file names
# should stay readable as plain text and a name such as a_*x*_.xlsx must not turn into emphasis. Parentheses
# make a link only after "]", which is escaped, so they stay as written in the raw file.
# An underscore between letters or digits is never emphasis, so synthetic_export.xlsx stays as is.
_LINKS = re.compile(r'([\\`\[\]!<>*~]|(?<![A-Za-z0-9])_|_(?![A-Za-z0-9]))')


def escape(text, links_only: bool = False) -> str:
    """Ticket or export text made inert: an image link in it never makes the viewer fetch it."""
    return (_LINKS if links_only else _ALL).sub(r'\\\1', str(text))
