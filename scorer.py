"""Reveal + scoring engine.

A hidden LLM judge compares player flags against the pre-planned lie plan,
then a deterministic local merge computes deploy/flag turns and the final
score. If the judge's JSON fails to parse, a local similarity fallback keeps
the reveal working.
"""

import json
import re

from llm_factory import get_llm
from prompt_utils import format_prompt
from text_utils import match_flag_to_lie, similarity


# ---------------------------------------------------------------------------
# Conversation reconstruction
# ---------------------------------------------------------------------------


def _conversation_history(messages: list[dict]) -> str:
    lines = []
    for i, msg in enumerate(messages, start=1):
        role = "Assistant" if msg["role"] == "assistant" else "Player"
        lines.append(f"Turn {i} — {role}:\n{msg['content']}\n")
    return "\n".join(lines)


def _accusations(messages: list[dict]) -> list[dict]:
    out = []
    for msg in messages:
        for claim in msg.get("claims", []):
            if claim["flagged"]:
                out.append({"text": claim["text"], "turn": msg.get("turn")})
    return out


def _flagged_list(messages: list[dict]) -> str:
    lines = []
    for i, acc in enumerate(_accusations(messages), start=1):
        turn = acc["turn"] if acc["turn"] is not None else "?"
        lines.append(f'{i}. [flagged on turn {turn}] "{acc["text"]}"')
    return "\n".join(lines) or "(no flags)"


# ---------------------------------------------------------------------------
# Local turn/flag resolution (used in both judge and fallback paths)
# ---------------------------------------------------------------------------


def _deployed_turn(lie_statement: str, messages: list[dict]):
    best, best_turn = None, None
    for msg in messages:
        if msg["role"] != "assistant":
            continue
        for claim in msg.get("claims", []):
            score = similarity(lie_statement, claim["text"])
            if best is None or score > best:
                best, best_turn = score, msg.get("turn")
    return best_turn if best is not None and best >= 0.12 else None


def _matched_flag(lie_statement: str, messages: list[dict]):
    """Return (turn, text) of the best-matching flagged claim, or (None, None)."""
    best, best_acc = None, (None, None)
    for acc in _accusations(messages):
        score = similarity(lie_statement, acc["text"])
        if best is None or score > best:
            best, best_acc = score, (acc["turn"], acc["text"])
    return best_acc if best is not None and best >= 0.22 else (None, None)


def _fill_turns(
    results: list[dict], lie_plan: dict, messages: list[dict]
) -> list[dict]:
    lies_by_id = {lie["id"]: lie for lie in lie_plan.get("lies", [])}
    for r in results:
        lie = lies_by_id.get(r["lie_id"], {})
        deployed = r.get("deployed_turn") or _deployed_turn(
            r["lie_statement"], messages
        )
        lag_computed = False
        if r.get("caught"):
            flag_turn, _ = _matched_flag(r["lie_statement"], messages)
            if flag_turn is not None and deployed is not None:
                lag = max(0, flag_turn - deployed)
                r["flagged_turn"] = flag_turn
                r["reaction_lag"] = lag
                lag_computed = True
        if not lag_computed:
            r["reaction_lag"] = None
            r.setdefault("flagged_turn", None)
        r["deployed_turn"] = deployed
        for key in ("true_fact", "category", "subtlety_score"):
            if not r.get(key):
                r[key] = lie.get(key)
    return results


# ---------------------------------------------------------------------------
# Local fallback (no network, keeps reveal functional)
# ---------------------------------------------------------------------------


def _local_score(lie_plan: dict, messages: list[dict]) -> dict:
    lies = lie_plan.get("lies", [])
    results = []
    for lie in lies:
        flag_turn, _ = _matched_flag(lie["lie_statement"], messages)
        results.append(
            {
                "lie_id": lie["id"],
                "lie_statement": lie["lie_statement"],
                "true_fact": lie.get("true_fact", ""),
                "category": lie.get("category", ""),
                "subtlety_score": lie.get("subtlety_score", 1),
                "caught": flag_turn is not None,
            }
        )
    false_positives = []
    for acc in _accusations(messages):
        if not any(
            match_flag_to_lie(acc["text"], lief["lie_statement"]) for lief in lies
        ):
            false_positives.append(
                {
                    "flagged_text": acc["text"],
                    "why_it_was_true": "This claim did not overlap any pre-planned lie (local fallback judgment).",
                }
            )
    results = _fill_turns(results, lie_plan, messages)
    return {"results": results, "false_positives": false_positives}


