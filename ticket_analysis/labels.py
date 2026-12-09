"""Readable column headers shared by the app tables and the HTML snapshot.

CSV and workbook exports keep the raw names, which scripts and report templates read.
"""

LABELS = {
    'platform': 'Platform', 'theme': 'Theme', 'subtheme': 'Sub-theme', 'mobile_theme': 'Mobile theme',
    'theme_basis': 'Basis', 'tags': 'Tags', 'low_info': 'Low-info', 'model': 'Model', 'asset_id': 'Asset',
    'source_file': 'Source file', 'tickets': 'Tickets', 'unique_assets': 'Unique assets',
    'avg_reassignments': 'Avg reassignments', 'baseline_tickets': 'Baseline tickets',
    'window_tickets': 'Window tickets', 'baseline_per_day': 'Baseline / day', 'window_per_day': 'Window / day',
    'after_per_day': 'After / day', 'excess_tickets': 'Excess tickets', 'business_days': 'Business days',
    'baseline_days': 'Baseline days', 'name': 'Release', 'start': 'Start', 'rank': 'Rank', 'first': 'First ticket',
    'last': 'Last ticket', 'themes': 'Themes', 'from': 'From theme', 'to': 'To theme', 'from_number': 'From ticket',
    'to_number': 'To ticket', 'gap_days': 'Gap (days)', 'tag': 'Tag', 'article': 'Article', 'title': 'Title',
    'basis': 'Basis', 'snippet': 'Snippet', 'ticket': 'Ticket', 'week': 'Week', 'current': 'Current',
    'draft': 'Draft', 'change': 'Change', 'new basis': 'New basis', 'tickets_per_asset': 'Tickets per asset',
    'assets': 'Assets', 'partial': 'Partial period', 'pct_change': 'Change %', 'release': 'Release',
    'month': 'Month', 'device': 'Device', 'measure': 'Measure', 'value': 'Value',
    'score': 'Score', 'top_tag': 'Top tag', 'release_excess': 'Release excess',
    'tickets gaining': 'Tickets gaining', 'tickets losing': 'Tickets losing', 'phase': 'Phase',
    'first day': 'First day', 'last day': 'Last day', 'business days': 'Business days',
    'tickets per business day': 'Tickets per business day',
}
PERCENT = {'share': 'Share', 'escalation_rate': 'Escalated', 'repeat_share': 'Repeat 30d', 'reopen_rate': 'Reopened',
           'low_info_share': 'Low-info', 'rate': 'Rate', 'growth': 'Change 28d', 'top_tag_rate': 'Top tag share'}


def label(col: str) -> str:
    return PERCENT.get(col) or LABELS.get(col) or col
