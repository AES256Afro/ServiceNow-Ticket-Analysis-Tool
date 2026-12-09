"""Screen 3: one theme in depth."""
from __future__ import annotations

from collections import Counter

import pandas as pd
import streamlit as st

from ... import labels as L
from ...pipeline import focus as F
from ...pipeline import metrics as M
from ...pipeline.privacy import scrub
from ...pipeline.run import tag_evidence
from .. import charts, state


def open_theme(theme: str, subtheme: str | None = None) -> None:
    """Open this screen at a theme. Not through state.drill: the explorer applies any stored drill on its next
    visit, and this one is not meant for it. The screen names the sub-theme and links back to where it came from."""
    st.session_state['td_theme_value'] = theme
    st.session_state['td_from'] = (st.session_state.get('page'), theme, subtheme)
    # An earlier drill not yet seen here would otherwise replace the theme asked for.
    st.session_state['td_drill_seen'] = st.session_state.get('drill_seq', 0)
    st.switch_page(st.session_state['pages']['theme'])


def render():
    st.title('Theme detail')
    df = state.filtered()
    themes = df['theme'].value_counts().index.tolist()
    if not themes:
        state.no_match()
        st.stop()
    # Keyed and refilled from td_theme_value (see state.VIEW_KEYS), so a drill here can move it.
    drilled = (st.session_state.get('drill') or {}).get('theme')
    seq = st.session_state.get('drill_seq', 0)
    if drilled and seq != st.session_state.get('td_drill_seen'):
        st.session_state['td_drill_seen'] = seq
        st.session_state['td_theme_value'] = drilled
    if (linked := state.from_address('theme')) in themes:
        st.session_state['td_theme_value'] = linked
    want = st.session_state.get('td_theme_value')
    st.session_state['td_theme'] = want if want in themes else themes[0]
    theme = st.selectbox('Theme', themes, key='td_theme', on_change=state.copy_back,
                         args=('td_theme_value', 'td_theme'))
    state.to_address('theme', theme)
    came = st.session_state.get('td_from')
    origin = (st.session_state.get('pages') or {}).get(came[0]) if came and came[1] == theme else None
    if origin:
        row = st.container(horizontal=True, vertical_alignment='center')
        if came[2]:
            sub_n = int(((df['theme'] == theme) & (df['subtheme'] == came[2])).sum())
            row.caption(f'Opened from {origin.title} for the sub-theme {state.md(came[2])} ({sub_n:,} tickets here); '
                        'its bar is in Sub-themes below.')
        row.page_link(origin, label=f'Back to {origin.title}', icon=':material/arrow_back:')
    t = df[df['theme'] == theme]
    row = M.theme_table(t).iloc[0]
    # Two rows of two, the share under the ticket count: in five columns "Repeats (30 days before)" was cut on a
    # 1280 px laptop, and in thirds "Share of Mac tickets" was cut at 800 px.
    c = st.columns(2) + st.columns(2)
    # A Mac theme's share is of Mac tickets, as on Focus and Overview, so the two screens give the same figure.
    mac = (t['platform'] == 'macOS').all()
    base = df[df['platform'] == 'macOS'] if mac else df
    c[0].metric('Tickets', f'{len(t):,}', f'{len(t) / len(base):.1%} of {"Mac" if mac else "all"} tickets',
                delta_color='off', delta_arrow='off',
                help=f'Tickets of this theme in the window and filters. Below: their share of the '
                     f'{"Mac tickets" if mac else "tickets"} in the same window and filters.')
    c[1].metric('Escalated', f'{row["escalation_rate"]:.1%}', help=state.ESCALATED_HELP)
    c[2].metric('Repeats (30 days before)', f'{row["repeat_share"]:.1%}', help=state.REPEAT_HELP)
    low = int(t['low_info'].sum())
    # A share, as the other measures in this row: a count beside four percentages read as one more percentage.
    c[3].metric('No usable close note', f'{low / len(t):.1%}',
                help=f'{low:,} of the {len(t):,} tickets: their close notes say nothing ("Resolved.") and they carry '
                     'no tag. Their cause is not guessed.')
    if st.button(f'Open all {len(t):,} tickets in the explorer', icon=state.OPEN_ICON):
        state.drill(theme=theme)
    # After the button, which would otherwise read as this line's; the line opens its own tickets, as on Focus.
    for i, (line, extra) in enumerate(F.concentration_items(t, F.shares(base),
                                                            'all Mac tickets' if mac else 'all tickets')):
        if state.line_with_open(':material/location_on: ' + state.md(line) + '.', f'td_conc_{i}',
                                'Opens the tickets this line counts in the explorer.',
                                text_help=F.CONCENTRATION_NOTE + '.'):
            state.drill(theme=theme, **extra)

    # One under the other: in half columns both charts cut their names at an 800 px pane.
    st.subheader('Sub-themes')
    st.caption('Click a bar to open its tickets.')
    sub = t['subtheme'].value_counts().rename_axis('subtheme').rename('tickets').reset_index()
    state.drill_bars(charts.hbar(sub, 'subtheme', 'tickets'), 'td_sub', 'subtheme', theme=theme)
    with st.expander('Sub-theme table'):
        state.drill_table(sub, 'td_sub_tbl', 'subtheme', pinned=('subtheme',), theme=theme)
    _repeat_assets(t, theme)
    st.subheader('Tag rates')
    st.caption('Share of the theme\'s tickets carrying each tag. Click a bar to open its tickets.')
    tr = M.tag_rates(t, 'theme').drop(columns='theme')
    if tr.empty:
        st.info('No tags in this theme.')
    else:
        # One decimal, as the table under it: at whole percents 6% and 5.7% read as equal bars.
        state.drill_bars(charts.hbar(tr, 'tag', 'rate', '', '{:.1%}', show=L.tag_name,
                                     unit='Share of the theme\'s tickets'), 'td_tag', 'tag',
                         theme=theme)
        with st.expander('Tag table'):
            state.drill_table(tr, 'td_tag_tbl', 'tag', pinned=('tag',), show={'tag': L.tag_name}, theme=theme)
    _expected(t, theme)

    st.subheader('Trend')
    # Seeded from a copy (see state.VIEW_KEYS), so a drill to the explorer and back keeps the interval.
    intervals = ['week', 'month']
    freq = st.radio('Interval', intervals, horizontal=True, key='td_freq',
                    index=intervals.index(st.session_state.get('td_freq_value', 'week')))
    st.session_state['td_freq_value'] = freq
    start, end = st.session_state['window']
    tr2 = M.trend(t, freq, start=start, end=end, ranges=state.coverage())
    st.plotly_chart(charts.trend(tr2, freq), width='stretch')
    if note := state.partial_day_caption():
        st.caption(note.strip())
    # The chart's numbers as text: a screen reader gets nothing from the plot.
    with st.expander(f'{freq.capitalize()}ly data'):
        tt = tr2.assign(**{freq: tr2[freq].dt.date})
        if 'partial' in tt:
            tt['partial'] = tt['partial'].map({True: 'partial', False: ''})
        state.table(tt, (freq,))

    k1, k2 = st.columns(2, gap='large')
    with k1:
        st.subheader('Knowledge articles cited')
        kb = M.kb_table(t)
        if kb.empty:
            st.info('No knowledge article (KB number) is cited in the notes of this theme\'s tickets.')
        else:
            state.table(kb)
    with k2:
        st.subheader('How tickets were matched')
        state.table(t['theme_basis'].map(L.basis).value_counts().rename_axis('basis').rename('tickets')
                    .reset_index())

    st.subheader('Evidence snippets')
    st.caption('Text around each tag match, personal data scrubbed. Up to 5 per tag.')
    # Snippets only for the first five tickets of each tag, built here rather than for every ticket on load;
    # the rows and their order are those every ticket's snippets gave.
    seen: Counter = Counter()
    pick = []
    for i, tags in zip(t.index, t['tags']):
        seen.update(tags)
        if any(seen[x] <= 5 for x in tags):
            pick.append(i)
    few = t.loc[pick]
    rows = []
    for num, ev in zip(few['Number'], tag_evidence(few, state.current_rules())):
        for tag, snip in ev.items():
            rows.append({'tag': tag, 'open': num, 'snippet': snip})
    if rows:
        # Scrubbed after the cut to five per tag: a large theme has thousands of snippets and shows a few dozen.
        evd = pd.DataFrame(rows).groupby('tag').head(5).sort_values('tag')
        evd['snippet'] = evd['snippet'].map(scrub)
        # Equal widths cut every snippet while the tag and ticket columns stood half empty.
        state.drill_table(evd, 'td_ev_tbl', 'tag', row_fields=('open',), show={'tag': L.tag_name},
                          hint='Select a row to open this theme\'s tickets with that tag, with the row\'s ticket '
                               'open.',
                          # Wide enough for "INC900000518" and "account unlock" at 800 px; 'small' cut both.
                          column_config={'tag': st.column_config.TextColumn('Tag', width='medium'),
                                         'open': st.column_config.TextColumn('Ticket', width=110),
                                         'snippet': st.column_config.TextColumn('Snippet', width='large')},
                          theme=theme)
    else:
        st.info('No evidence: no tags matched in this theme.')


