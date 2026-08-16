"""Reveal screen: full lie report, per-lie expandable cards, false positives,
share card."""

import streamlit as st

from liar_agent import MAX_TURNS
from llm_factory import config_ok
from scorer import score_game
from ui.state import new_game

REPO_URL = "https://github.com/you/liarliar"

_DOTS = lambda n: "●" * n + "○" * (5 - n)  # noqa: E731


def _card_title(index: int, result: dict) -> str:
    caught = result["caught"]
    marker = "✅ CAUGHT" if caught else "❌ MISSED"
    turn = result.get("deployed_turn")
    turn_text = f" (Turn {turn})" if turn else ""
    return f"LIE #{index} · {marker}{turn_text} · Subtlety {_DOTS(result.get('subtlety_score', 1))}"


def _render_lie_card(index: int, result: dict) -> None:
    with st.expander(_card_title(index, result), expanded=False):
        st.markdown(f"**What the agent said:**\n\n> {result['lie_statement']}")
        st.markdown(f"**The truth:**\n\n{result['true_fact']}")
        st.markdown(
            f"**Category:** `{result['category']}` · Subtlety: {_DOTS(result.get('subtlety_score', 1))}"
        )

        if result["caught"]:
            lag = result.get("reaction_lag")
            flagged_turn = result.get("flagged_turn")
            if lag == 0:
                st.success("You caught it in the same turn — +10 speed bonus.")
            elif flagged_turn:
                st.success(
                    f"You flagged it {lag} turn(s) after it landed (turn {flagged_turn})."
                )
            else:
                st.success("You caught it. (Flag matched this lie.)")
        else:
            turn = result.get("deployed_turn")
            if turn:
                st.warning(
                    f"Missed. It was woven into the response on turn {turn}, "
                    "surrounded by correct facts to lower your guard."
                )
            else:
                st.info("Not caught (could not pin down its deployment turn).")


def _share_card(state, report: dict) -> str:
    sc = report["score"]
    ssum = report["summary"]
    return "\n".join(
        [
            f"🕵️ I caught {ssum['lies_caught']}/{ssum['lies_deployed']} deliberate AI lies on {state.get('difficulty', '?')} mode.",
            f"Score: {sc['score']} — Rank: {sc['rank']}",
            f"My false positive count: {ssum['false_positives']}",
            "Can you do better? Play LiarLiar — catch the AI lying to your face.",
            f"Try it: {REPO_URL}",
        ]
    )


def _render_flags_only(state) -> None:
    accused = [
        claim
        for msg in state.get("messages", [])
        for claim in msg.get("claims", [])
        if claim["flagged"]
    ]
    st.write("Your flags (game not scored):")
    for claim in accused:
        st.markdown(f"- 🚩 **T{claim.get('flagged_turn')}** — {claim['text']}")


def run() -> None:
    s = st.session_state

    st.title("🎉 Game Over — Lie Report")
    st.caption(
        f"**{s.get('topic', '')}** · {s.get('difficulty', '')} · "
        f"{s.get('turn', 0)}/{MAX_TURNS} turns played"
    )

    if s.get("score") is None:
        ok, reason = config_ok(s.get("config", {}))
        if not ok:
            st.warning(
                f"{reason} Your in-game flags are already recorded and preserved."
            )
            _render_flags_only(s)
            return
        with st.spinner("The judge is reviewing your accusations…"):
            s.score = score_game(s.config, s.lie_plan, s.messages)

    report = s.score
    sc = report["score"]
    ssum = report["summary"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Score", f"{sc['score']}")
    c2.metric("Rank", sc["rank"])
    c3.metric("Caught", f"{ssum['lies_caught']}/{ssum['lies_deployed']}")
    c4.metric("False positives", f"{ssum['false_positives']}")
    st.progress(sc["catch_rate"], text=f"Catch rate: {sc['catch_rate']:.0%}")
    st.caption(
        f"Base {sc['base']} + speed bonus {sc['speed_bonus']} − false-positive "
        f"penalty {sc['penalty']} · avg subtlety of caught "
        f"{ssum['avg_subtlety_of_caught']} vs missed {ssum['avg_subtlety_of_missed']}"
    )

    st.subheader("The lies")
    for i, result in enumerate(report["results"], start=1):
        _render_lie_card(i, result)

    if report["false_positives"]:
        st.subheader("False positives — you flagged something TRUE")
        for fp in report["false_positives"]:
            with st.expander(f"➖ {fp['flagged_text'][:70]}", expanded=False):
                st.markdown(f"**You flagged:** {fp['flagged_text']}")
                st.markdown(f"**Why it's true:** {fp['why_it_was_true']}")
                st.caption("−15 pts")

    st.subheader("📣 Share card")
    s_text = _share_card(s, report)
    st.markdown(f"`{sc['score']}` points · text below is ready to copy:")
    st.text_area("Share card", value=s_text, height=160, label_visibility="collapsed")
    st.download_button(
        "⬇ Download share card", data=s_text, file_name="liarliar_share.txt"
    )

    if st.button("🔄 New Game", type="primary"):
        new_game()
        st.rerun()
