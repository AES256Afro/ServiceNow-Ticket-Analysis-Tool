"""Findings report: the top Mac themes or sub-themes with evidence, suggested actions and settings to check.

Markdown, aggregates only. It holds the same Focus list as the app, laid out to hand to someone who decides what
gets fixed: each proposal carries the security requirement it must keep and the guidance behind it.
"""
from __future__ import annotations

from .. import example_notice as EX
from ..mdtext import escape
from ..pipeline import actions as A
from ..pipeline import focus as F
from .common import ExportContext
from .static_html import checked, with_placeholders


# What the privacy error calls this document.
WHAT = 'findings report'


def _md(text) -> str:
    return escape(text, links_only=True)


def _cell(text) -> str:
    return _md(' '.join(str(text).split())).replace('|', '/')


def _actions(ctx: ExportContext) -> str:
    """The action log: what was done about which item, and whether its tickets fell since."""
    if not ctx.actions:
        return ''
    t = ctx.action_table()
    rows = '\n'.join(f'| {r.id} | {_cell(r.action)} | {_cell(r.target)} | {r.status} | {_cell(r.owner)} | {r.live} | '
                     f'{_cell(r.effect)} |' for r in t.itertuples())
    cover = A.coverage_note(ctx.mac, ctx.actions)
    return f"""
## Actions logged

{cover}

| # | Action | Target | Status | Owner | Live | Effect |
|---|---|---|---|---|---|---|
{rows}

{A.METHOD}
"""


def _suggestions(items: list[dict], numbered: bool) -> str:
    out = []
    for i, s in enumerate(items, 1):
        # No bold: "**Keychain password prompts.**" reads to the privacy check as a password, "prompts.**".
        out.append(f'{f"{i}." if numbered else "-"} {_md(F.lead(s))}')
        out += [f'    - {name}: {_md(text)}' for name, text in F.details(s)]
    return '\n'.join(out)


def _item(r: dict, example_rules: bool = False, has_playbook: bool = True, more: list | None = None) -> str:
    actions, checks = F.split(r['suggestions'])
    parts = [f'## {r["rank"]}. {_md(F.item(r))}']
    if example_rules:
        # Items get copied into slides one at a time, so each carries the notice.
        parts.append(f'> **{EX.NOTICE}**')
    if r['subtheme']:
        parts.append(f'Theme: {_md(r["theme"])}')
    parts.append(f'Evidence: {_md(r["why"])}.')
    # A list under the main evidence line, as the snapshot shows it.
    lines = r['evidence'] if more is None else more
    if lines:
        parts.append('\n'.join(f'- {_md(x)}.' for x in lines))
    if r['drivers']:
        parts.append(f'{F.DRIVERS_LABEL}: {_md(F.drivers_text(r["drivers"]))}.')
    if actions:
        parts.append('### Suggested actions\n' + _suggestions(actions, numbered=True))
    if checks:
        parts.append('### Our own setup to check\n' + _suggestions(checks, numbered=False))
    if not r['suggestions'] and has_playbook:
        parts.append(f'{F.NO_PLAY} Read its tickets before proposing a change.')
    return '\n\n'.join(parts)


def findings_report(ctx: ExportContext) -> str:
    """Raises SnapshotPrivacyError if the text holds personal data, an incident number or an asset ID."""
    m, real = with_placeholders(ctx.methodology(), _md)
    f = ctx.focus()
    rows = f.to_dict('records')
    noun = F.level_noun(ctx.focus_by, len(rows))
    mac = len(ctx.mac)
    other = len(ctx.df) - mac
    if not rows:
        title = f'Mac helpdesk tickets: no {noun} ranked'
    else:
        title = f'Mac helpdesk tickets: the top {len(rows)} {noun} to address' if len(rows) > 1 else \
            f'Mac helpdesk tickets: the top {noun} to address'
    days = (ctx.end - ctx.start).days + 1
    head = f"""# {EX.title(title, ctx.example_rules)}
{EX.markdown_notice(ctx.example_rules)}
- Analysis window: {m['data_window']} ({days} day{'s' if days != 1 else ''})
- Tickets: {mac:,} Mac tickets in the window ({other:,} mobile and Windows tickets in the same window are out of scope)
- Rules version: {m['rules_version']}
- Filters applied: {_md('; '.join(m['filters']))}
- Generated: {m['generated']}
"""
    if not rows:
        return checked(head + f'\n{F.nothing_ranked(ctx.focus_by)}\n', ctx.asset_ids, real, WHAT, 'md')
    table = ['| # | Item | Score | Tickets | Share of Mac tickets | Escalated | Repeats (30 days before) | '
             f'Trend, last {F.RECENT_DAYS} days |',
             '|---|---|---|---|---|---|---|---|']
    for r in rows:
        table.append(f'| {r["rank"]} | {_md(F.item(r)).replace("|", "/")} | {r["score"]:,.0f} | {r["tickets"]:,} | '
                     f'{F.pct(r["share"])} | {F.pct(r["escalation_rate"])} | {F.pct(r["repeat_share"])} | '
                     f'{F.signed_pct(r["growth"])} |')
    held = f'The {noun} below holds' if len(rows) == 1 else f'The {len(rows)} {noun} below hold'
    groups = ''.join(f'- {_md(x)}\n' for x in F.group_lines(f, ctx.mac, ctx.rules.theme_groups))
    groups = f'\nTheme groups:\n\n{groups}' if groups else ''
    if ctx.changes:
        heading, lines = F.comparison_lines(f, ctx.changes, ctx.compare_days, ctx.compare_name)
        groups += f'\n{heading}:\n\n' + ''.join(f'- {_md(x)}\n' for x in lines)
    # No playbook, no suggestions, so nothing for the references note to qualify.
    refs = f'- {F.REFERENCE_NOTE}\n' if ctx.rules.playbook else ''
    doc = f"""{head}
## Summary

{held} {F.pct(float(f['share'].sum()))} of Mac tickets in the window.

{chr(10).join(table)}
{groups}
Each item lists its evidence, suggested actions and settings of our own to check. An action names the security
requirement it must keep and the guidance behind it. A check is a question about our configuration or process
that may be producing the tickets. It is not a finding until someone has looked.

{(chr(10) * 2).join(_item(r, ctx.example_rules, bool(ctx.rules.playbook), ctx.more_evidence(r))
                         for r in rows)}
{_actions(ctx)}
## How this list was built

- Ranking: {m['focus_score']}
- Worked example: {_md(F.score_example(rows[0]))}
- {m['focus_suggestions']}
- {m['escalated']}.
- {m['release_link']}
{refs}- Classification, tags and repeat counts are described in the methodology note sent with this report.

## Before acting

- On the Focus screen, open each item's tickets (Open N tickets on its card) and read a sample: a rule can match for the
  wrong reason.
- Treat every proposal as a starting point. Whoever owns the control decides whether the change is acceptable.
- This report holds aggregates only: no ticket text, incident numbers or asset IDs.
"""
    return checked(doc, ctx.asset_ids, real, WHAT, 'md')
