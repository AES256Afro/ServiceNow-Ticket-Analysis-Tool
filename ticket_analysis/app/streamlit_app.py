"""Entry point: streamlit run ticket_analysis/app/streamlit_app.py (see run.sh)."""
from __future__ import annotations

import sys
from pathlib import Path

# Streamlit puts this file's folder on sys.path, not the project root.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from ticket_analysis import APP_NAME, __version__  # noqa: E402
from ticket_analysis.app import state  # noqa: E402
from ticket_analysis.app.screens import (explorer, export, focus, load_data, overview,  # noqa: E402
                                       release_impact, repeat_devices, rule_tuning, theme_detail)

st.set_page_config(page_title=APP_NAME, layout='wide')
# Streamlit's default top padding pushes the first chart below the fold on a laptop screen. Captions carry the
# score, the filters and how to read each chart; at the default 0.6 opacity they were 3.8:1, under WCAG AA.
st.html('<style>.block-container{padding-top:2.5rem} [data-testid="stCaptionContainer"]{opacity:.75}</style>')

PAGES = {
    'load': st.Page(load_data.render, title='Load data', url_path='load', default=True),
    'focus': st.Page(focus.render, title='Focus', url_path='focus'),
    'overview': st.Page(overview.render, title='Overview', url_path='overview'),
    'theme': st.Page(theme_detail.render, title='Theme detail', url_path='theme'),
    'releases': st.Page(release_impact.render, title='Release impact', url_path='releases'),
    'repeats': st.Page(repeat_devices.render, title='Repeat devices', url_path='repeats'),
    'explorer': st.Page(explorer.render, title='Ticket explorer', url_path='explorer'),
    'rules': st.Page(rule_tuning.render, title='Rule tuning', url_path='rules'),
    'export': st.Page(export.render, title='Export', url_path='export'),
}
st.session_state['pages'] = PAGES

nav = st.navigation(list(PAGES.values()))
# The drill records where it came from, and the explorer tells a later visit from the one the drill opened.
here = next(k for k, p in PAGES.items() if p.title == nav.title)
st.session_state['page_changed'] = st.session_state.get('page') != here
st.session_state['page'] = here
df = state.data()
if df is not None and nav.title != 'Load data':
    state.sidebar_filters(df)
    if nav.title == 'Release impact':
        st.sidebar.caption('The analysis window does not apply on this screen.')
    elif nav.title == 'Rule tuning':
        st.sidebar.caption('Filters do not apply on this screen: previews and spot-checks use all loaded tickets.')
info = st.session_state.get('info')
if info:
    st.sidebar.caption(f'Rules {state.md(info.rules_version)} · {info.rows:,} tickets loaded')
st.sidebar.caption(f'{APP_NAME} {__version__}')
state.example_banner()
if st.session_state.get('view_toast'):
    st.toast(st.session_state.pop('view_toast'))
try:
    nav.run()
finally:
    # After the screen, which writes some choices back as it draws (release phases): the next session starts
    # from the same filters, window and Focus list. A stop or rerun ends a run here too.
    state.save_view()