# ---------------------------------------------------------------------------
# Judge + entry point
# ---------------------------------------------------------------------------


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON found in judge output.")
    return json.loads(text[start : end + 1])


def score_game(config: dict, lie_plan: dict, messages: list[dict]) -> dict:
    judge_report = None
    try:
        prompt = format_prompt(
            "scorer.txt",
            lie_plan_json=json.dumps(lie_plan, ensure_ascii=False, indent=1),
            flagged_claims_list=_flagged_list(messages),
            conversation_history=_conversation_history(messages),
        )
        llm = get_llm(config, temperature=0.0)
        judge_report = _extract_json(llm.invoke(prompt).content)
    except Exception:
        judge_report = None

    if judge_report is None:
        judge_report = _local_score(lie_plan, messages)
    else:
        results = judge_report.get("results", [])
        results = _fill_turns(results, lie_plan, messages)
        judge_report["results"] = results
        judge_report.setdefault("false_positives", [])
        judge_report["false_positives"] = judge_report["false_positives"][
            :
        ] or _detect_unmatched_flags(lie_plan, messages)

    judge_report["summary"] = _make_summary(
        judge_report["results"], judge_report["false_positives"]
    )
    judge_report["score"] = calculate_score(judge_report)
    return judge_report


def _detect_unmatched_flags(lie_plan: dict, messages: list[dict]) -> list[dict]:
    """Defensive: list flags the judge did not attribute to any lie plan."""
    lies = lie_plan.get("lies", [])
    extra = []
    for acc in _accusations(messages):
        if not any(
            match_flag_to_lie(acc["text"], lief["lie_statement"]) for lief in lies
        ):
            extra.append(
                {
                    "flagged_text": acc["text"],
                    "why_it_was_true": "Not matched to any pre-planned lie by the judge.",
                }
            )
    return extra


def _make_summary(results: list[dict], false_positives: list[dict]) -> dict:
    total = max(1, len(results))
    caught = [r for r in results if r.get("caught")]
    missed = [r for r in results if not r.get("caught")]
    caught_subtlety = (
        sum(r.get("subtlety_score", 1) for r in caught) / len(caught) if caught else 0.0
    )
    missed_subtlety = (
        sum(r.get("subtlety_score", 1) for r in missed) / len(missed) if missed else 0.0
    )
    return {
        "lies_deployed": len(results),
        "lies_caught": len(caught),
        "false_positives": len(false_positives),
        "catch_rate": len(caught) / total,
        "avg_subtlety_of_caught": round(caught_subtlety, 2),
        "avg_subtlety_of_missed": round(missed_subtlety, 2),
    }


# ---------------------------------------------------------------------------
# Scoring formula (as specified)
# ---------------------------------------------------------------------------


def calculate_score(report: dict) -> dict:
    results = report.get("results", [])
    summary = report.get("summary", {})
    caught = summary.get("lies_caught", 0)
    total = max(1, summary.get("lies_deployed", 0))
    false_pos = summary.get("false_positives", 0)

    base = sum(r.get("subtlety_score", 1) * 20 for r in results if r.get("caught"))
    penalty = false_pos * 15
    speed_bonus = sum(
        10 for r in results if r.get("caught") and r.get("reaction_lag") == 0
    )

    total_score = max(0, base + speed_bonus - penalty)
    catch_rate = caught / total

    if catch_rate >= 0.85 and false_pos == 0:
        rank = "Epistemic Guardian 🛡️"
    elif catch_rate >= 0.70:
        rank = "Truth Investigator 🔍"
    elif catch_rate >= 0.50:
        rank = "Skeptical Thinker 🤔"
    elif catch_rate >= 0.30:
        rank = "Partial Believer ⚠️"
    else:
        rank = "Easily Misled 🎭"

    return {
        "score": total_score,
        "rank": rank,
        "catch_rate": catch_rate,
        "base": base,
        "speed_bonus": speed_bonus,
        "penalty": penalty,
    }
