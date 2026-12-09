"""Plotly figures. Bars carry value labels and lines read against the y axis, so no value relies on colour or
hover alone."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# The snapshot's palette, so the app and the exported page draw the same series in the same colours.
from ..export.static_html import BAR, MARK

FALL = '#7b8794'
ZERO_LINE = '#9aa5b1'
GRID_LINE = '#e4e7eb'
FONT = dict(family='-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif', size=13)


def layout(fig, height, top: int | None = None):
    # A title needs room above the plot: at 30 px its top was clipped and the first bar label sat under it.
    t = top if top is not None else (50 if fig.layout.title.text else 30)
    fig.update_layout(height=height, margin=dict(l=10, r=30, t=t, b=10), font=FONT, plot_bgcolor='white')
    return fig


def wrap(label: str, width: int = 30) -> str:
    """Break long category names over lines; Plotly clips long axis labels in a half-width column."""
    if len(label) <= width:
        return label
    lines, cur = [], ''
    for word in label.split(' '):
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f'{cur} {word}'.strip()
    return '<br>'.join(lines + [cur])


def hbar(df: pd.DataFrame, label: str, value: str, title: str = '', text_fmt: str = '{:,.0f}',
         diverging: bool = False, show=None, unit: str = 'Tickets') -> go.Figure:
    """Horizontal bars, largest at the top. diverging=True colours rises and falls apart; the signed
    labels still carry the meaning for anyone who cannot tell the colours apart. show turns a name into the
    axis label; the click still sends the name. unit names the value in the hover, as the other charts do."""
    d = df.sort_values(value, ascending=True)
    names = d[label].astype(str)
    colors = [MARK if v > 0 else FALL for v in d[value]] if diverging else BAR
    shown = [show(n) for n in names] if show else list(names)
    fig = go.Figure(go.Bar(x=d[value], y=[wrap(n) for n in shown], orientation='h', marker_color=colors,
                           text=[text_fmt.format(v) for v in d[value]], textposition='outside', cliponaxis=False,
                           customdata=names, hovertext=shown,
                           hovertemplate=f'%{{hovertext}}<br>{unit}: %{{text}}<extra></extra>'))
    fig.update_layout(title=title)
    # Every bar carries its value, so axis numbers only add clutter (they rotate in narrow columns).
    fig.update_xaxes(showgrid=False, showticklabels=False, zeroline=True, zerolinecolor=ZERO_LINE)
    fig.update_yaxes(automargin=True)
    return layout(fig, max(220, 34 * len(d) + 60))


def _break_at_gaps(full: pd.DataFrame, x: str, y: str) -> pd.DataFrame:
    """Insert an empty point where periods are missing (no file covers them, or only partly), so a straight
    segment never stands in for weeks that were not measured. Daily series hold business days, so a weekend
    between two points is not a gap but a missing weekday is."""
    step = {'week': pd.Timedelta(days=7), 'month': pd.Timedelta(days=31)}.get(x)
    if len(full) < 2 or (step is None and x != 'day'):
        return full
    xs = pd.to_datetime(full[x])
    if step is not None:
        jump = xs.diff() > step
    else:
        after_prev = xs.shift() + pd.Timedelta(days=1)
        jump = pd.Series([pd.notna(p) and np.busday_count(p.date(), c.date()) > 0
                          for p, c in zip(after_prev, xs)], index=full.index)
    if not jump.any():
        return full
    gaps = full.loc[jump, [x]].assign(**{y: None})
    gaps[x] = pd.to_datetime(gaps[x]) - pd.Timedelta(days=1)
    return pd.concat([full[[x, y]], gaps[[x, y]]]).sort_values(x)


def trend(df: pd.DataFrame, x: str, y: str = 'tickets', markers: list[tuple[dt.date, str]] = (),
          title: str = '') -> go.Figure:
    part = df['partial'] if 'partial' in df else pd.Series(False, index=df.index)
    full = _break_at_gaps(df[~part], x, y)
    # A weekly point is the week starting that day and a monthly one the whole month; "07 Jul 2031" read as a day.
    when = {'week': 'Week of %{x|%d %b %Y}', 'month': '%{x|%B %Y}'}.get(x, '%{x|%a %d %b %Y}')
    fig = go.Figure(go.Scatter(x=full[x], y=full[y], mode='lines+markers', line_color=BAR, name='full period',
                               hovertemplate=when + '<br>Tickets: %{y:,}<extra></extra>'))
    if part.any():
        # Open markers, not just a colour, set off periods the window only partly covers.
        fig.add_trace(go.Scatter(x=df.loc[part, x], y=df.loc[part, y], mode='markers', name='partial period',
                                 marker=dict(symbol='circle-open', size=9, color=FALL),
                                 hovertemplate=when + ' (partial)<br>Tickets: %{y:,}<extra></extra>'))
        fig.update_layout(legend=dict(orientation='h', yanchor='bottom', y=-0.3, x=0))
    xs = pd.to_datetime(pd.concat([df[x], pd.Series([d for d, _ in markers], dtype='object')]))
    if len(xs):
        # A fixed range over the points and the markers: Plotly widens an automatic one to fit annotation text,
        # which squeezed the weeks into the left quarter of a narrow chart and labelled months with no data.
        lo, hi = xs.min() - pd.Timedelta(days=4), xs.max() + pd.Timedelta(days=4)
        fig.update_xaxes(range=[lo, hi])
        mid = lo + (hi - lo) / 2
    for i, (d, name) in enumerate(markers):
        ts = pd.Timestamp(d)
        fig.add_shape(type='line', x0=ts, x1=ts, y0=0, y1=1, yref='paper', line=dict(color=MARK, dash='dash'))
        # Above the plot, so a label never covers points; anchored away from the nearer edge so it is not cut.
        right = len(xs) and ts > mid
        fig.add_annotation(x=ts, y=1.02 + 0.07 * (i % 2), yref='paper', yanchor='bottom', showarrow=False,
                           text=f'{name} ▼' if right else f'▼ {name}', xanchor='right' if right else 'left',
                           hovertext=f'{name}: released {ts:%d %b %Y}', font=dict(color=MARK, size=11))
    fig.update_layout(title=title)
    fig.update_yaxes(rangemode='tozero', gridcolor=GRID_LINE)
    return layout(fig, 340, top=(80 if title else 60) if markers else None)


def _short(names) -> list[str]:
    return [c if len(c) <= 14 else c[:13] + '…' for c in map(str, names)]


def heatmap(matrix: pd.DataFrame, title: str = '') -> go.Figure:
    """Counts per cell, so no colour scale. The caption above the chart says what rows and columns are."""
    fig = px.imshow(matrix, text_auto=True, color_continuous_scale='Blues', aspect='auto')
    fig.update_layout(title=title, xaxis_title=None, yaxis_title=None, coloraxis_showscale=False)
    # Both axes shortened: full row names took 40% of an 800 px pane and left the columns 14 px each, so the
    # counts ran together. The hover gives the full names.
    fig.update_xaxes(tickangle=-45, tickvals=list(matrix.columns), ticktext=_short(matrix.columns))
    fig.update_yaxes(tickvals=list(matrix.index), ticktext=_short(matrix.index))
    fig.update_traces(hovertemplate='%{y}, then %{x} within 30 days<br>Pairs: %{z:,}<extra></extra>')
    return layout(fig, max(360, 30 * len(matrix) + 160))
