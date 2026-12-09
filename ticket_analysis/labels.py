"""Readable column headers shared by the app tables and the HTML snapshot.

CSV and workbook exports keep the raw names, which scripts and report templates read.
"""

LABELS = {
    'platform': 'Platform', 'theme': 'Theme', 'subtheme': 'Sub-theme', 'mobile_theme': 'Mobile theme',
    'theme_basis': 'Matched by', 'tags': 'Tags', 'low_info': 'No usable close note', 'model': 'Model', 'asset_id': 'Asset',
    'source_file': 'Source file', 'tickets': 'Tickets', 'unique_assets': 'Unique assets',
    'avg_reassignments': 'Avg reassignments', 'baseline_tickets': 'Baseline tickets',
    'window_tickets': 'Rollout tickets', 'baseline_per_day': 'Baseline / day', 'window_per_day': 'Rollout / day',
    'after_per_day': 'After / day', 'excess_tickets': 'Excess tickets', 'business_days': 'Business days',
    'baseline_days': 'Baseline days', 'name': 'Release', 'start': 'Start', 'rank': 'Rank', 'first': 'First ticket',
    'last': 'Last ticket', 'themes': 'Themes', 'from': 'From theme', 'to': 'To theme', 'from_number': 'From ticket',
    'to_number': 'To ticket', 'gap_days': 'Gap (days)', 'tag': 'Tag', 'article': 'Article', 'title': 'Title',
    'basis': 'Matched by', 'snippet': 'Snippet', 'ticket': 'Ticket', 'week': 'Week', 'current': 'Current',
    'draft': 'Draft', 'change': 'Change', 'new_basis': 'Matched by (draft)', 'tickets_per_asset': 'Tickets per asset',
    'assets': 'Assets', 'partial': 'Partial period', 'pct_change': 'Change %', 'release': 'Release',
    'month': 'Month', 'device': 'Device', 'measure': 'Measure', 'value': 'Value',
    'score': 'Score', 'top_tag': 'Top tag', 'release_excess': 'Excess tickets (release)', 'rollout_days': 'Rollout days',
    'tickets_gaining': 'Tickets gaining', 'tickets_losing': 'Tickets losing', 'phase': 'Phase',
    'play': 'Play', 'kind': 'Kind', 'shown_on': 'Shown on', 'fits_but_not_shown': 'Fits but not shown',
    'theme_rule': 'Keyword rule', 'id': 'ID', 'action': 'Action', 'target': 'Target', 'status': 'Status', 'owner': 'Owner', 'live': 'Live',
    'effect': 'Effect', 'group': 'Theme group', 'assets_2plus': 'Assets with 2+ tickets',
    'assets_3plus': 'Assets with 3+ tickets', 'repeat_tickets': 'Tickets on those assets', 'missing': 'Tickets lacking it',
    'most_missed': 'Most missed expected tag', 'more_evidence': 'More evidence', 'first_day': 'First day', 'last_day': 'Last day', 'tickets_per_business_day': 'Tickets per business day',
}
PERCENT = {'share': 'Share', 'escalation_rate': 'Escalated', 'repeat_share': 'Repeats (30 days before)', 'reopen_rate': 'Reopened',
           'low_info_share': 'No usable close note', 'rate': 'Rate', 'growth': 'Trend, last 28 days', 'top_tag_rate': 'Top tag share',
           'missing_share': 'Share lacking it', 'lacking_expected': 'Lacks an expected tag',
           'documentation_gap': 'Documentation gap', 'most_missed_share': 'Share lacking that tag'}


# Rates with two decimals in every row, in the app and the snapshot: the default printed 1.7 next to 2.45, and 8
# next to 4.62. tickets_per_asset is a whole count (assets with 1, 2, 3 tickets), so it is not one of them.
PER_DAY = ('baseline_per_day', 'window_per_day', 'after_per_day', 'tickets_per_business_day', 'avg_reassignments')

# How each ticket's theme was matched, in words; the stored values (category, keyword-short, ...) stay as they are
# for saved filters, the CSV and the workbook.
BASIS = {'category': 'Category 3 value', 'keyword-short': 'Keyword in short description',
         'keyword-long': 'Keyword in description or close notes', 'none': 'No rule matched',
         'platform': 'Mobile or Windows (fixed theme)'}
PLATFORMS = {'macOS': 'macOS', 'mobile': 'Mobile', 'windows': 'Windows'}
# The sidebar filters, (column, label). Tags are kept apart: a tuple per ticket, not a column value to list.
FILTER_FIELDS = [('Location', 'Site'), ('Assignment Group', 'Assignment group'), ('model', 'Device model'),
                 ('platform', 'Platform')]
TAG_FILTER = ('tag', 'Tag')


def basis(value: str) -> str:
    return BASIS.get(value, value)


def tag_name(tag: str) -> str:
    """A tag as shown to readers: underscores read as spaces. Filters and drills keep the stored name."""
    return str(tag).replace('_', ' ')


def label(col: str) -> str:
    return PERCENT.get(col) or LABELS.get(col) or col
