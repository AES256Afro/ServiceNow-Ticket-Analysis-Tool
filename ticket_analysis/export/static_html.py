"""Aggregates-only, read-only HTML snapshot. Inline SVG charts, no scripts, works offline.

Uses only the standard library and pandas (and its numpy) so it still runs where Streamlit cannot be installed.
"""
from __future__ import annotations

import datetime as dt
import html
import math
import numbers
import re

import numpy as np
import pandas as pd

from .. import APP_NAME
from .. import example_notice as EX
from .. import labels as L
from ..labels import PER_DAY, PERCENT, label
from ..pipeline import actions as A
from ..pipeline import focus as F
from ..pipeline.privacy import describe, export_hits
from ..pipeline.releases import markers as release_markers
from .common import ExportContext, find_asset_ids

VERSION_TOKEN, GENERATED_TOKEN = 'RULESVERSIONTOKEN', 'GENERATEDTOKEN'
INK, MUTED, BAR, GRID, MARK = '#1f2933', '#52606d', '#2f6f9f', '#d9e2ec', '#b44d12'
# Characters of a bar label that fit the 300-pixel label column; a longer name is cut and kept whole in the tooltip.
LABEL_CHARS = 40


class SnapshotPrivacyError(RuntimeError):
    pass


def esc(v) -> str:
    # pd.NA is a missing value too (an unranked release in a nullable column); str() would print "<NA>".
    return html.escape('' if v is None or v is pd.NA or (isinstance(v, float) and v != v) else str(v))


def fmt(v) -> str:
    if isinstance(v, bool):
        return esc(v)
    if isinstance(v, numbers.Integral):
        return f'{int(v):,}'
    if isinstance(v, numbers.Real):
        if v != v:
            return ''
        if abs(v) < 0.005:
            return '0'  # would print "-0" for a tiny negative
        return f'{int(v):,}' if float(v).is_integer() else f'{v:,.2f}'.rstrip('0').rstrip('.')
    return esc(v)


# A quote cannot be escaped inside an f-string's braces before Python 3.12.
NUM_CLASS = ' class="num"'
NUM_TEXT = re.compile(r'^[+\-−]?[\d,.]+%?$')