def _n(k: int, noun: str) -> str:
    return f'{k:,} {noun}{"s" if k != 1 else ""}'


def _repeat_assets(t: pd.DataFrame, theme: str) -> None:
    st.subheader('Repeat assets')
    ra = M.repeat_assets(t)
    no_id = int((t['asset_id'] == '').sum())
    if ra.empty:
        st.info('No ticket in this theme carries an asset ID, so repeats on one device cannot be counted.')
        return
    w = ra.iloc[0]
    st.caption('Assets with two or more tickets in this theme within the window and filters. Two tickets of one '
               'theme on one device often mean the first fix did not last; open them to check.'
               + (f' {_n(no_id, "ticket")} with no asset ID left out.' if no_id else ''))
    st.markdown(f'**{w.assets_2plus:,}** of {_n(int(w.assets), "asset")} had 2 or more tickets here '
                f'({_n(int(w.repeat_tickets), "ticket")}); **{w.assets_3plus:,}** had 3 or more.')
    if not w.assets_2plus:
        return
    if st.button(f'Open the {_n(int(w.repeat_tickets), "ticket")} on these {_n(int(w.assets_2plus), "asset")}',
                 key='td_repeat_open', icon=state.OPEN_ICON):
        state.drill(theme=theme, repeat=2)
    subs = ra.iloc[1:]
    # Without each sub-theme's asset total: the sentence above gives the theme's, and a fifth column pushed the
    # last one out of the 390 px a table gets beside the sidebar on an 800 px pane.
    hit = subs[subs['assets_2plus'] > 0].drop(columns=['theme', 'assets'])
    none = len(subs) - len(hit)
    if len(hit):
        # Short headers, the meaning in their help: the full labels pushed the last two columns out of an 800 px
        # pane.
        def num(label, text):
            return st.column_config.NumberColumn(label, help=text, width='small')
        cfg = {'assets_2plus': num('2 or more', 'Assets with 2 or more tickets in the sub-theme.'),
               'assets_3plus': num('3 or more', 'Assets with 3 or more tickets in the sub-theme.'),
               'repeat_tickets': num('Tickets', 'Tickets on the assets with 2 or more.')}
        state.drill_table(hit, 'td_repeat_tbl', 'subtheme', pinned=('subtheme',), column_config=cfg, theme=theme,
                          repeat=2)
    if none:
        st.caption(f'{_n(none, "sub-theme")} with no asset seen twice.')


