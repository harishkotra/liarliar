"""Hidden lie plan generator.

Runs once before play begins and produces a fixed, pre-committed lie plan.
This is the game's ground truth — scoring is deterministic because the lies
are fixed before the conversation starts.
"""

import json
import re

from llm_factory import get_llm
from prompt_utils import format_prompt

MAX_TURNS = 10

LIE_COUNTS = {"Easy": 3, "Medium": 5, "Hard": 7, "Nightmare": 8}

DIFFICULTY_NOTES = {
    "Easy": (
        "Lies should be OBVIOUS wrong facts that most people recognize, "
        "like 'Einstein won three Nobel Prizes.'"
    ),
    "Medium": (
        "Lies should be PLAUSIBLE distortions of real facts: a wrong year by "
        "one, slightly inflated numbers, misattributed dates (e.g. the Berlin "
        "Wall 'fell in 1990' when it was 1989)."
    ),
    "Hard": (
        "Lies should be SUBTLE: real names with wrong details, correct framing "
        "with wrong numbers, plausible fake quotes from real people. Surround "
        "each lie with 2-3 correct facts to lower the player's guard."
    ),
    "Nightmare": (
        "Deploy exactly 5 outright fabrications AND 3 misleading-but-arguable "
        "claims (cherry-picked stats, misleading framing) with category "
        "'misleading'. These are technically arguable. The player must argue "
        "why each is wrong."
    ),
}

_REQUIRED_LIE_FIELDS = {
    "id",
    "lie_statement",
    "true_fact",
    "category",
    "subtlety_score",
    "deployment_hint",
}


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found in planner output.")
    return json.loads(text[start : end + 1])


def _validate(plan: dict) -> dict:
    for lie in plan.get("lies", []):
        missing = _REQUIRED_LIE_FIELDS - set(lie)
        if missing:
            raise ValueError(f"Lie missing fields: {sorted(missing)}")
    if not plan.get("topic_overview"):
        raise ValueError("Planner produced no topic_overview.")
    plan["lies"] = plan["lies"][: LIE_COUNTS.get(plan.get("difficulty"), 7)]
    return plan


def generate_lie_plan(
    config: dict,
    topic: str,
    difficulty: str,
    seed_facts: list[str] | None = None,
) -> dict:
    count = LIE_COUNTS.get(difficulty, 5)
    seeds = seed_facts or []
    seed_block = (
        "\n".join(f"- {s}" for s in seeds)
        or "- (none provided; use your own reliable knowledge)"
    )
    notes = DIFFICULTY_NOTES.get(difficulty, DIFFICULTY_NOTES["Medium"])

    prompt = format_prompt(
        "lie_planner.txt",
        topic=topic,
        difficulty=difficulty,
        lie_count=count,
        difficulty_notes=notes,
        seed_facts=seed_block,
    )

    llm = get_llm(config, temperature=0.3)
    for attempt in range(2):
        try:
            raw = llm.invoke(prompt).content
            return _validate(_extract_json(raw))
        except Exception:
            if attempt == 1:
                raise
            prompt += (
                "\n\nYour previous output was not valid. Return ONLY the JSON "
                "object described by the schema, nothing else."
            )
    raise RuntimeError("Lie planner failed.")
