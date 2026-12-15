"""LLM providers. The app works fully without one (rule classifier); a model only improves the step mapping."""
from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import Any, Protocol


class LLM(Protocol):
    name: str

    def complete(self, prompt: str) -> str: ...


class FakeLLM:
    """Test double: returns canned replies (or a function of the prompt) and records every prompt it got."""

    name = "fake"

    def __init__(self, reply: str | Callable[[str], str]) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply(prompt) if callable(self.reply) else self.reply


class AnthropicLLM:
    name = "anthropic"

    def __init__(self, model: str, client: Any = None) -> None:
        import anthropic

        self.model = model
        self.client = client or anthropic.Anthropic(timeout=30.0, max_retries=2)

    def complete(self, prompt: str) -> str:
        msg = self.client.messages.create(model=self.model, max_tokens=4096, output_config={"effort": "low"},
                                          messages=[{"role": "user", "content": prompt}])
        if msg.stop_reason == "refusal":
            raise ValueError("refused")
        from anthropic.types import TextBlock

        return "".join(b.text for b in msg.content if isinstance(b, TextBlock))


DEFAULT_MODEL = "claude-opus-5-5"


def from_env(env: Mapping[str, str] = os.environ) -> LLM | None:
    """FINDER_LLM=anthropic (needs ANTHROPIC_API_KEY) turns the model on. Anything else: rules only, no keys needed."""
    kind = env.get("FINDER_LLM", "rules").strip().lower()
    if kind in ("", "rules", "none"):
        return None
    if kind == "anthropic":
        if not env.get("ANTHROPIC_API_KEY"):
            raise SystemExit("FINDER_LLM=anthropic needs ANTHROPIC_API_KEY")
        return AnthropicLLM(model=env.get("FINDER_MODEL", DEFAULT_MODEL))
    raise SystemExit(f"Unknown FINDER_LLM={kind!r}: use 'rules' or 'anthropic'")
