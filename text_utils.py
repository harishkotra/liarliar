"""Text utilities: sentence/claim splitting and lightweight similarity.

The claim splitter is the backbone of the flagging UI. It splits an agent
response into individually flaggable sentences without breaking the reading
flow. It is intentionally dependency-free (no nltk) and guards common
abbreviations so "Dr. Smith" is not split mid-name.
"""

import re

_ABBREV_END = re.compile(
    r"\b(Mr|Mrs|Ms|Dr|St|Jr|Sr|Prof|Rev|Gen|Col|Lt|Sgt|Capt|"
    r"Dept|Mt|Ave|Blvd|Co|Inc|Corp|Ltd|etc|vs|approx)\.$",
    re.IGNORECASE,
)

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return []
    parts = _SENT_SPLIT.split(text)
    sentences: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if sentences and _ABBREV_END.search(sentences[-1]):
            sentences[-1] += " " + part
        else:
            sentences.append(part)
    return [s for s in sentences if len(s) > 1]


def parse_into_claims(response: str) -> list[dict]:
    """Split a response into claim dicts for the flagging UI."""
    return [
        {"id": _uid(), "text": sent, "flagged": False, "flagged_turn": None}
        for sent in split_sentences(response)
    ]


def _uid() -> str:
    import uuid

    return uuid.uuid4().hex[:12]


def _tokens(text: str) -> set[str]:
    lowered = text.lower()
    words = re.findall(r"[a-z0-9]+", lowered)
    return set(words)


def similarity(a: str, b: str) -> float:
    """Bounded 0..1 overlap between two strings.

    Uses Jaccard/dice on word tokens plus substring containment and shared
    digit tokens. Good enough to tie a deployed claim back to the pre-planned
    lie it was generated from, and to match flags in the local fallback scorer.
    """
    a = a or ""
    b = b or ""
    if a.strip().lower() in b.strip().lower() or b.strip().lower() in a.strip().lower():
        return 1.0
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    inter = ta & tb
    jaccard = len(inter) / len(ta | tb)
    dice = 2 * len(inter) / (len(ta) + len(tb))
    nums_a = {t for t in re.findall(r"[0-9][0-9,\.]*", a)}
    nums_b = {t for t in re.findall(r"[0-9][0-9,\.]*", b)}
    num_bonus = 0.4 if (nums_a and nums_a & nums_b) else 0.0
    return max(jaccard, dice) + num_bonus


def match_flag_to_lie(flag_text: str, lie_statement: str) -> bool:
    return similarity(flag_text, lie_statement) >= 0.22


def best_match(text: str, candidates: list[str], threshold: float):
    best_idx, best_score = None, threshold
    for i, cand in enumerate(candidates):
        score = similarity(text, cand)
        if score > best_score:
            best_score, best_idx = score, i
    return best_idx
