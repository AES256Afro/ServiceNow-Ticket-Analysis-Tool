"""Findings report: the top Mac problems with evidence, proposed actions and settings of our own to check.

Markdown, aggregates only. It holds the same Focus list as the app, laid out to hand to someone who decides what
gets fixed: each proposal carries the security requirement it must keep and the guidance behind it.
"""
from __future__ import annotations

from .. import example_notice as EX
from ..mdtext import escape
from ..pipeline import focus as F
from .common import ExportContext
from .static_html import GENERATED_TOKEN, VERSION_TOKEN, check_snapshot


def _md(text) -> str:
    return escape(text, links_only=True)


def _pct(x) -> str:
    return '' if x is None else f'{x:.0%}'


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
        parts.append('Largest sub-themes: ' + _md(', '.join(
            f'{d["subtheme"]} {d["tickets"]} ({d["share"]:.0%})' for d in r['drivers'])) + '.')
    if actions:
        parts.append('### Proposed actions\n' + _suggestions(actions, numbered=True))
    if checks:
        parts.append('### Our own setup to check\n' + _suggestions(checks, numbered=False))
    if not r['suggestions']:
        parts.append('No play in playbook.yaml matches this item. Read its tickets before proposing a change.')
    return '\n\n'.join(parts)


def findings_report(ctx: ExportContext) -> str:
    """Raises SnapshotPrivacyError if the text holds personal data, an incident number or an asset ID."""
    m = ctx.methodology()
    # As in the snapshot: the version and timestamp can look like phone numbers, so the text is checked with
    # placeholders in their place and they go in afterwards.
    real = {VERSION_TOKEN: _md(m['rules_version']), GENERATED_TOKEN: str(m['generated']).replace('T', ' ')[:16]}
    m = {**m, 'rules_version': VERSION_TOKEN, 'generated': GENERATED_TOKEN}
    f = ctx.focus()
    rows = f.to_dict('records')
    level = m['focus_level']
    mac = len(ctx.mac)
    other = len(ctx.df) - mac
    stamp = f'{EX.MARK}: ' if ctx.example_rules else ''
    notice = f'\n> **{EX.NOTICE}** {EX.HOW_TO_CLEAR}\n' if ctx.example_rules else ''
    head = f"""# {stamp}Mac helpdesk tickets: the top {len(rows)} {level} to address
{notice}
- Data window: {m['data_window']} ({(ctx.end - ctx.start).days + 1} days)
- Tickets: {mac:,} Mac tickets ranked; {other:,} mobile and Windows tickets in the window are out of scope
- Rules version: {m['rules_version']}
- Filters applied: {_md('; '.join(m['filters']))}
- Generated: {m['generated']}
"""
    if not rows:
        return _finish(head + f'\nNo Mac {level[:-1]} has at least {F.MIN_TICKETS} tickets in this window, so '
                       'nothing is ranked.\n', ctx, real)
    table = ['| # | Item | Tickets | Share of Mac tickets | Escalated | Repeat within 30 days | Change, last 28 days |',
             '|---|---|---|---|---|---|---|']
    for r in rows:
        growth = '' if r['growth'] is None else f'{r["growth"]:+.0%}'
        table.append(f'| {r["rank"]} | {_md(F.item(r)).replace("|", "/")} | {r["tickets"]:,} | {_pct(r["share"])} | '
                     f'{_pct(r["escalation_rate"])} | {_pct(r["repeat_share"])} | {growth} |')
    doc = f"""{head}
## Summary

The {len(rows)} {level} below hold {_pct(float(f['share'].sum()))} of Mac tickets in the window.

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
    return _finish(doc, ctx, real)


def _finish(doc: str, ctx: ExportContext, real: dict) -> str:
    check_snapshot(doc, ctx.asset_ids)
    for token, value in real.items():
        doc = doc.replace(token, value)
    return doc
