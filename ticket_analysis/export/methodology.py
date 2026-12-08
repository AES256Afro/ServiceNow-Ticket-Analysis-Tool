"""Methodology note recorded with every export."""
from __future__ import annotations

from .. import example_notice as EX
from ..mdtext import escape
from .common import ExportContext


def methodology_note(ctx: ExportContext) -> str:
    m = ctx.methodology()
    files = '\n'.join(f'- {escape(f, links_only=True)}' for f in m['source_files']) or '- (none recorded)'
    n_ignore = len(ctx.rules.themes.get('ignore_patterns') or [])
    ignore = (f'\n   Before steps 2 and 3, text matching {n_ignore} ignore pattern(s) in themes.yaml (contact details '
              'such as email addresses) was removed from the short description, description and close notes.' if n_ignore else '')
    stamp = f' ({EX.MARK})' if ctx.example_rules else ''
    notice = f'\n> **{EX.NOTICE}** {EX.HOW_TO_CLEAR}\n' if ctx.example_rules else ''
    return f"""# Methodology{stamp}
{notice}
- Rules version: {m['rules_version']}
- Data window: {m['data_window']} ({m['rows_in_window']} of {m['rows_loaded']} loaded tickets)
- Days no loaded file covers (left out of trends and release phases): {'; '.join(m['data_gaps'])}
- Filters applied: {escape('; '.join(m['filters']), links_only=True)}
- Generated: {m['generated']}

## Source files
{files}

## How tickets were classified
1. Platform: mobile model, mobile category or the "Type of Device" description line gives mobile;
   a Windows model or category gives Windows; everything else is macOS. Mobile and Windows tickets
   get a fixed out-of-scope theme. Mobile tickets also get a mobile theme from mobile.yaml.{ignore}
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
   before it, skipping days inside any other release window; the after phase is the
   {m['release_after_days']} business days that follow the window, skipping the same days. Excess = window tickets minus baseline per
   day times window days. Release baselines use all loaded data, not only the analysis window.
7. Repeat share (repeat_share, "Repeat 30d"): {m['repeat_30d']}. All loaded data is used because
   a repeat describes the device's history.
8. Focus (the problems to work on first): Mac {m['focus_level']} ranked by score. {m['focus_score']}
   Suggestions come from the {m['playbook_plays']} plays in playbook.yaml. {m['focus_plays']}

## Privacy
All exports pass through a scrub of email addresses, accounts, phone numbers, ticket numbers, IP and MAC
addresses, URL log-ins, queries and tokens, passwords, serial numbers and home-folder user names. The HTML
snapshot holds aggregates only: no ticket text, incident numbers or asset IDs. Classification is
rules-based and runs locally; no ticket data is sent to any service.
{notice}"""
