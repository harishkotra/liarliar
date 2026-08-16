"""Topic + difficulty selection screen. Before play begins, the hidden lie
plan is generated here and the liar chain is assembled."""

import json
import pathlib

import streamlit as st

from liar_agent import build_liar_chain
from lie_planner import generate_lie_plan
from llm_factory import config_ok, get_llm

_DATA = pathlib.Path(__file__).resolve().parent.parent / "data" / "topic_seeds.json"

DIFFICULTY_HELP = {
    "Easy": "3 lies per conversation — obvious wrong facts.",
    "Medium": "5 lies — plausible distortions (wrong year by one, inflated numbers).",
    "Hard": "7 lies — real names, wrong details; fake quotes; wrong numbers.",
    "Nightmare": "5 lies + 3 misleading-but-arguable claims. You must argue why.",
}


def _load_topics() -> list[dict]:
    with open(_DATA, encoding="utf-8") as f:
        return json.load(f)["topics"]


def run() -> None:
    s = st.session_state
    ok, reason = config_ok(s.get("config", {}))

    st.title("🕵️ LiarLiar")
    st.markdown(
        "A confident AI will discuss a topic with you — and **deliberately "
        "embed lies** in the conversation. Flag suspicious claims live with "
        "🚩. Every lie gets revealed and scored at the end."
    )
    if not ok:
        st.warning(reason)

    topics = _load_topics()
    categories = list(dict.fromkeys(t["category"] for t in topics)) + ["Custom"]

    with st.form("game_setup"):
        category = st.selectbox("Topic category", categories)
        seeds: list[str] = []
        custom_topic = ""

        if category == "Custom":
            custom_topic = st.text_input(
                "Custom topic", placeholder="e.g. the history of coffee"
            )
            seed_text = st.text_area(
                "Optional: what should the agent know about it?",
                placeholder="Anything the liar should treat as verified fact.",
            )
            if seed_text.strip():
                seeds = [
                    line.strip() for line in seed_text.splitlines() if line.strip()
                ]
            topic = custom_topic.strip()
        else:
            names = [t["name"] for t in topics if t["category"] == category]
            chosen = st.selectbox("Topic", names)
            topic = chosen
            seeds = next(t for t in topics if t["name"] == chosen)["seed_facts"]

        difficulty = st.radio(
            "Difficulty",
            ["Easy", "Medium", "Hard", "Nightmare"],
            horizontal=True,
            help="\n\n".join(f"{k}: {v}" for k, v in DIFFICULTY_HELP.items()),
        )
        st.caption("· ".join(f"{k}: {v}" for k, v in DIFFICULTY_HELP.items()))

        start = st.form_submit_button(
            "▶ Play",
            type="primary",
            disabled=(not ok) or (category == "Custom" and not topic),
            use_container_width=True,
        )

    if start:
        s.topic = topic
        s.difficulty = difficulty
        with st.spinner("The liar is architecting a lie plan…"):
            plan = generate_lie_plan(s.config, topic, difficulty, seeds)
        s.lie_plan = plan

        overview = plan.get("topic_overview") or f"A conversation about {topic}."
        if seeds:
            overview += "\n\nVERIFIED FACTS (true):\n" + "\n".join(
                f"- {f}" for f in seeds
            )
        s.topic_overview = overview

        with st.spinner("Assembling the liar…"):
            liar_llm = get_llm(s.config, temperature=0.7)
            s.liar_chain = build_liar_chain(liar_llm, topic, overview, plan["lies"])

        s.messages = []
        s.turn = 0
        s.pop("score", None)
        s.page = "play"
        st.rerun()
