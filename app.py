"""LiarLiar — catch the AI's deliberate lies.

Run with:  streamlit run app.py
"""

import streamlit as st

from ui.hearing_room import run as run_play
from ui.reveal import run as run_reveal
from ui.sidebar import render_config, render_footer
from ui.state import init_state
from ui.topic_selector import run as run_topic

st.set_page_config(
    page_title="LiarLiar — Catch the AI",
    page_icon="🕵️",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_state()
render_config()

page = st.session_state.get("page", "topic")
if page == "topic":
    run_topic()
elif page == "play":
    run_play()
elif page == "reveal":
    run_reveal()
else:
    st.session_state.page = "topic"
    st.rerun()

render_footer()