def table(df: pd.DataFrame, caption: str = '', labelled: bool = True, cls: str = '') -> str:
    """labelled=False for a table whose columns are names from the rules (a theme per column): a theme called
    "share" must not be shown as "Share" with its counts as percentages. cls is a class for the table."""
    if df is None or df.empty:
        return f'<p class="muted">No data for {esc(caption) or "this table"}.</p>'
    # No row limit: these are aggregates, and a cut weekly table dropped the latest weeks its chart showed.
    pct_cols = [c for c in df.columns if c in PERCENT] if labelled else []
    # A header over right-aligned figures is right-aligned too, so it sits over its numbers.
    num = {c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])}
    # Figures written as text ("13%", "+19%") line up with the numbers beside them.
    text_num = {c for c in df.columns if c not in num and not pd.api.types.is_numeric_dtype(df[c])
                and (vals := [v for v in df[c] if isinstance(v, str) and v]) and all(NUM_TEXT.match(v) for v in vals)}
    num |= text_num
    head = ''.join(f'<th scope="col"{NUM_CLASS if c in num else ""}>'
                   f'{esc(label(str(c)) if labelled else str(c))}</th>' for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if c in pct_cols and isinstance(v, numbers.Real) and v == v:
                cells.append(f'<td class="num">{v:.1%}</td>')
            elif labelled and c == 'pct_change' and isinstance(v, numbers.Real) and v == v:
                cells.append(f'<td class="num">{v:+.1f}%</td>')
            elif labelled and c in PER_DAY and isinstance(v, numbers.Real) and v == v:
                cells.append(f'<td class="num">{v:,.2f}</td>')
            elif isinstance(v, (bool, np.bool_)):
                cells.append(f'<td>{"yes" if v else ""}</td>')
            elif isinstance(v, numbers.Real):
                cells.append(f'<td class="num">{fmt(v)}</td>')
            elif c in text_num:
                cells.append(f'<td class="num">{esc(v)}</td>')
            else:
                cells.append(f'<td>{esc(v)}</td>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    cap = f'<caption>{esc(caption)}</caption>' if caption else ''
    tag = f'<table class="{cls}">' if cls else '<table>'
    return f'<div class="tbl">{tag}{cap}<thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'



def hbar(labels: list[str], values: list[float], title: str, width: int = 760) -> str:
    if not values:
        return ''
    label_w, row_h, pad = 300, 26, 8
    vmax = max(values) or 1
    bar_w = width - label_w - 70
    h = row_h * len(values) + pad * 2
    parts = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{esc(title)}">',
             f'<title>{esc(title)}</title>']
    for i, (lab, v) in enumerate(zip(labels, values)):
        y = pad + i * row_h
        w = max(1.0, bar_w * v / vmax)
        short = lab if len(lab) <= LABEL_CHARS else lab[:LABEL_CHARS - 1] + '…'
        parts.append(f'<text x="{label_w - 8}" y="{y + 17}" text-anchor="end" font-size="13" fill="{INK}">'
                     f'<title>{esc(lab)}</title>{esc(short)}</text>')
        parts.append(f'<rect x="{label_w}" y="{y + 4}" width="{w:.1f}" height="{row_h - 8}" fill="{BAR}" rx="2"/>')
        parts.append(f'<text x="{label_w + w + 6:.1f}" y="{y + 17}" font-size="12" fill="{INK}">{v:,.0f}</text>')
    parts.append('</svg>')
    return ''.join(parts)


def nice_step(raw: float) -> float:
    """Smallest 1, 2, 2.5 or 5 times a power of ten that is at least raw, so the axis reads 0, 25, 50..."""
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


def line_chart(dates: list[dt.date], values: list[float], markers: list[tuple[dt.date, str]], title: str,
               width: int = 760, height: int = 260, max_step_days: int | None = None) -> str:
    if len(values) < 2:
        return ''
    # top leaves two rows of release labels clear of the top gridline.
    left, right, top, bottom = 48, 16, 40, 34
    x0, x1 = min(dates), max(dates)
    span = max((x1 - x0).days, 1)
    step = nice_step(max(values) / 4 or 1)
    vmax = step * (int(max(values) / step) + 1)

    def x_of(d):
        return left + (width - left - right) * (d - x0).days / span

    def y_of(v):
        return height - bottom - (height - top - bottom) * v / vmax

    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{esc(title)}">',
             f'<title>{esc(title)}</title>']
    for k in range(int(round(vmax / step)) + 1):
        v = step * k
        parts.append(f'<line x1="{left}" x2="{width - right}" y1="{y_of(v):.1f}" y2="{y_of(v):.1f}" stroke="{GRID}"/>')
        parts.append(f'<text x="{left - 6}" y="{y_of(v) + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{v:g}</text>')
    months = pd.date_range(x0, x1, freq='MS')
    # "Jan 2031" is about 50 px wide: past about 16 months the labels overprinted, so every k-th month is named.
    per_month = (width - left - right) * 30.44 / span
    months = months[::max(1, math.ceil(56 / per_month))]
    for m in months:
        parts.append(f'<text x="{x_of(m.date()):.1f}" y="{height - 12}" font-size="11" fill="{MUTED}" '
                     f'text-anchor="middle">{m.strftime("%b %Y")}</text>')
    for i, (d, name) in enumerate(markers):
        if x0 <= d <= x1:
            x = x_of(d)
            parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top - 6}" y2="{height - bottom}" stroke="{MARK}" '
                         f'stroke-dasharray="4 3"/>')
            # Past 60% of the width the label runs leftwards, so a long release name is not cut at the edge.
            label_text = (f'text-anchor="end">{esc(name)} &#9660;' if x > left + 0.6 * (width - left - right)
                          else f'>&#9660; {esc(name)}')
            parts.append(f'<text x="{x + (-3 if x > left + 0.6 * (width - left - right) else 3):.1f}" '
                         f'y="{top - 22 + (i % 2) * 12}" font-size="11" fill="{MARK}" {label_text}</text>')
    # Points further apart than max_step_days start a new line: a straight segment would stand in
    # for periods no loaded file covers.
    runs: list[list[tuple[float, float]]] = [[]]
    for i, (d, v) in enumerate(zip(dates, values)):
        if i and max_step_days is not None and (d - dates[i - 1]).days > max_step_days:
            runs.append([])
        runs[-1].append((x_of(d), y_of(v)))
    for run in runs:
        if len(run) == 1:
            parts.append(f'<circle cx="{run[0][0]:.1f}" cy="{run[0][1]:.1f}" r="2.5" fill="{BAR}"/>')
        else:
            pts = ' '.join(f'{x:.1f},{y:.1f}' for x, y in run)
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{BAR}" stroke-width="2"/>')
    parts.append('</svg>')
    return ''.join(parts)


