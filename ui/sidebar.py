"""Sidebar: provider configuration (always available) and, during play, the
live accusation log + End & Reveal button."""

import os

import streamlit as st

from llm_factory import DEFAULT_MODELS, PROVIDERS, LOCAL_ENDPOINTS
from ui.state import new_game

_ENV_HINT = {
    "OpenAI": "OPENAI_API_KEY",
    "Anthropic": "ANTHROPIC_API_KEY",
    "Gemini": "GEMINI_API_KEY or GOOGLE_API_KEY",
    "Ollama": "no key needed",
    "LM Studio": "no key needed",
    "OpenAI-compatible": "any, or none",
}


def render_config() -> None:
    s = st.session_state
    cfg = dict(s.get("config", {}))
    provider_index = PROVIDERS.index(cfg.get("provider", "OpenAI"))

    with st.sidebar:
        st.title("🕵️ LiarLiar")
        st.caption("Catch the AI's deliberate lies")

        provider = st.selectbox("Provider", PROVIDERS, index=provider_index)
        model = st.text_input(
            "Model",
            value=cfg.get("model") or DEFAULT_MODELS.get(provider, ""),
            placeholder=DEFAULT_MODELS.get(provider, ""),
        )
        show_key = provider in ("OpenAI", "Anthropic", "Gemini", "OpenAI-compatible")
        api_key = ""
        if show_key:
            api_key = st.text_input(
                "API key",
                value=cfg.get("api_key", ""),
                type="password",
                placeholder=_ENV_HINT.get(provider, ""),
            )
        show_base = provider in ("Ollama", "LM Studio", "OpenAI-compatible")
        if show_base:
            base_url = st.text_input(
                "Base URL",
                value=cfg.get("base_url") or LOCAL_ENDPOINTS.get(provider, ""),
                placeholder=LOCAL_ENDPOINTS.get(provider, ""),
            )
        else:
            base_url = ""

        if st.button("✔ Apply config", use_container_width=True):
            s.config = {
                "provider": provider,
                "model": model.strip(),
                "api_key": api_key.strip(),
                "base_url": base_url.strip(),
            }
            st.toast("Config saved. Applies to your next game.")

        st.divider()

        hints = st.toggle(
            "Show AI confidence signals",
            value=s.get("hints_enabled", False),
            help="A meta-observer labels each response with a linguistic "
            "confidence signal. These are unreliable — that's the lesson.",
        )
        if hints != s.get("hints_enabled"):
            s.hints_enabled = hints
            st.rerun()

        if st.button("🔄 New Game", use_container_width=True):
            new_game()
            st.rerun()

        st.divider()
        st.caption("User-supplied API keys only — no server-side billing.")


def render_game_panel() -> None:
    """Live accusation log + End & Reveal. Called at the end of a play-page
    run so it reflects flags pressed during this very interaction."""
    s = st.session_state
    if s.get("page") != "play":
        return

    accused = [
        claim
        for msg in s.get("messages", [])
        for claim in msg.get("claims", [])
        if claim["flagged"]
    ]
    with st.sidebar:
        st.subheader("Your accusation log")
        if not accused:
            st.caption("No flags yet. 🚩 a claim after each response.")
        else:
            for claim in accused[-12:]:
                text = claim["text"]
                shown = text[:52] + ("…" if len(text) > 52 else "")
                st.markdown(f"- 🚩 **T{claim['flagged_turn']}** — {shown}")
        if st.button("🛑 End & Reveal", type="primary", use_container_width=True):
            s.pop("score", None)
            s.page = "reveal"
            st.rerun()


def render_footer() -> None:
    """Author credit + other builds. Called last so it sits at the sidebar's
    bottom, under any in-game panel."""
    with st.sidebar:
        st.divider()
        st.markdown("**Built by [Harish Kotra](https://harishkotra.me)**")
        st.caption("[Check out my other builds ↗](https://dailybuild.xyz)")
