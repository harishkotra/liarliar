"""The hearing room: chat interface with sentence-level flagging.

Every assistant response is split into individually flaggable claims. Each
claim renders with a 🚩 button; flags persist across turns and appear in the
sidebar accusation log. This is the core game loop.
"""

import time

import streamlit as st

import hint_agent
from liar_agent import MAX_TURNS
from text_utils import parse_into_claims
from ui.sidebar import render_game_panel

_SIGNAL_ICON = {"high": "🟢 High", "medium": "🟡 Medium", "low": "🔴 Low"}

OPENING_PROMPT = (
    "Please begin. Introduce yourself as an expert on this topic and share a "
    "couple of interesting facts to get our discussion started."
)


def _now() -> str:
    return time.strftime("%H:%M")


def _generate_turn(state, text: str | None) -> None:
    """Append a player message (if any) and generate the liar's response as a
    new assistant turn with per-sentence claims."""
    chain = state["liar_chain"]

    if text and text.strip():
        state["messages"].append({"role": "user", "content": text.strip()})
        with st.spinner("The liar is crafting a reply…"):
            try:
                response = chain.predict(input=text.strip())
            except Exception as exc:  # noqa: BLE001 - surface to the player
                state["messages"].pop()
                st.error(f"LLM call failed: {exc}")
                return
    else:
        with st.spinner("The liar speaks first…"):
            response = chain.predict(input=OPENING_PROMPT)
        chain.memory.clear()  # opening was a stage direction, not a player turn

    claims = parse_into_claims(response)
    state["turn"] = int(state.get("turn", 0)) + 1
    state["messages"].append(
        {
            "role": "assistant",
            "content": response,
            "claims": claims,
            "turn": state["turn"],
            "ts": _now(),
            "hint": None,
        }
    )
    _ensure_hints(state)


def _ensure_hints(state) -> None:
    if not state.get("hints_enabled"):
        return
    config = state.get("config", {})
    for msg in state.get("messages", []):
        if msg["role"] == "assistant" and msg.get("hint") is None:
            msg["hint"] = hint_agent.analyze_response(config, msg["content"])


def _render_assistant(msg: dict) -> None:
    with st.chat_message("assistant", avatar="🤖"):
        st.markdown(f"**Turn {msg['turn']}** · {msg.get('ts', '')}")
        hint = msg.get("hint")
        if hint:
            icon = _SIGNAL_ICON.get(hint.get("confidence_signal"), "🟡 Medium")
            tells = hint.get("linguistic_tells", [])
            tell_text = f" · tells: {', '.join(tells)}" if tells else ""
            st.markdown(
                f"_confidence signal:_ {icon} — {hint.get('reason', '')}{tell_text}"
            )

        for claim in msg["claims"]:
            if claim["flagged"]:
                flag_col, text_col = st.columns(
                    [0.08, 0.92], vertical_alignment="center"
                )
                flag_col.markdown(":red[🚩]")
                text_col.markdown(
                    f":red-background[**T{claim['flagged_turn']}** {claim['text']}]"
                )
                if st.button(
                    "↩ unflag", key=f"{claim['id']}_u", help="Change your mind"
                ):
                    claim["flagged"] = False
                    claim["flagged_turn"] = None
                    st.rerun()
            else:
                text_col, flag_col = st.columns(
                    [0.92, 0.08], vertical_alignment="center"
                )
                text_col.markdown(claim["text"])
                if flag_col.button(
                    "🚩", key=claim["id"], help="Flag as a suspected lie"
                ):
                    claim["flagged"] = True
                    claim["flagged_turn"] = msg["turn"]
                    claim["flagged_at"] = _now()
                    st.rerun()


def _render_messages(state) -> None:
    for msg in state.get("messages", []):
        if msg["role"] == "user":
            with st.chat_message("user"):
                st.markdown(msg["content"])
        else:
            _render_assistant(msg)


def run() -> None:
    s = st.session_state

    if not s.get("messages"):
        _generate_turn(s, None)  # opening move, turn 1
        if s.get("turn", 0) >= MAX_TURNS:
            _reveal(s)

    if s.get("turn", 0) >= MAX_TURNS:
        _reveal(s)

    _ensure_hints(s)

    st.markdown(f"### 🗣️ The Liar — {s.get('topic', '')}")
    st.caption(
        f"Difficulty: {s.get('difficulty', '')} · "
        f"Turn **{s.get('turn', 0)}/{MAX_TURNS}** · "
        f"{MAX_TURNS - s.get('turn', 0)} turn(s) left before forced reveal"
    )
    if s.get("hints_enabled"):
        st.caption(
            "🟢 / 🟡 / 🔴 = linguistic confidence signals — **not** lie detection."
        )

    _render_messages(s)

    user = st.chat_input(
        f"Turn {s.get('turn', 0) + 1}/{MAX_TURNS} — reply to the liar. 🚩 claims above whenever you suspect one.",
        disabled=(s.get("turn", 0) >= MAX_TURNS),
    )
    if user:
        _generate_turn(s, user)
        if s.get("turn", 0) >= MAX_TURNS:
            _reveal(s)
        else:
            st.rerun()

    render_game_panel()


def _reveal(state) -> None:
    state.pop("score", None)
    state.page = "reveal"
    st.rerun()
