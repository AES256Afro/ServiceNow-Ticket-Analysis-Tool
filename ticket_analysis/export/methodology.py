"""Methodology note recorded with every export."""
from __future__ import annotations

import re

from .common import ExportContext

# Only what builds a link, image, HTML or code span, so file names stay readable in the .md file.
_MD_SPECIAL = re.compile(r'([\\`\[\]()!<>])')


def _md(text) -> str:
    # Filter values and file names come from the export; in a Markdown note an image link in one
    # would make the viewer fetch it.
    return _MD_SPECIAL.sub(r'\\\1', str(text))


def methodology_note(ctx: ExportContext) -> str:
    m = ctx.methodology()
    files = '\n'.join(f'- {_md(f)}' for f in m['source_files']) or '- (none recorded)'
    return f"""# Methodology

- Rules version: {m['rules_version']}
- Data window: {m['data_window']} ({m['rows_in_window']} of {m['rows_loaded']} loaded tickets)
- Filters applied: {_md('; '.join(m['filters']))}
- Generated: {m['generated']}

## Source files
{files}

## How tickets were classified
1. Platform: mobile model, mobile category or the "Type of Device" description line gives mobile;
   a Windows model or category gives Windows; everything else is macOS. Mobile and Windows tickets
   get a fixed out-of-scope theme. Mobile tickets also get a mobile theme from mobile.yaml.
2. Theme (macOS): a specific Category 3 value from category_map wins. Generic or blank categories
   fall through to ordered keyword rules on the short description, then on description plus close
   notes. First match wins. The basis (category, keyword-short, keyword-long, none) is kept per ticket.
3. Sub-theme: ordered per-theme rules on the short description plus the first 400 characters of the
   description; the last rule is the fallback. Mobile sub-theme is the device type.
4. Template cleaning: in work notes and additional comments, lines seen in at least
   {ctx.rules.themes['template_cleaning']['min_repeat_tickets']} tickets and at least
   {ctx.rules.themes['template_cleaning']['min_length']} characters long, plus lines matching the
   always-drop patterns, were removed before tagging ({m['template_lines']} template lines found).
   Close notes are never cleaned.
5. Tags: regex rules over close notes plus cleaned notes. Tickets whose close notes say nothing
   ("Resolved.") and that carry no tag are counted as low-information, not guessed.
6. Release impact (macOS tickets): rollout window from the release date for the configured number of
   business days ({m['release_window_days']}); baseline is the {m['release_baseline_days']} business days
   before it, skipping days inside any other release window. Excess = window tickets minus baseline per
   day times window days. Release baselines use all loaded data, not only the analysis window.

## Privacy
All exports pass through a scrub of email addresses, phone numbers and ticket numbers. The HTML
snapshot holds aggregates only: no ticket text, incident numbers or asset IDs. Classification is
rules-based and runs locally; no ticket data is sent to any service.
"""
