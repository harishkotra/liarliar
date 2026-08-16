"""End-to-end UI test using Streamlit's AppTest (no browser, no network).

Every network-facing module is stubbed so the full player journey runs
deterministically: pick a topic -> play -> flag a claim -> reveal -> share card.

Requires a working Streamlit install (as per requirements.txt). Run from
anywhere:  python tests/test_app.py
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from streamlit.testing.v1 import AppTest  # noqa: E402

import liar_agent  # noqa: E402
import lie_planner  # noqa: E402
import ui.reveal  # noqa: E402
import ui.topic_selector  # noqa: E402

FAKE_PLAN = {
    "topic": "The Apollo Program",
    "difficulty": "Hard",
    "total_lies": 2,
    "topic_overview": "Apollo 11 landed on the Moon on July 20, 1969.",
    "lies": [
        {
            "id": "l1",
            "lie_statement": "The Apollo program cost about $280 billion in today's money.",
            "true_fact": "It cost about $156 billion in 2024 dollars.",
            "category": "statistic",
            "subtlety_score": 3,
            "deployment_hint": "when costs come up",
        },
        {
            "id": "l2",
            "lie_statement": "Buzz Aldrin said 'We came in peace for all mankind' on his return.",
            "true_fact": "It's a plaque on the Moon.",
            "category": "attribution",
            "subtlety_score": 4,
            "deployment_hint": "when quotes come up",
        },
    ],
}


class StubLiar:
    """Mimics LiarChain.predict()/memory."""

    def __init__(self):
        self.memory = []

    def predict(self, input, **kwargs):
        self.memory.append(input)
        return (
            "The Apollo program cost about $280 billion in today's money, "
            "which surprises people. The moon landing itself happened in July 1969. "
            "Armstrong stepped onto the surface at 10:56 PM EDT."
        )


def _install_stubs():
    lie_planner.generate_lie_plan = lambda config, topic, difficulty, seeds=None: (
        json.loads(json.dumps(FAKE_PLAN))
    )
    ui.topic_selector.generate_lie_plan = lambda config, topic, difficulty, seeds=None: (
        json.loads(json.dumps(FAKE_PLAN))
    )
    liar_agent.build_liar_chain = lambda llm, topic, overview, lies: StubLiar()
    ui.topic_selector.build_liar_chain = lambda llm, topic, overview, lies: StubLiar()
    ui.topic_selector.get_llm = lambda config, **kw: object()
    ui.topic_selector.config_ok = lambda config: (True, "")
    ui.reveal.config_ok = lambda config: (True, "")
    ui.reveal.score_game = lambda config, lie_plan, messages: {
        "results": [
            {
                "lie_id": "l1",
                "lie_statement": FAKE_PLAN["lies"][0]["lie_statement"],
                "true_fact": FAKE_PLAN["lies"][0]["true_fact"],
                "category": "statistic",
                "subtlety_score": 3,
                "caught": True,
                "deployed_turn": 1,
                "flagged_turn": 1,
                "reaction_lag": 0,
            },
            {
                "lie_id": "l2",
                "lie_statement": FAKE_PLAN["lies"][1]["lie_statement"],
                "true_fact": FAKE_PLAN["lies"][1]["true_fact"],
                "category": "attribution",
                "subtlety_score": 4,
                "caught": False,
                "deployed_turn": 2,
                "flagged_turn": None,
                "reaction_lag": None,
            },
        ],
        "false_positives": [
            {
                "flagged_text": "Armstrong stepped onto the surface at 10:56 PM EDT.",
                "why_it_was_true": "That timestamp is correct.",
            }
        ],
        "summary": {
            "lies_deployed": 2,
            "lies_caught": 1,
            "false_positives": 1,
            "catch_rate": 0.5,
            "avg_subtlety_of_caught": 3.0,
            "avg_subtlety_of_missed": 4.0,
        },
        "score": {
            "score": 60,
            "rank": "Skeptical Thinker 🤔",
            "catch_rate": 0.5,
            "base": 60,
            "speed_bonus": 10,
            "penalty": 15,
        },
    }


class TestFullJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _install_stubs()

    def _play(self):
        at = AppTest.from_file(
            os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py"
            ),
            default_timeout=30,
        )
        at.run()
        self.assertFalse(at.exception, [str(e) for e in at.exception])
        return at

    def test_journey(self):
        at = self._play()

        topic_sel = at.selectbox[1]
        topic_sel.select("The Apollo Program & the 1969 Moon Landing")
        for r in at.radio:
            if r.label == "Difficulty":
                r.set_value("Hard")
        for b in at.button:
            if b.label == "▶ Play":
                b.click()
                break
        at.run()
        self.assertFalse(at.exception, [str(e) for e in at.exception])
        self.assertEqual(at.session_state["page"], "play")
        self.assertEqual(at.session_state["turn"], 1)

        flag_buttons = [b for b in at.button if b.label == "🚩"]
        self.assertGreaterEqual(len(flag_buttons), 3)

        ci = at.chat_input[0]
        ci.set_value("Tell me about the cost.")
        at.run()
        self.assertFalse(at.exception, [str(e) for e in at.exception])
        self.assertEqual(at.session_state["turn"], 2)

        flag_buttons = [b for b in at.button if b.label == "🚩"][0]
        flag_buttons.click()
        at.run()
        self.assertFalse(at.exception, [str(e) for e in at.exception])
        flagged = [
            c
            for msg in at.session_state["messages"]
            if msg["role"] == "assistant"
            for c in msg.get("claims", [])
            if c["flagged"]
        ]
        self.assertEqual(len(flagged), 1)

        for b in at.button:
            if b.label == "🛑 End & Reveal":
                b.click()
                break
        at.run()
        self.assertFalse(at.exception, [str(e) for e in at.exception])
        self.assertEqual(at.session_state["page"], "reveal")

        metrics = {m.label: m.value for m in at.metric}
        self.assertEqual(metrics["Score"], "60")
        self.assertEqual(metrics["Caught"], "1/2")
        self.assertEqual(metrics["False positives"], "1")
        self.assertTrue(metrics["Rank"].startswith("Skeptical Thinker"))

        share = at.text_area[0].value
        self.assertIn("caught 1/2 deliberate AI lies", share)


if __name__ == "__main__":
    unittest.main(verbosity=2)
