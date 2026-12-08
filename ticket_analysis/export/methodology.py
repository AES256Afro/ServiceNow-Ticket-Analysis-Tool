"""Methodology note recorded with every export."""
from __future__ import annotations

from .. import example_notice as EX
from ..mdtext import escape
from .common import ExportContext


def _fields(names) -> str:
    """Export field names as running text: "close notes, work notes and additional comments"."""
    words = [str(n).lower() for n in names]
    return ' and '.join(filter(None, [', '.join(words[:-1]), words[-1]])) if words else 'no field'


def methodology_note(ctx: ExportContext) -> str:
    m = ctx.methodology()
    files = '\n'.join(f'- {escape(f, links_only=True)}' for f in m['source_files']) or '- (none recorded)'
    n_ignore = len(ctx.rules.themes.get('ignore_patterns') or [])
    ignore = (f'\n   Before steps 2 and 3, text matching {n_ignore} ignore pattern(s) in themes.yaml (contact details '
              'such as email addresses) was removed from the short description, description and close notes.' if n_ignore else '')
    tc = ctx.rules.themes['template_cleaning']
    mobile = ' Mobile tickets also get a mobile theme from mobile.yaml.' if ctx.rules.mobile else ''
    cleaned = _fields(tc['applies_to'])
    close = ('Close notes are never cleaned.' if 'Close notes' not in tc['applies_to']
             else 'The low-information flag in step 5 reads the close note as written.')
    return f"""# {EX.title('Methodology', ctx.example_rules)}
{EX.markdown_notice(ctx.example_rules)}
- Rules version: {escape(m['rules_version'], links_only=True)}
- Data window: {m['data_window']} ({m['rows_in_window']:,} of {m['rows_loaded']:,} loaded tickets)
- Days no loaded file covers (left out of trends and release phases): {'; '.join(m['data_gaps'])}
- Filters applied: {escape('; '.join(m['filters']), links_only=True)}
- Generated: {m['generated']}

## Source files
{files}

## How tickets were classified
1. Platform: mobile model, mobile category or the "Type of Device" description line gives mobile;
   a Windows model or category gives Windows; everything else is macOS. Mobile and Windows tickets
   get a fixed out-of-scope theme, and a macOS ticket that a category or keyword rule sends to one of those
   themes moves to that platform.{mobile}{ignore}
2. Theme (macOS): a specific Category 3 value from category_map wins. Generic or blank categories
   fall through to ordered keyword rules on the short description, then on description plus close
   notes. First match wins. The basis (category, keyword-short, keyword-long, none) is kept per ticket.
3. Sub-theme: ordered per-theme rules on the short description plus the first 400 characters of the
   description; the last rule is the fallback. Mobile sub-theme is the device type.
4. Template cleaning: in {cleaned}, lines seen in at least
   {tc['min_repeat_tickets']} tickets and at least
   {tc['min_length']} characters long, plus lines matching the
   always-drop patterns, were removed before tagging ({m['template_lines']:,} template lines found).
   {close}
5. Tags: regex rules over {_fields(ctx.rules.tag_fields)}, each cleaned as in step 4 where
   that step names it. Tickets whose close notes say nothing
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
{EX.markdown_notice(ctx.example_rules)}"""
