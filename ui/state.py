"""Session-state initialization and game lifecycle helpers."""

import os

import streamlit as st


def _default_config() -> dict:
    return {
        "provider": "OpenAI",
        "model": "gpt-4o",
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "base_url": "",
    }


def init_state() -> None:
    s = st.session_state
    if "config" not in s:
        s.config = _default_config()
    if "page" not in s:
        s.page = "topic"
    if "hints_enabled" not in s:
        s.hints_enabled = False
    if "messages" not in s:
        s.messages = []
    if "turn" not in s:
        s.turn = 0


def new_game() -> None:
    """Reset all game state, keep the provider config."""
    s = st.session_state
    for key in (
        "messages",
        "turn",
        "lie_plan",
        "liar_chain",
        "topic",
        "difficulty",
        "topic_overview",
        "score",
    ):
        if key in s:
            del s[key]
    s.page = "topic"
