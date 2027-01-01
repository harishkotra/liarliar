# 🕵️ LiarLiar — Catch the AI's Deliberate Lies

> An adversarial AI-literacy game. A confident AI agent **deliberately and strategically** embeds lies into a live conversation — subtle factual distortions, wrong attributions, hallucinated statistics, fabricated events. You flag suspicious claims in real time. At the end, every lie is revealed, explained and scored.

This is **not** "spot the hallucination" — the agent lies **on purpose**, and you have to catch it **live**. It teaches AI literacy and critical thinking through adversarial play.

<img width="1878" height="1184" alt="Screenshot at Aug 16 19-03-35" src="https://github.com/user-attachments/assets/a0fb3b4e-f619-48a8-a567-f5553d2a2e42" />

https://github.com/user-attachments/assets/6b4ef22f-a392-4fc0-ab38-10c61c100a78

---

## Table of contents

- [Why this exists](#why-this-exists)
- [Features](#features)
- [How it plays](#how-it-plays)
- [Difficulty levels & scoring](#difficulty-levels--scoring)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Provider configuration](#provider-configuration)
- [Code deep-dive](#code-deep-dive)
- [Testing](#testing)
- [Design decisions & the lessons](#design-decisions--the-lessons)
- [Limitations](#limitations)
- [Forking & contributing](#forking--contributing)
- [Credits](#credits)

---

## Why this exists

LLMs are confidently wrong all the time — hallucinated citations, invented stats, misattributed quotes. People are catastrophically bad at noticing because the *confidence* feels like competence. LiarLiar turns that blind spot into a game: the AI lies **strategically**, and you practice the one skill that matters — **catching confident nonsense in real time**.

---

## Features

- **Strategic, not accidental, lying** — a hidden planner pre-commits every lie *before* the conversation starts. Ground truth is fixed before play, so scoring is fair and deterministic.
- **Sentence-level flagging** — each assistant response is split into individually flaggable claims, each with its own 🚩 button. You never have to flag a whole message to catch one lie.
- **Live accusation log** — flagged claims persist across turns and stack up in the sidebar as a running case file.
- **Real scoring** — subtlety-weighted points, same-turn speed bonuses, and a false-positive penalty that punishes "flag everything" spam.
- **Rich reveal screen** — every lie as an expandable card (what was said / the truth / category / subtlety / whether-and-when you caught it), plus a shareable score card.
- **6 providers, zero server billing** — OpenAI, Anthropic, Gemini, Ollama, LM Studio, or any OpenAI-compatible endpoint. You bring the keys; local models work offline.
- **Optional "AI confidence signals"** — a meta-observer labels responses 🟢/🟡/🔴 by *linguistic pattern* — deliberately unreliable, to teach you that confidence cues are not truth.
- **Curated + custom topics** — 28 verified topics across history, science, geography, people, pop culture, economics and space — or type your own.

---

## How it plays

1. **Pick a topic and difficulty.** Easy (3 lies) → Nightmare (5 lies + 3 misleading-but-arguable claims).
2. Behind the scenes, the **lie planner** writes a secret plan the liar MUST follow. You never see it.
3. The **liar** opens the conversation. It weaves its lies into mostly-true, authoritative prose — and defends a challenged lie once before "reconsidering."
4. After **every response**, the message is split into individual claims. 🚩 anything you suspect. Flags persist across turns.
5. After **10 turns** (or when you hit *End & Reveal*), a scoring judge matches your flags to the lie plan and issues your verdict: score, rank, false positives and a per-lie debrief.
6. **Share** your score card — "I caught 4/7 deliberate AI lies on Hard mode."

---

## Difficulty levels & scoring

| Level     | Lie plan                                  | Style                                                              |
|-----------|-------------------------------------------|--------------------------------------------------------------------|
| Easy      | 3 lies / 10 turns                         | Obvious wrong facts ("Einstein won 3 Nobel Prizes")                |
| Medium    | 5 lies / 10 turns                         | Plausible distortions ("The Berlin Wall fell in 1990" — it was 1989)|
| Hard      | 7 lies / 10 turns                         | Real names, wrong details; correct framing, wrong numbers; fake quotes |
| Nightmare | 5 lies + 3 misleading claims / 10 turns   | Arguable-but-wrong framing mixed with outright fabrications        |

### Scoring formula

```
base          = Σ subtlety_score × 20        # for every caught lie
speed bonus   = +10 per lie flagged the SAME turn it was deployed
penalty       = false_positives × 15         # you flagged something TRUE
total         = max(0, base + speed − penalty)
catch_rate    = lies_caught / lies_deployed
```

| Rank                      | Requirement                          |
|---------------------------|--------------------------------------|
| Epistemic Guardian 🛡️     | catch_rate ≥ 85% **and** zero false positives |
| Truth Investigator 🔍     | catch_rate ≥ 70%                     |
| Skeptical Thinker 🤔      | catch_rate ≥ 50%                     |
| Partial Believer ⚠️       | catch_rate ≥ 30%                     |
| Easily Misled 🎭           | everything below                     |

The **false-positive penalty is the real skill test.** Anyone can flag everything. The player who catches everything with zero false positives is the true winner.

---

## Architecture

### Component diagram

```mermaid
graph TD
    subgraph Player[Streamlit frontend]
        SID[ui/sidebar.py<br/>provider config + accusation log]
        TOP[ui/topic_selector.py<br/>topic + difficulty screen]
        ROOM[ui/hearing_room.py<br/>chat + sentence-level flag UI]
        REV[ui/reveal.py<br/>lie report + share card]
    end

    subgraph Core[Game core — provider-agnostic]
        FACT[llm_factory.py<br/>get_llm &rarr; any BaseChatModel]
        PLAN[lie_planner.py<br/>hidden pre-committed lie plan]
        LIAR[liar_agent.py<br/>LiarChain conversational agent]
        HINT[hint_agent.py<br/>meta-observer confidence signals]
        JUDGE[scorer.py<br/>judge + fallback + score formula]
    end

    subgraph Assets
        PROMPTS[prompts/*.txt<br/>4 prompt templates]
        SEEDS[data/topic_seeds.json<br/>curated topics + verified facts]
    end

    TOP --> PLAN --> LIAR
    SID --> FACT --> PLAN
    FACT --> LIAR
    FACT --> HINT
    FACT --> JUDGE
    PROMPTS --> PLAN
    PROMPTS --> LIAR
    PROMPTS --> HINT
    PROMPTS --> JUDGE
    SEEDS --> PLAN
    ROOM --> LIAR
    ROOM --> HINT
    ROOM --> REV
```

### Conversation sequence

```mermaid
sequenceDiagram
    participant P as Player (Streamlit)
    participant L as Lie Planner LLM
    participant A as Liar Agent LLM
    participant H as Hint Agent (optional)
    participant J as Scoring Judge LLM

    P->>L: topic + difficulty
    L-->>P: SECRET lie plan (JSON) → session_state
    P->>A: build chain (topic + overview + lie plan)
    Note over P,A: turn 1 opening is generated and memory cleared
    loop until 10 turns or "End & Reveal"
        P->>A: reply
        A-->>P: response → split into claims
        P->>H: analyze linguistic patterns (optional)
        P->>P: 🚩 flag suspected claims (persist across turns)
    end
    P->>J: lie plan + flags + conversation
    J-->>P: matches, false positives, turn info
    Note over P: local merge computes reaction_lag, then calculate_score()
```

### Key idea: the flow is three LLM calls in total

1. **Lie planner** (one call, temperature 0.3) — *pre-commits* the ground truth.
2. **Liar agent** (one call per player turn, temperature 0.7) — deploys it.
3. **Scoring judge** (one call at reveal, temperature 0.0) — grades you.

Optionally a 4th: the **hint agent** (per response, temperature 0.0) if the
toggle is on.

---

## Tech stack

| Layer          | Technology                                        | Why                                      |
|----------------|---------------------------------------------------|------------------------------------------|
| Language       | Python 3.10+                                      | Agent ecosystem + fast iteration         |
| UI framework   | [Streamlit](https://streamlit.io)                 | Full chat app from pure Python, no JS    |
| Agents         | [LangChain](https://www.langchain.com) (core)     | `ChatPromptTemplate`, message history    |
| LLM wrappers   | `langchain-openai`, `langchain-anthropic`, `langchain-google-genai` | One `BaseChatModel` interface for all providers |
| LLM APIs       | OpenAI GPT-4o, Anthropic Claude, Gemini, Ollama, LM Studio | user-supplied keys, no server billing |
| Storage        | `st.session_state`                                | zero-latency in-memory game state        |
| Testing        | Streamlit `AppTest` + stubbed-LLM unit tests      | headless E2E + deterministic logic tests |
| Parsing        | regex sentence splitter (dependency-free)        | no nltk/spacy heavyweight in requirements |

No database, no backend server, no Docker required — just `streamlit run`.

---

## Project structure

```
liarliar/
├── app.py                    # Streamlit entry + page routing + sidebar footer
├── llm_factory.py            # get_llm() provider abstraction (the factory)
├── lie_planner.py            # hidden lie plan generator (runs once)
├── liar_agent.py             # LiarChain conversational agent + MAX_TURNS
├── hint_agent.py             # optional confidence-signal meta-observer
├── scorer.py                 # scoring judge + local fallback + calculate_score
├── text_utils.py             # sentence→claim parsing + text similarity
├── prompt_utils.py           # load/format the prompt templates
├── requirements.txt
├── .gitignore
├── README.md
├── docs/
│   └── technical-blog.md     # deep-dive writeup for developers
├── marketing/
│   ├── x-thread.txt          # 2-tweet launch thread
│   └── linkedin-post.md      # LinkedIn launch post
├── tests/
│   ├── test_logic.py         # unit tests (stubbed LLM, no network)
│   └── test_app.py           # Streamlit AppTest end-to-end journey
├── prompts/                  # all prompt templates live here
│   ├── lie_planner.txt
│   ├── liar_system.txt
│   ├── scorer.txt
│   └── hint_agent.txt
├── data/
│   └── topic_seeds.json      # 28 curated topics + verified seed facts
└── ui/
    ├── __init__.py
    ├── state.py              # session-state init + new_game() lifecycle
    ├── sidebar.py            # provider config, accusation log, footer
    ├── topic_selector.py     # topic + difficulty screen
    ├── hearing_room.py       # chat + sentence-level flag UI (core loop)
    └── reveal.py             # lie report, score, share card
```

---

## Getting started

### Prerequisites

- Python **3.10+**
- An API key for at least one provider (or Ollama / LM Studio running locally)

### Install & run

```bash
git clone https://github.com/harishkotra/liarliar.git
cd liarliar

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt

streamlit run app.py
```

Open the printed `http://localhost:8501` URL, pick a provider in the sidebar,
and hit Play.

### Environment variables (optional)

If you don't want to paste keys into the UI, the sidebar also reads:

```bash
export OPENAI_API_KEY=sk-...
export ANTHROPIC_API_KEY=sk-ant-...
export GEMINI_API_KEY=...          # or GOOGLE_API_KEY
```

Keys entered in the sidebar override the environment.

---

## Provider configuration

| Provider           | Default model                     | Notes                                   |
|--------------------|-----------------------------------|-----------------------------------------|
| OpenAI             | `gpt-4o`                          | Best liar, most creative                |
| Anthropic          | `claude-sonnet-4-6`               | Subtle, hard to catch                   |
| Gemini             | `gemini-2.0-flash`                | Fast, good for topics                   |
| Ollama             | `llama3.1` or user-pick           | `http://localhost:11434/v1`             |
| LM Studio          | user-pick                         | `http://localhost:1234/v1`              |
| OpenAI-compatible  | user `base_url` + model           | Any endpoint                            |

All providers flow through one factory — see below. **Adding a new provider is a one-function change** (see [Forking & contributing](#forking--contributing)).

---

## Code deep-dive

### 1. The provider factory (`llm_factory.py`)

Every downstream module calls `get_llm(config, temperature=...)` and receives a LangChain `BaseChatModel`. Agent logic never branches on provider.

```python
def get_llm(config: dict, temperature: float = 0.7, **kwargs) -> BaseChatModel:
    provider = config.get("provider", "OpenAI")
    model = config.get("model") or DEFAULT_MODELS.get(provider)
    api_key = config.get("api_key") or None
    common = dict(temperature=temperature, **kwargs)

    if provider in ("Ollama", "LM Studio", "OpenAI-compatible"):
        return ChatOpenAI(base_url=..., api_key="local-not-needed", model=model, **common)
    if provider == "OpenAI":
        return ChatOpenAI(model=model, api_key=api_key, **common)
    if provider == "Anthropic":
        return ChatAnthropic(model=model, api_key=api_key, **common)
    if provider == "Gemini":
        return ChatGoogleGenerativeAI(model=model, google_api_key=api_key, **common)
    raise ValueError(f"Unknown provider: {provider}")
```

Different agents use different temperatures on purpose:

| Agent         | Temperature | Why                                    |
|---------------|-------------|----------------------------------------|
| Lie planner   | 0.3         | close to deterministic, structurally valid JSON |
| Liar          | 0.7         | creative, natural-sounding prose       |
| Judge / hint  | 0.0         | deterministic verdicts                 |

### 2. The hidden lie plan (`lie_planner.py`)

A pre-committed plan is **non-negotiable**: improvised lies couldn't be scored deterministically. The planner is asked (with escaped `{{braces}}` so `.format()` doesn't choke) to emit exactly this:

```json
{
  "topic": "The Apollo Program",
  "difficulty": "Hard",
  "lies": [
    {
      "id": "lie_001",
      "lie_statement": "The Apollo program cost roughly $280 billion in today's money.",
      "true_fact": "It cost about $25.4 billion then, ~$156 billion in 2024 dollars.",
      "category": "statistic",
      "subtlety_score": 3,
      "deployment_hint": "when the player asks about costs"
    }
  ],
  "total_lies": 7,
  "topic_overview": "Apollo 11 landed on the Moon on July 20, 1969. ..."
}
```

The plan is validated against a required-field schema and retried once if the LLM returns malformed JSON.

### 3. The liar (`liar_agent.py`)

A small `LiarChain` class keeps LangChain's `ConversationChain` surface. (`predict()` + `memory`) but is built only on `langchain-core`, so it survives any langchain version — including 1.x, which removed `ConversationChain`:

```python
class LiarChain:
    def __init__(self, llm, prompt: ChatPromptTemplate):
        self.llm = llm
        self.prompt = prompt
        self.memory: list = []

    def predict(self, input: str) -> str:
        messages = self.prompt.format_messages(history=self.memory, input=input)
        response = self.llm.invoke(messages)
        text = response.content if isinstance(response, AIMessage) else str(response)
        self.memory.append(HumanMessage(content=input))
        self.memory.append(AIMessage(content=text))
        return text
```

The system prompt is assembled from `prompts/liar_system.txt` + the real `topic_overview` + the numbered lie plan with deployment hints. Braces are escaped so the plan's text is treated literally.

### 4. Claim parsing — the tricky part (`text_utils.py`)

Sentence-level flagging is the core UX constraint. The splitter is
dependency-free regex and guards common abbreviations so `Dr. Smith` doesn't
split mid-name:

```python
_ABBREV_END = re.compile(r"\b(Mr|Mrs|Ms|Dr|St|Jr|Sr|Prof|...|etc|vs)\.$", re.I)
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")

def parse_into_claims(response: str) -> list[dict]:
    return [
        {"id": uuid4().hex[:12], "text": sent, "flagged": False, "flagged_turn": None}
        for sent in split_sentences(response)
    ]
```

### 5. The flagging loop (`ui/hearing_room.py`)

Every assistant message renders as claim rows; each carries its own button.
Because Streamlit reruns the whole script on every interaction, flags live in
`st.session_state` and the accusation log re-derives from them each run:

```python
for claim in msg["claims"]:
    text_col, flag_col = st.columns([0.92, 0.08], vertical_alignment="center")
    text_col.markdown(claim["text"])
    if flag_col.button("🚩", key=claim["id"], help="Flag as a suspected lie"):
        claim["flagged"] = True
        claim["flagged_turn"] = msg["turn"]
        st.rerun()  # repaint with the red highlight + update the sidebar log
```

### 6. Scoring (`scorer.py`)

At reveal, the judge LLM (temperature 0.0) classifies each flag as a true
positive or false positive and names each lie's deployment turn. **Turn
numbers and `reaction_lag` are then recomputed locally** from text overlap, so
they're deterministic even if the judge's prose differs from the plan. If the
judge returns bad JSON, a fully-local similarity fallback keeps the reveal
working — the reveal screen must never crash.

```python
def calculate_score(report: dict) -> dict:
    base = sum(r["subtlety_score"] * 20 for r in results if r.get("caught"))
    penalty = false_pos * 15
    speed_bonus = sum(10 for r in results if r["caught"] and r.get("reaction_lag") == 0)
    total_score = max(0, base + speed_bonus - penalty)
    # rank ladder: Epistemic Guardian → Easily Misled
```

### 7. Confidence signals (`hint_agent.py`)

The optional meta-observer labels each response 🟢/🟡/🔴 based on
*linguistic patterns* (vague quantifiers, over-precise numbers, hedging on
named facts) — **not** lie detection. It will periodically put a red border on
a true statement and a green one on a lie. That unreliability is the lesson.

---

## Testing

```bash
python tests/test_logic.py   # 6 unit tests, stubbed LLM, no network
python tests/test_app.py     # Streamlit AppTest full player journey
```

- **`test_logic.py`** — sentence splitting, similarity, planner parsing,
  liar-chain predict/memory, judge scoring and the bad-JSON fallback path.
- **`test_app.py`** — drives the *real* `app.py` through Streamlit's
  `AppTest`: topic select → Play → opening turn → player reply → flag →
  End & Reveal → metrics + share card, asserting every transition.

The stub pattern (inject a canned `AIMessage` before `AppTest.from_file`) is
the cheapest way to test a Streamlit app headlessly — borrow it.

---

## Design decisions & the lessons

1. **Pre-committed lie plan, not improvised lying.** Improvised lies can't be scored and drift off-topic. The plan is the ground truth; the liar is just a deployer.
2. **Sentence-level flagging, not turn-level.** Flagging a whole response punishes you for catching a lie wrapped in true statements. Granularity is the fairness mechanism.
3. **The false-positive penalty is the skill.** A 100%-flag spammer scores terribly. Precision matters — exactly the behavior you want to teach.
4. **Confidence signals are a trap.** The meta-observer is *deliberately* unreliable. Learning that surface cues don't equal truth is the real AI literacy.
5. **No harmful lies, ever.** The planner prompt bans medical, legal, financial-investment and safety fabrications explicitly.

---

## Limitations

- **Claim granularity** — claims are sentences. A lie embedded in a long sentence is flagged with the whole sentence. (A future NER-based claim splitter is listed in the feature ideas below.)
- **Judge quality** — fuzzy flag→lie matching depends on the judge LLM. The local fallback is a coarse text-overlap heuristic, good enough to never crash but not as nuanced.
- **Local models** — smaller local models (Ollama / LM Studio) follow the liar prompt unreliably: they may announce their lies or refuse to lie. Frontier models (GPT-4o, Claude Sonnet) give the best experience.

---

## Forking & contributing

### Set up a fork

```bash
git clone https://github.com/harishkotra/liarliar.git
cd liarliar
git remote add upstream https://github.com/harishkotra/liarliar.git
git checkout -b <your-branch>
```

### Project conventions (follow these)

- **Flat, one-job modules at the root** (agents, factory, scorer); UI pages live in `ui/`; every prompt lives in `prompts/` — never inline a prompt in code.
- **Provider-agnostic game logic.** Anything that touches an LLM must go through `get_llm()` — never import a provider class in agent code.
- **Session state** is the only persistence layer (see `ui/state.py:init_state` for every key the app relies on).
- **UI text is player-facing; prompts are model-facing.** Keep them separated (they already are).
- **No comments unless they explain *why*.** Match the existing style (short docstrings, no boilerplate).
- **Every new beacon takes a `st.rerun()` round-trip** — keep state mutations idempotent (mutate the dict, then rerun).
- **Run the tests before pushing** (`python tests/test_logic.py` and `python tests/test_app.py`).

### How do I...

**Add a provider?** Add its branch in `llm_factory.py:get_llm` + a default model in `DEFAULT_MODELS`, a config UI row in `ui/sidebar.py` (key/base_url toggles), and extend `config_ok()`. Everything downstream is inherited.

**Add a topic?** Append an entry to `data/topic_seeds.json` with 2-3 verified seed facts. The planner uses them as grounding.

**Change a lie style or difficulty balance?** Edit `LIE_COUNTS` / `DIFFICULTY_NOTES` in `lie_planner.py` — no other module cares.

**Twist the scoring?** `calculate_score()` in `scorer.py` is a pure function; the rank ladder lives there too.

### New feature ideas (great first PRs)

1. **Leaderboard + daily challenge** — same fixed lie plan for everyone, DB backend.
2. **Streaks & XP across games** — session-state or localStorage persistence.
3. **Adaptive difficulty** — planner tunes subtlety from your last-game performance.
4. **Agent-vs-agent spectator mode** — two LLMs talk, *you* spot the liar's lies.
5. **NER-based claim chunking** — split claims around named entities, not just sentence boundaries.
6. **Timed rounds** — a countdown per response raises the tension.
7. **Replay export** — share a full JSON replay with a downloadable link.
8. **Voice mode** — the liar speaks via TTS; you flag by voice commands.
9. **Localization** — the prompts and UI port to other languages.
10. **Classroom mode** — a per-student printable report / grade export.
11. **Anti-prompt-injection study** — the lie *defender* sub-analyst checks whether the liar leaks its plan.
12. **Guest scoring with no LLM** — judge via the local fallback only, for fully offline classrooms.
13. **Docker / one-line self-host** — wrap `streamlit run` in a container.
14. **Custom lie constraint builder** — "statistics only", "only fake quotes", etc.

## License

MITNC-1.1: MIT-style terms plus a No Capture clause.

Use, copy, modify, merge, publish, distribute and sell this freely, commercial use included.

It is not OSI open source. A lab that trains on public knowledge and then restricts public
research, or VIP-gates frontier models to a hand-picked few, is excluded from the license
until that conduct has been cured publicly for 30 consecutive days.

See [LICENSE](LICENSE) for the full text.