CSS = f"""
:root{{color-scheme:light}}
body{{font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;color:{INK};
 margin:0;background:#f5f7fa}}
main{{max-width:1080px;margin:0 auto;padding:24px 20px 60px}}
h1{{font-size:24px;margin:0 0 4px}} h2{{font-size:19px;margin:36px 0 8px;border-bottom:1px solid {GRID};padding-bottom:4px}}
h3{{font-size:16px;margin:20px 0 6px}}
.muted{{color:{MUTED}}} .meta{{color:{MUTED};font-size:13px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:18px 0}}
.tile{{background:#fff;border:1px solid {GRID};border-radius:6px;padding:10px 12px}}
.tile b{{display:block;font-size:22px}} .tile span{{font-size:13px;color:{MUTED}}}
.card{{background:#fff;border:1px solid {GRID};border-radius:6px;padding:12px 14px;margin:10px 0}}
.tbl{{overflow-x:auto}} table{{border-collapse:collapse;font-size:13px;margin:6px 0;min-width:50%}}
caption{{text-align:left;font-weight:600;padding:4px 0}}
th,td{{border-bottom:1px solid {GRID};padding:4px 8px;text-align:left;vertical-align:top;white-space:nowrap}}
th{{background:#eef2f6}} td.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
th.num{{text-align:right}}
.matrix th{{white-space:normal;min-width:4.5em;max-width:7em;vertical-align:bottom}}
.matrix th:first-child,.matrix td:first-child{{position:sticky;left:0;background:#fff}}
.matrix th:first-child{{background:#eef2f6}}
.card{{overflow-x:auto}}
.card svg{{max-width:760px;min-width:620px;display:block;margin:0 auto}}
details summary{{cursor:pointer;color:{BAR};margin:4px 0}}
.watermark{{position:sticky;top:0;z-index:2;background:{MARK};color:#fff;font-weight:700;text-align:center;
 padding:8px 12px}}
@media print{{
 details::details-content{{content-visibility:visible;display:block}}
 .card,ol.focus>li,.tile,svg,tr{{break-inside:avoid}} h2,h3,caption{{break-after:avoid}}
 .tbl{{overflow:visible}} th,td{{white-space:normal}} table{{font-size:11px}}
 .matrix th:first-child,.matrix td:first-child{{position:static}}
 .matrix th:not(:first-child){{min-width:0;max-width:none;white-space:nowrap;writing-mode:vertical-rl;
  transform:rotate(180deg);text-align:left}}
 .card svg{{min-width:0}}
 .watermark{{position:static;background:#fff;color:{MARK};border:2px solid {MARK}}}
}}
ol.focus{{padding-left:0;list-style:none}} ol.focus>li{{background:#fff;border:1px solid {GRID};border-radius:6px;
 padding:10px 14px;margin:10px 0}} ol.focus p{{margin:2px 0}} ol.focus h3{{margin:0 0 2px;font-size:16px}}
ol.focus ul{{margin:6px 0 2px;padding-left:20px}}
a{{color:{BAR}}} :focus{{outline:3px solid {MARK};outline-offset:2px}}
"""


def _comparison(ctx: ExportContext) -> str:
    if not ctx.changes:
        return ''
    heading, lines = F.comparison_lines(ctx.focus(), ctx.changes, ctx.compare_days, ctx.compare_name)
    return f'<p><b>{esc(heading)}</b></p><ul>' + ''.join(f'<li>{esc(x)}</li>' for x in lines) + '</ul>'


def _evidence_list(lines: list[str]) -> str:
    return f'<ul class="evidence">{"".join(f"<li>{esc(x)}.</li>" for x in lines)}</ul>' if lines else ''


