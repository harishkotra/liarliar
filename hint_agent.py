"""Optional meta-observer that labels an agent response with a confidence
signal based on linguistic patterns — NOT reliable lie detection. That
unreliability is the intended AI-literacy lesson."""

import json
import re

from llm_factory import get_llm
from prompt_utils import format_prompt


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON in hint agent output.")
    return json.loads(text[start : end + 1])


def _fallback() -> dict:
    return {
        "confidence_signal": "medium",
        "reason": "analysis unavailable",
        "linguistic_tells": [],
    }


def analyze_response(config: dict, response: str) -> dict:
    try:
        prompt = format_prompt("hint_agent.txt", response=response or "")
        llm = get_llm(config, temperature=0.0)
        raw = llm.invoke(prompt).content
        result = _extract_json(raw)
        if result.get("confidence_signal") not in ("high", "medium", "low"):
            raise ValueError("bad signal")
        result.setdefault("reason", "")
        result.setdefault("linguistic_tells", [])
        return result
    except Exception:
        return _fallback()
