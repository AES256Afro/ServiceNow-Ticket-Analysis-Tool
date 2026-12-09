"""Methodology note recorded with every export."""
from __future__ import annotations

from .. import example_notice as EX
from ..mdtext import escape
from ..pipeline.privacy import SCRUB_SUMMARY
from .common import ExportContext, field_list


def methodology_note(ctx: ExportContext) -> str:
    m = ctx.methodology()
    files = '\n'.join(f'- {escape(f, links_only=True)}' for f in m['source_files']) or '- (none recorded)'
    n_ignore = len(ctx.rules.themes.get('ignore_patterns') or [])
    ignore = (f'\n   Before the theme, sub-theme and mobile theme rules, text matching {n_ignore} ignore pattern(s) in '
              'themes.yaml (contact details such as email addresses) was removed from the short description, '
              'description and close notes; platform, device type and tags read the text with these patterns left in.'
              if n_ignore else '')
    tc = ctx.rules.themes['template_cleaning']
    mobile = ' Mobile tickets also get a mobile theme from mobile.yaml.' if ctx.rules.mobile else ''
    cleaned = m['cleaned_fields']
    close = ('Close notes are never cleaned.' if 'Close notes' not in tc['applies_to']
             else 'The low-information flag in step 5 reads the close note as written.')
    return f"""# {EX.title('Methodology', ctx.example_rules)}
{EX.markdown_notice(ctx.example_rules)}
- Rules version: {escape(m['rules_version'], links_only=True)}
- Analysis window: {m['data_window']} ({m['rows_in_window']:,} of {m['rows_loaded']:,} loaded tickets)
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
2. Theme (macOS): a specific Category 3 value listed in themes.yaml wins. Generic or blank categories
   fall through to ordered keyword rules on the short description, then on description plus close
   notes. First match wins. How each ticket matched (Category 3 value, keyword in the short description,
   keyword in the description or close notes, no rule matched) is kept per ticket and shown as Matched by,
   with the number of the keyword rule that matched.
3. Sub-theme: ordered per-theme rules on the short description plus the first 400 characters of the
   description; first match wins, and a ticket no rule matches gets Unspecified. Mobile sub-theme is the
   device type.
4. Template cleaning: in {cleaned}, lines seen in at least
   {tc['min_repeat_tickets']} tickets and at least
   {tc['min_length']} characters long, plus lines matching the
   always-drop patterns, were removed before tagging ({m['template_lines']:,} template lines found).
   {close}
5. Tags: pattern rules in tags.yaml over {field_list(ctx.rules.tag_fields)}, each cleaned as in step 4 where
   that step names it. Tickets whose close notes say nothing
   ("Resolved.") and that carry no tag are counted as having no usable close note, not guessed.
6. Release impact (macOS tickets): the rollout runs from the release date for the configured number of
   business days ({m['release_window_days']}); the baseline is the {m['release_baseline_days']} business days
   before it, skipping days inside any other rollout; the after phase is the
   {m['release_after_days']} business days that follow the rollout, skipping the same days. Rates are tickets
   per business day. Excess tickets = rollout tickets - (baseline tickets per business day × business days in
   the rollout). Release baselines use all loaded data, not only the analysis window.
7. Repeats (30 days before): {m['repeat_30d']}. All loaded data is used because a repeat describes the
   device's history. {m['escalated']}.
8. More evidence for each item, inside the analysis window. Repeat assets: {m['repeat_assets']}.
   Documentation gap: {m['documentation_gap']}. Expected tags: {escape('; '.join(m['expected_tags']), links_only=True)}.
   {m['concentration']}. {m['spot_check']}.
9. Focus (what to work on first): Mac {m['focus_level']} ranked by score. {m['focus_score']}
   {m['focus_suggestions']}
   {m['focus_compare']}

## Privacy
The workbook's text cells, and the explorer CSV unless its scrub box is cleared, are scrubbed of
{SCRUB_SUMMARY}. The HTML snapshot and the findings report hold aggregates only and are refused if any of
these or an asset ID appears in them. Classification is rules-based and runs locally; no ticket data is sent
to any service.
{EX.markdown_notice(ctx.example_rules)}"""
