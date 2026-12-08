"""Escaping export text for Markdown, shared by the app screens and the methodology note."""
from __future__ import annotations

import re

# Everything Markdown treats as syntax: for one-line text shown in the app, where a stray * or _
# from a ticket would otherwise change the formatting around it.
_ALL = re.compile(r'([\\`*_{}\[\]()#+\-.!|<>~$])')
# Only what builds a link, image, HTML or code span: for the .md note, where file names should
# stay readable as plain text.
_LINKS = re.compile(r'([\\`\[\]()!<>])')


def escape(text, links_only: bool = False) -> str:
    """Ticket or export text made inert: an image link in it never makes the viewer fetch it."""
    return (_LINKS if links_only else _ALL).sub(r'\\\1', str(text))
