"""Provider abstraction: get_llm(config) -> LangChain BaseChatModel.

Identical pattern to Parole Board. Provider-agnostic agent logic — callers
never branch on provider, they just call get_llm() with different temps.
"""

from __future__ import annotations

from typing import Any, Optional

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

PROVIDERS = (
    "OpenAI",
    "Anthropic",
    "Gemini",
    "Ollama",
    "LM Studio",
    "OpenAI-compatible",
)

DEFAULT_MODELS = {
    "OpenAI": "gpt-4o",
    "Anthropic": "claude-sonnet-4-6",
    "Gemini": "gemini-2.0-flash",
    "Ollama": "llama3.1",
    "LM Studio": "lmstudio-community/Meta-Llama-3.1-8B-Instruct",
    "OpenAI-compatible": "gpt-4o-mini",
}

LOCAL_ENDPOINTS = {
    "Ollama": "http://localhost:11434/v1",
    "LM Studio": "http://localhost:1234/v1",
}


def get_llm(config: dict, temperature: float = 0.7, **kwargs: Any) -> BaseChatModel:
    provider = config.get("provider", "OpenAI")
    model = config.get("model") or DEFAULT_MODELS.get(provider)
    api_key = config.get("api_key") or None
    common = dict(temperature=temperature, **kwargs)

    if provider in ("Ollama", "LM Studio", "OpenAI-compatible"):
        base_url = config.get("base_url") or LOCAL_ENDPOINTS.get(provider)
        if not base_url:
            raise ValueError(f"{provider} requires a base_url.")
        if not api_key:
            api_key = "local-not-needed"
        return ChatOpenAI(base_url=base_url, api_key=api_key, model=model, **common)

    if provider == "OpenAI":
        if not api_key:
            raise ValueError("OpenAI requires an API key.")
        return ChatOpenAI(model=model, api_key=api_key, **common)

    if provider == "Anthropic":
        if not api_key:
            raise ValueError("Anthropic requires an API key.")
        return ChatAnthropic(model=model, api_key=api_key, **common)

    if provider == "Gemini":
        if not api_key:
            raise ValueError("Gemini requires an API key.")
        return ChatGoogleGenerativeAI(model=model, google_api_key=api_key, **common)

    raise ValueError(f"Unknown provider: {provider}")


def config_ok(config: dict) -> tuple[bool, str]:
    """Return (ok, reason). For local providers only a base_url is needed."""
    provider = config.get("provider", "OpenAI")
    if provider in ("Ollama", "LM Studio"):
        return True, ""
    if provider == "OpenAI-compatible":
        if not (config.get("base_url") or "").strip():
            return False, "OpenAI-compatible needs a base_url."
        return True, ""
    if not (config.get("api_key") or "").strip():
        return False, f"{provider} needs an API key (set it in the sidebar)."
    return True, ""
