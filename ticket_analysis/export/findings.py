"""Findings report: the top Mac problems with evidence, proposed actions and settings of our own to check.

Markdown, aggregates only. It holds the same Focus list as the app, laid out to hand to someone who decides what
gets fixed: each proposal carries the security requirement it must keep and the guidance behind it.
"""
from __future__ import annotations

from .. import example_notice as EX
from ..mdtext import escape
from ..pipeline import focus as F
from .common import ExportContext
from .static_html import checked, with_placeholders


# What the privacy error calls this document.
WHAT = 'findings report'


def _md(text) -> str:
    return escape(text, links_only=True)


def _pct(x: float) -> str:
    return f'{x:.0%}'


def _suggestions(items: list[dict], numbered: bool) -> str:
    out = []
    for i, s in enumerate(items, 1):
        src = f'**{_md(s["source"])}.** ' if s['source'] else ''
        out.append(f'{f"{i}." if numbered else "-"} {src}{_md(s["text"])}')
        if s['keeps']:
            out.append(f'    - Must keep: {_md(s["keeps"])}')
        if s['guidance']:
            out.append(f'    - Reference: {_md("; ".join(s["guidance"]))}')
    return '\n'.join(out)


def _item(r: dict, example_rules: bool = False) -> str:
    actions, checks = F.split(r['suggestions'])
    parts = [f'## {r["rank"]}. {_md(F.item(r))}']
    if example_rules:
        # Items get copied into slides one at a time, so each carries the notice.
        parts.append(f'> **{EX.NOTICE}**')
    if r['subtheme']:
        parts.append(f'Theme: {_md(r["theme"])}')
    parts.append(f'Evidence: {_md(r["why"])}.')
    if r['drivers']:
        parts.append(f'Largest sub-themes: {_md(F.drivers_text(r["drivers"]))}.')
    if actions:
        parts.append('### Proposed actions\n' + _suggestions(actions, numbered=True))
    if checks:
        parts.append('### Our own setup to check\n' + _suggestions(checks, numbered=False))
    if not r['suggestions']:
        parts.append(f'{F.NO_PLAY} Read its tickets before proposing a change.')
    return '\n\n'.join(parts)


def findings_report(ctx: ExportContext) -> str:
    """Raises SnapshotPrivacyError if the text holds personal data, an incident number or an asset ID."""
    m, real = with_placeholders(ctx.methodology(), _md)
    f = ctx.focus()
    rows = f.to_dict('records')
    level = m['focus_level']
    mac = len(ctx.mac)
    other = len(ctx.df) - mac
    top = f'the top {len(rows)} {level}' if len(rows) != 1 else f'the top {level[:-1]}'
    head = f"""# {EX.title(f'Mac helpdesk tickets: {top} to address', ctx.example_rules)}
{EX.markdown_notice(ctx.example_rules)}
- Data window: {m['data_window']} ({(ctx.end - ctx.start).days + 1} days)
- Tickets: {mac:,} Mac tickets in the window; its {other:,} mobile and Windows tickets are out of scope
- Rules version: {m['rules_version']}
- Filters applied: {_md('; '.join(m['filters']))}
- Generated: {m['generated']}
"""
    if not rows:
        return checked(head + f'\nNo Mac {level} have at least {F.MIN_TICKETS} tickets in this window, so '
                       'nothing is ranked.\n', ctx.asset_ids, real, WHAT)
    table = ['| # | Item | Tickets | Share of Mac tickets | Escalated | Repeat within 30 days | '
             f'Change, last {F.RECENT_DAYS} days |',
             '|---|---|---|---|---|---|---|']
    for r in rows:
        table.append(f'| {r["rank"]} | {_md(F.item(r)).replace("|", "/")} | {r["tickets"]:,} | {_pct(r["share"])} | '
                     f'{_pct(r["escalation_rate"])} | {_pct(r["repeat_share"])} | {F.signed_pct(r["growth"])} |')
    held = f'The {level[:-1]} below holds' if len(rows) == 1 else f'The {len(rows)} {level} below hold'
    doc = f"""{head}
## Summary

{held} {_pct(float(f['share'].sum()))} of Mac tickets in the window.

{chr(10).join(table)}

Each item lists its evidence, proposed actions and settings of our own to check. An action names the security
requirement it must keep and the guidance behind it. A check is a question about our configuration or process
that may be producing the tickets. It is not a finding until someone has looked.

{(chr(10) * 2).join(_item(r, ctx.example_rules) for r in rows)}

## How this list was built

- Ranking: {m['focus_score']}
- Suggestions: {m['playbook_plays']} plays in playbook.yaml. {m['focus_plays']}
- {F.REFERENCE_NOTE}
- Classification, tags and repeat counts are described in the methodology note exported with this report.

## Before acting

- Open each item's tickets in the app and read a sample: a rule can match for the wrong reason.
- Treat every proposal as a starting point. Whoever owns the control decides whether the change is acceptable.
- This report holds aggregates only: no ticket text, incident numbers or asset IDs.
"""
    return checked(doc, ctx.asset_ids, real, WHAT)
