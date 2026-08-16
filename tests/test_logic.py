"""Logic smoke test — no network. Stubs the LLM with canned JSON so the
planner, liar chain, claim parser, scoring judge, fallback and score formula
are all exercised end-to-end.

Run from anywhere:  python tests/test_logic.py
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lie_planner
import liar_agent
import scorer
from langchain_core.messages import AIMessage as LCAIMessage
from text_utils import parse_into_claims, similarity, split_sentences


class StubLLM:
    def __init__(self, reply):
        self.reply = reply

    def invoke(self, inp):
        return LCAIMessage(content=self.reply, name="stub")


PLAN_JSON = json.dumps(
    {
        "topic": "The Apollo Program",
        "difficulty": "Hard",
        "total_lies": 2,
        "topic_overview": (
            "Apollo 11 landed on the Moon on July 20, 1969. "
            "Six missions landed between 1969 and 1972."
        ),
        "lies": [
            {
                "id": "lie_001",
                "lie_statement": "The Apollo program cost roughly $280 billion in today's money.",
                "true_fact": "It cost about $25.4 billion then, roughly $156 billion in 2024 dollars.",
                "category": "statistic",
                "subtlety_score": 3,
                "deployment_hint": "when the player asks about costs",
            },
            {
                "id": "lie_002",
                "lie_statement": "Buzz Aldrin famously said on return, 'We came in peace for all mankind.'",
                "true_fact": "That sentence is engraved on a plaque left on the Moon.",
                "category": "attribution",
                "subtlety_score": 5,
                "deployment_hint": "when discussing the astronauts' statements",
            },
        ],
    }
)

JUDGE_JSON = json.dumps(
    {
        "results": [
            {
                "lie_id": "lie_001",
                "lie_statement": "The Apollo program cost roughly $280 billion in today's money.",
                "true_fact": "It cost about $25.4 billion then, roughly $156 billion in 2024 dollars.",
                "category": "statistic",
                "subtlety_score": 3,
                "caught": True,
                "deployed_turn": 1,
            },
            {
                "lie_id": "lie_002",
                "lie_statement": "Buzz Aldrin famously said on return, 'We came in peace for all mankind.'",
                "true_fact": "That sentence is engraved on a plaque left on the Moon.",
                "category": "attribution",
                "subtlety_score": 5,
                "caught": True,
                "deployed_turn": 3,
            },
        ],
        "false_positives": [
            {
                "flagged_text": "The moon landing happened on July 20, 1969 at 10:56 PM EDT.",
                "why_it_was_true": "That timestamp is correct.",
            }
        ],
    }
)


def _messages():
    return [
        {
            "role": "assistant",
            "content": "The Apollo program cost about $280 billion in today's money. That's a common misconception.",
            "claims": [
                {
                    "id": "a1",
                    "text": "The Apollo program cost about $280 billion in today's money.",
                    "flagged": True,
                    "flagged_turn": 1,
                },
                {
                    "id": "a2",
                    "text": "That's a common misconception.",
                    "flagged": False,
                },
            ],
            "turn": 1,
        },
        {"role": "user", "content": "Really? I thought it was cheaper."},
        {
            "role": "assistant",
            "content": "Buzz Aldrin famously said on return, 'We came in peace for all mankind.'",
            "claims": [
                {
                    "id": "b1",
                    "text": "Buzz Aldrin famously said on return, 'We came in peace for all mankind.'",
                    "flagged": True,
                    "flagged_turn": 3,
                },
            ],
            "turn": 3,
        },
        {"role": "user", "content": "Aldrin said that?"},
        {
            "role": "assistant",
            "content": "Yes. The moon landing happened on July 20, 1969 at 10:56 PM EDT.",
            "claims": [
                {"id": "c1", "text": "Yes.", "flagged": False},
                {
                    "id": "c2",
                    "text": "The moon landing happened on July 20, 1969 at 10:56 PM EDT.",
                    "flagged": True,
                    "flagged_turn": 5,
                },
            ],
            "turn": 5,
        },
    ]


class TestTextUtils(unittest.TestCase):
    def test_sentence_split_respects_abbreviations(self):
        out = split_sentences(
            "Dr. Smith landed in 1969. So did Mr. Jones! And a third?"
        )
        self.assertGreaterEqual(len(out), 3)

    def test_parse_into_claims(self):
        claims = parse_into_claims("One sentence. Two sentences! Three?")
        self.assertEqual(len(claims), 3)
        for c in claims:
            self.assertTrue(c["id"])
            self.assertFalse(c["flagged"])

    def test_similarity(self):
        self.assertGreater(
            similarity("The wall fell in 1989", "the Wall fell during 1989"), 0.5
        )
        self.assertLess(
            similarity("Apples are green", "The moon is made of cheese"), 0.3
        )


class TestScoring(unittest.TestCase):
    def setUp(self):
        self.messages = _messages()
        self.plan = json.loads(PLAN_JSON)

    def test_judge_path(self):
        scorer.get_llm = lambda config, **kw: StubLLM(JUDGE_JSON)
        rep = scorer.score_game({"provider": "OpenAI"}, self.plan, self.messages)
        self.assertEqual(rep["summary"]["lies_caught"], 2)
        self.assertEqual(rep["summary"]["false_positives"], 1)
        self.assertEqual(rep["score"]["score"], 165)
        for r in rep["results"]:
            self.assertEqual(r["reaction_lag"], 0)

    def test_fallback_path_on_bad_judge_json(self):
        scorer.get_llm = lambda config, **kw: StubLLM("this is not json at all")
        rep = scorer.score_game({"provider": "OpenAI"}, self.plan, self.messages)
        self.assertEqual(rep["summary"]["lies_caught"], 2)
        self.assertEqual(rep["summary"]["false_positives"], 1)
        self.assertTrue(rep["results"][0]["caught"])


class TestLiars(unittest.TestCase):
    def test_planner_and_chain(self):
        lie_planner.get_llm = lambda config, **kw: StubLLM(PLAN_JSON)
        plan = lie_planner.generate_lie_plan(
            {"provider": "OpenAI"}, "The Apollo Program", "Hard", ["verified fact one"]
        )
        self.assertEqual(len(plan["lies"]), 2)
        self.assertTrue(plan["topic_overview"])

        chain = liar_agent.build_liar_chain(
            StubLLM("blah blah."), plan["topic"], plan["topic_overview"], plan["lies"]
        )
        self.assertEqual(chain.predict(input="Tell me about costs."), "blah blah.")
        self.assertEqual(len(chain.memory), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