def _focus_item(r: dict, has_playbook: bool, more: list | None = None) -> str:
    def block(title: str, items: list[dict]) -> str:
        if not items:
            return ''
        rows = []
        for s in items:
            extra = ''.join(f'<li><b>{name}:</b> {esc(text)}</li>' for name, text in F.details(s))
            src = f'<b>{esc(s["source"])}</b> ({s["tickets"]:,} tickets). ' if s['source'] else ''
            rows.append(f'<li>{src}{esc(s["text"])}{f"<ul>{extra}</ul>" if extra else ""}</li>')
        return f'<p><b>{title}</b></p><ul>{"".join(rows)}</ul>'
    actions, checks = F.split(r['suggestions'])
    under = f'{esc(r["theme"])} · ' if r['subtheme'] else ''
    drivers = F.drivers_text(r['drivers'])
    return (f'<li><h3>{fmt(r["rank"])}. {esc(F.item(r))}</h3><p class="muted">{under}score {r["score"]:,.0f}</p>'
            f'<p>{esc(r["why"])}.</p>'
            # A list under the main line: as paragraphs with the same look the card read as one block.
            + _evidence_list(r['evidence'] if more is None else more)
            + (f'<p class="muted">{F.DRIVERS_LABEL}: {esc(drivers)}</p>' if drivers else '')
            + block('Suggested actions', actions) + block('Our own setup to check', checks)
            + ('' if r['suggestions'] or not has_playbook else f'<p class="muted">{esc(F.NO_PLAY)}</p>') + '</li>')