def _expected(t: pd.DataFrame, theme: str) -> None:
    want = state.current_rules().expected_tags.get(theme)
    if not want:
        st.caption('No expected tags for this theme. tags.yaml expected_tags names the tags a theme\'s notes '
                   'should carry; the share lacking one is then shown here and on Overview.')
        return
    st.subheader('Expected tags')
    st.caption('Tags this theme\'s notes should carry (tags.yaml expected_tags), and the share of its tickets '
               'that lack each: a fact the notes should record but do not.')
    gaps = M.expected_gaps(t, {theme: want}).drop(columns='theme')
    state.drill_table(gaps, 'td_expected_tbl', 'lacks', column='tag', pinned=('tag',), show={'tag': L.tag_name},
                      hint='Select a row to open the tickets that lack that tag.', theme=theme)
    # The figure Overview ranks themes by, for this theme, with its tickets.
    n = int(M.doc_gap_mask(t, {theme: want}).sum())
    text = (f'Documentation gap: {n:,} of its {len(t):,} tickets ({n / len(t):.1%}) have no usable close note or '
            'lack an expected tag.')
    # Not M.DOC_GAP_DEFINITION, which names the workbook's columns.
    gap_help = ('A ticket with no usable close note, or one that lacks a tag its theme expects (tags.yaml '
                'expected_tags).')
    if not n:
        st.markdown(text, help=gap_help)
    elif state.line_with_open(text, 'td_docgap', 'Opens these tickets in the explorer.', text_help=gap_help):
        state.drill(theme=theme, doc_gap=True)
