"""Chart and snapshot layout: hover text, labels and print rules a narrow pane or a printer depends on."""
import datetime as dt

import pandas as pd

from ticket_analysis.app import charts
from ticket_analysis.export import static_html as S
from ticket_analysis.export.common import ExportContext
from ticket_analysis.pipeline import metrics as M


def test_bar_hover_shows_what_the_bar_label_shows():
    fig = charts.hbar(pd.DataFrame({'tag': ['self_service_fix'], 'rate': [0.463]}), 'tag', 'rate', '', '{:.1%}',
                      show=lambda t: t.replace('_', ' '))
    bar = fig.data[0]
    assert '%{text}' in bar.hovertemplate and '%{x}' not in bar.hovertemplate
    # The value is named, as the trend, heatmap and Repeat devices hovers name theirs.
    assert bar.hovertemplate.startswith('%{hovertext}<br>Tickets: %{text}')
    excess = charts.hbar(pd.DataFrame({'theme': ['A'], 'x': [3]}), 'theme', 'x', unit='Excess tickets')
    assert 'Excess tickets: %{text}' in excess.data[0].hovertemplate
    assert list(bar.text) == ['46.3%'] and list(bar.hovertext) == ['self service fix']
    assert list(bar.customdata) == ['self_service_fix']


def test_trend_hover_names_the_week_or_month_a_point_stands_for():
    weeks = pd.DataFrame({'week': pd.to_datetime(['2031-07-07', '2031-07-14']), 'tickets': [3, 4]})
    assert charts.trend(weeks, 'week').data[0].hovertemplate.startswith('Week of %{x|%d %b %Y}')
    months = pd.DataFrame({'month': pd.to_datetime(['2031-07-01', '2031-08-01']), 'tickets': [3, 4]})
    assert charts.trend(months, 'month').data[0].hovertemplate.startswith('%{x|%B %Y}')


def test_heatmap_shortens_both_axes_and_hovers_full_names():
    long = 'Network access: Wi-Fi, NAC & VPN'
    m = pd.DataFrame([[1, 2], [3, 4]], index=[long, 'Backup'], columns=[long, 'Backup'])
    fig = charts.heatmap(m)
    assert fig.layout.coloraxis.showscale is False
    assert list(fig.layout.yaxis.ticktext) == ['Network acces…', 'Backup']
    assert list(fig.layout.xaxis.ticktext) == ['Network acces…', 'Backup']
    assert fig.data[0].hovertemplate.startswith('%{y}, then %{x} within 30 days<br>Pairs: %{z:,}')
    assert not fig.layout.title.text and not fig.layout.xaxis.title.text


def test_followup_matrix_sorts_names_without_regard_to_case():
    pairs = pd.DataFrame({'from': ['macOS updates', 'Backup', 'Windows'], 'to': ['Windows', 'macOS updates', 'Backup']})
    m = M.followup_matrix(pairs)
    assert list(m.index) == ['Backup', 'macOS updates', 'Windows'] == list(m.columns)


def test_snapshot_prints_rates_with_two_decimals_and_aligns_text_figures():
    doc = S.table(pd.DataFrame({'name': ['A'], 'baseline_per_day': [2.1], 'window_per_day': [8.0],
                                'Share of Mac tickets': ['13%'], 'Trend, last 28 days': ['+19%']}))
    assert '<td class="num">2.10</td>' in doc and '<td class="num">8.00</td>' in doc
    assert '<td class="num">13%</td>' in doc and '<th scope="col" class="num">Trend, last 28 days</th>' in doc


def test_snapshot_month_labels_thin_out_on_long_windows():
    days = [dt.date(2030, 1, 6) + dt.timedelta(weeks=i) for i in range(104)]
    svg = S.line_chart(days, [5] * len(days), [], 'Weekly')
    labels = [t for t in svg.split('</text>') if '2030' in t or '2031' in t or '2032' in t]
    assert 0 < len(labels) <= 13
    short = S.line_chart(days[:26], [5] * 26, [], 'Weekly')
    assert short.count(' 2030</text>') == 5  # every month start from Feb to Jun


def test_snapshot_print_rules_keep_the_banner_and_matrix_on_paper(analyzed, package_rules):
    css = S.CSS
    printed = css[css.index('@media print'):]
    assert 'writing-mode:vertical-rl' in printed
    assert '.watermark{position:static;background:#fff' in printed.replace(' ', '')
    doc = S.build_snapshot(ExportContext.build(*analyzed, package_rules, example_rules=True))
    assert '@page{@top-center{content:"EXAMPLE RULES: NOT REAL RESULTS"' in doc
    assert 'keyword-short =' not in doc and 'Keyword in short description, Keyword in' in ' '.join(doc.split())


def test_tickets_per_asset_is_a_count_not_a_rate():
    from ticket_analysis.app import state
    cfg = state.column_config(pd.DataFrame({'tickets_per_asset': [1, 2], 'baseline_per_day': [2.1, 8.0]}))
    assert cfg['baseline_per_day']['type_config']['format'] == '%.2f'
    assert cfg['tickets_per_asset'].get('type_config', {}).get('format') != '%.2f'