def build_snapshot(ctx: ExportContext) -> str:
    tables = ctx.aggregate_tables()
    meth, real = with_placeholders(ctx.methodology(), esc)
    gap_note = ('' if meth['data_gaps'] == ['none'] else
                f'<p class="meta">No loaded file covers {esc("; ".join(meth["data_gaps"]))}: those days are left '
                'out of trends and release phases.</p>')
    summary = dict(zip(tables['Summary']['measure'], tables['Summary']['value']))
    devices = ', '.join(f'{k.removeprefix("Mobile: ")} {fmt(v)}' for k, v in summary.items()
                        if k.startswith('Mobile: '))
    tiles = []
    for k, v in summary.items():
        if k.startswith('Mobile: '):
            continue
        value = f'{v:.1%}' if k.startswith('Escalated') else fmt(v)
        name = esc(k) + (f' ({esc(devices)})' if k == 'Mobile tickets' and devices else '')
        tiles.append(f'<div class="tile"><b>{value}</b><span>{name}</span></div>')
    tiles = ''.join(tiles)
    themes = tables['Themes']
    group_table = (f'<details open><summary>Theme groups</summary>{table(tables["Theme groups"])}</details>\n'
                   if 'Theme groups' in tables else '')
    weekly = tables['Weekly trend']
    full_weeks = weekly[~weekly['partial']] if 'partial' in weekly else weekly
    rel_cfg = ctx.rules.release_list
    markers = release_markers(rel_cfg)
    # line_chart needs two points; an empty card would look like a rendering failure.
    trend_chart = (line_chart(list(full_weeks['week']), full_weeks['tickets'].tolist(), markers,
                              'Mac tickets per week; dashed lines mark release dates', max_step_days=7)
                   or '<p class="muted">Fewer than two full weeks of Mac tickets in the window, so there is no chart.</p>')
    theme_chart = (hbar(themes['theme'].tolist(), themes['tickets'].tolist(), 'Mac tickets by theme')
                   or '<p class="muted">No Mac tickets in this selection.</p>')

    sub_sections = []
    for theme in themes['theme']:
        subs = tables['Sub-themes'][tables['Sub-themes']['theme'] == theme][['subtheme', 'tickets']]
        tg = tables['Tag rates'][tables['Tag rates']['theme'] == theme][['tag', 'tickets', 'rate']]
        tg = tg.assign(tag=tg['tag'].map(L.tag_name))
        sub_sections.append(f'<details><summary>{esc(theme)}</summary><div class="card">'
                            f'{table(subs, "Sub-themes")}{table(tg, "Tag rates")}</div></details>')

    focus_rows = ctx.focus().to_dict('records')
    focus_items = ''.join(_focus_item(r, bool(ctx.rules.playbook), ctx.more_evidence(r)) for r in focus_rows)
    noun = F.level_noun(ctx.focus_by, len(focus_rows))
    focus_title = f'What to work on first: top {len(focus_rows)} {noun}' if len(focus_rows) > 1 else \
        f'What to work on first: the top {noun}'
    if focus_items:
        # Written out as the findings report writes them: the table's own percent format drops the sign of a rise.
        summary_rows = pd.DataFrame([{'rank': r['rank'], 'item': F.item(r), 'score': round(r['score']),
                                      'tickets': r['tickets'], 'Share of Mac tickets': F.pct(r['share']),
                                      f'Trend, last {F.RECENT_DAYS} days': F.signed_pct(r['growth'])}
                                     for r in focus_rows])
        notes = [meth['focus_score'], 'Worked example: ' + F.score_example(focus_rows[0]), meth['focus_suggestions']]
        notes += [F.REFERENCE_NOTE] if ctx.rules.playbook else []
        groups = ''.join(f'<li>{esc(x)}</li>' for x in F.group_lines(ctx.focus(), ctx.mac, ctx.rules.theme_groups))
        focus = (table(summary_rows.rename(columns={'item': F.LEVEL_LABELS[ctx.focus_by][:-1]}), 'Ranked items')
                 + (f'<p><b>Theme groups</b></p><ul>{groups}</ul>' if groups else '')
                 + _comparison(ctx)
                 + f'<ol class="focus">{focus_items}</ol><h3>How this list was built</h3><ul class="muted">'
                 + ''.join(f'<li>{esc(n)}</li>' for n in notes) + '</ul>')
    else:
        focus = f'<p class="muted">{esc(F.nothing_ranked(ctx.focus_by))}</p>'

    # The owner names a team or a person; the snapshot is passed around more widely than the report.
    actions = (f'<h2 id="actions">Actions logged</h2>\n<p>{esc(A.coverage_note(ctx.mac, ctx.actions))}</p>\n'
               f'{table(ctx.action_table(owner=False))}<p class="muted">{esc(A.METHOD)}</p>\n'
               if ctx.actions else '')
    rel_detail = []
    bt = tables['Release by theme']
    for name in tables['Releases'].get('name', []):
        # Name last: "LAPS password: change by theme" reads to the privacy check as a disclosed password.
        rel_detail.append(f'<details><summary>Change by theme for {esc(name)}</summary>'
                          f'{table(bt[bt["release"] == name].drop(columns="release"))}</details>')

    # Sticky on screen and fixed in print, so it is on every page however the snapshot is read.
    # In print the banner sits on the first page in ink, not white on a background most printers leave out, and
    # each page's top margin repeats the short form, where it covers no text.
    page_mark = EX.MARK.replace('\\', '').replace('"', '')
    mark = (f'<div class="watermark" role="alert">{esc(EX.BANNER)}</div>'
            f'<style>@page{{@top-center{{content:"{page_mark}";color:{MARK};font:700 10px sans-serif}}}}</style>'
            if ctx.example_rules else '')
    body = f"""{mark}<main>
<h1>{esc(EX.title(f'{APP_NAME}: snapshot', ctx.example_rules))}</h1>
<p class="meta">Rules version {esc(meth['rules_version'])} · analysis window {esc(meth['data_window'])} ·
{fmt(meth['rows_in_window'])} tickets · filters: {esc('; '.join(meth['filters']))} · generated {meth['generated']} · read-only, aggregates only</p>
{gap_note}
<section class="tiles" aria-label="Key figures">{tiles}</section>

<h2 id="focus">{esc(focus_title)}</h2>
{focus}

{actions}<h2 id="themes">Mac themes</h2>
<div class="card">{theme_chart}</div>
<details><summary>Theme table</summary>{table(themes)}</details>
{group_table}
<h2 id="trend">Weekly trend (Mac) with release markers</h2>
<div class="card">{trend_chart}</div>
<p class="muted">Weeks the analysis window only partly covers are left out of the chart and marked in the table.</p>
<details><summary>Weekly data</summary>{table(weekly)}</details>

<h2 id="releases">Release impact</h2>
<p class="muted">Releases are measured on all loaded tickets, not only this report's analysis window, so a release
dated before the window still appears here with its start date. Rates are Mac tickets per business day (Monday to
Friday). The baseline is up to {esc(meth['release_baseline_days'])} business days before the rollout, skipping other
releases' rollouts and days no loaded file covers (Baseline days gives the number used). The after phase is the
{esc(meth['release_after_days'])} business days after the rollout. Excess tickets = rollout tickets minus the
baseline rate times the rollout's business days. Ranked by excess tickets.</p>
{table(tables['Releases'].rename(columns={'business_days': 'rollout_days'}))}
{''.join(rel_detail)}

<h2 id="subthemes">Sub-themes and tags by theme</h2>
{''.join(sub_sections)}

<h2 id="mobile">Mobile</h2>
{table(tables['Mobile themes'], 'Mobile tickets by mobile theme and device')}

<h2 id="repeats">Repeat devices</h2>
{table(tables['Tickets per asset'], 'Tickets per Mac asset')}
<h3>Which theme follows which within 30 days</h3>
<p class="muted">Rows: theme of a ticket. Columns: theme of the same asset's next ticket within 30 days.</p>
{table(tables['Follow-up 30d'], labelled=False, cls='matrix')}

<h2 id="method">Methodology</h2>
<div class="card">
<p>Rules version {esc(meth['rules_version'])}; source files: {esc(', '.join(meth['source_files']))};
{fmt(meth['rows_loaded'])} tickets loaded; lines matching a template in {esc(meth['cleaned_fields'])} were removed
before tagging ({fmt(meth['template_lines'])} template lines found).
Repeats (30 days before): {esc(meth['repeat_30d'])}.</p>
{table(tables['Classification basis'].rename(columns=L.BASIS), 'How tickets were matched to each theme')}
<p class="muted">Category 3 value: a specific value listed in themes.yaml. Keyword in short description, Keyword in
description or close notes: a keyword rule matched there. No rule matched: the ticket is unclassified.</p>
{table(tables['KB articles'], 'Knowledge articles cited (Mac)')}
</div>
</main>"""
    doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>{esc(EX.title(f"{APP_NAME} snapshot", ctx.example_rules))} ({esc(meth["rules_version"])})</title>'
           f'<style>{CSS}</style></head><body>{body}</body></html>')
    return checked(doc, ctx.asset_ids, real)


