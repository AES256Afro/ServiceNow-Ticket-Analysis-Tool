"""Readable column headers shared by the app tables and the HTML snapshot.

CSV and workbook exports keep the raw names, which scripts and report templates read.
"""

LABELS = {
    'platform': 'Platform', 'theme': 'Theme', 'subtheme': 'Sub-theme', 'mobile_theme': 'Mobile theme',
    'theme_basis': 'Matched by', 'tags': 'Tags', 'low_info': 'No usable close note', 'model': 'Model', 'asset_id': 'Asset',
    'source_file': 'Source file', 'tickets': 'Tickets', 'unique_assets': 'Unique assets',
    'avg_reassignments': 'Avg reassignments', 'baseline_tickets': 'Baseline tickets',
    'window_tickets': 'Window tickets', 'baseline_per_day': 'Baseline / day', 'window_per_day': 'Window / day',
    'after_per_day': 'After / day', 'excess_tickets': 'Excess tickets', 'business_days': 'Business days',
    'baseline_days': 'Baseline days', 'name': 'Release', 'start': 'Start', 'rank': 'Rank', 'first': 'First ticket',
    'last': 'Last ticket', 'themes': 'Themes', 'from': 'From theme', 'to': 'To theme', 'from_number': 'From ticket',
    'to_number': 'To ticket', 'gap_days': 'Gap (days)', 'tag': 'Tag', 'article': 'Article', 'title': 'Title',
    'basis': 'Matched by', 'snippet': 'Snippet', 'ticket': 'Ticket', 'week': 'Week', 'current': 'Current',
    'draft': 'Draft', 'change': 'Change', 'new_basis': 'Matched by (draft)', 'tickets_per_asset': 'Tickets per asset',
    'assets': 'Assets', 'partial': 'Partial period', 'pct_change': 'Change %', 'release': 'Release',
    'month': 'Month', 'device': 'Device', 'measure': 'Measure', 'value': 'Value',
    'score': 'Score', 'top_tag': 'Top tag', 'release_excess': 'Release excess',
    'tickets_gaining': 'Tickets gaining', 'tickets_losing': 'Tickets losing', 'phase': 'Phase',
    'theme_rule': 'Keyword rule', 'id': 'ID', 'action': 'Action', 'target': 'Target', 'status': 'Status', 'owner': 'Owner', 'live': 'Live',
    'effect': 'Effect', 'group': 'Theme group', 'first_day': 'First day', 'last_day': 'Last day', 'tickets_per_business_day': 'Tickets per business day',
}
PERCENT = {'share': 'Share', 'escalation_rate': 'Escalated', 'repeat_share': 'Repeats (30 days before)', 'reopen_rate': 'Reopened',
           'low_info_share': 'No usable close note', 'rate': 'Rate', 'growth': 'Trend, last 28 days', 'top_tag_rate': 'Top tag share'}


def label(col: str) -> str:
    return PERCENT.get(col) or LABELS.get(col) or col