def with_placeholders(meth: dict, quote) -> tuple[dict, dict]:
    """meth with placeholders for the rules version and timestamp, and their real values passed through quote.

    Both are identifiers that can look like phone numbers. A document is checked with the placeholders in their
    place and the values go in afterwards (checked), so the check never has to skip matching text elsewhere.
    """
    real = {VERSION_TOKEN: quote(meth['rules_version']),
            GENERATED_TOKEN: quote(str(meth['generated']).replace('T', ' ')[:16])}
    return {**meth, 'rules_version': VERSION_TOKEN, 'generated': GENERATED_TOKEN}, real


def checked(doc: str, asset_ids, real: dict, what: str = 'snapshot', markup: str = 'html') -> str:
    """doc after check_snapshot, with the real values from with_placeholders put back."""
    check_snapshot(doc, asset_ids, what, markup)
    for token, value in real.items():
        doc = doc.replace(token, value)
    return doc


def check_snapshot(doc: str, asset_ids=(), what: str = 'snapshot', markup: str = 'html') -> None:
    """Refuse to produce a document (what: the name the error gives it) that contains PII, incident numbers or
    asset IDs. markup is 'html' or 'md'.

    privacy.ASSET_ID knows one format in upper case; asset_ids, the IDs actually loaded, catch any other format or case.
    IDs without both a letter and a digit are left to the pattern, as they could equal an ordinary word or year.
    """
    # What a reader sees: an escape splits a pattern ("&quot;password&quot;: ...", "CORP\\svc_jamf") that the
    # rendered page shows whole. The escaped text itself only adds false hits ("won&#x27;t" looks like a credential).
    shown = html.unescape(doc) if markup == 'html' else re.sub(r'\\(.)', r'\1', doc)
    found = export_hits(shown)
    loaded = list(dict.fromkeys(found.get('asset_id', []) + find_asset_ids(shown, asset_ids)))[:5]
    if loaded:
        found['asset_id'] = loaded
    if found:
        # The document holds no ticket text, so the hit is in text it repeats; the message says where to look.
        raise SnapshotPrivacyError(
            f'{what} blocked: {describe(found, fixes=False)}. The {what} repeats the names of themes, sub-themes, '
            'tags, releases and plays from the rules, play text, filter values, file names and site, group and '
            'model names: change the one that holds it (rules in Rule tuning) or remove the filter, then build '
            'again.')
