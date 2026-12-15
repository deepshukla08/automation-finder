from types import SimpleNamespace
from typing import Any

import pytest

from automation_finder import examples
from automation_finder.classify import RuleClassifier, map_process
from automation_finder.estimate import estimate
from automation_finder.llm import AnthropicLLM
from automation_finder.models import Inputs, Kind, ProcessMap, Step
from automation_finder.proposal import build_proposal


def test_proposal_numbers_come_from_the_estimate() -> None:
    ex = examples.get("invoices")
    pmap = map_process(ex["description"], RuleClassifier(), ex["title"])
    est = estimate(pmap, Inputs(runs_per_month=120, hourly_cost=35))
    md = build_proposal(pmap, est)
    assert "6 manual steps, about 21 minutes each time, 120 times a month: **42 hours a month**." in md
    assert "**About 30 hours a month** (12 hours of the work stays with people)." in md
    assert "about **1050 USD a month**" in md
    for line in est.worked:
        assert f"- {line}" in md
    assert "| 4 | Manager approves invoices over 1,000 | Stays with you | 5 | 0 |" in md
    assert "sign-offs pause the workflow" in md
    assert "Not included in this number" in md


def test_proposal_voice_and_safety() -> None:
    pmap = ProcessMap(title="A | B", steps=[Step(text="Copy a | b", kind=Kind.RULE)])
    md = build_proposal(pmap, estimate(pmap, Inputs(runs_per_month=1)))
    assert "| 1 | Copy a / b |" in md            # a pipe in user text cannot break the table
    assert "Steps with no time entered count as 0 minutes: Copy a | b." in md
    low = md.lower()
    assert " we " not in low and "our team" not in low  # solo freelancer voice
    assert "value" not in md.split("## Time saved")[1].split("How this")[0].lower()  # no money line without an hourly cost


class _Messages:
    def __init__(self, reply: Any) -> None:
        self.reply = reply
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return self.reply


def _msg(text: str, stop: str = "end_turn") -> Any:
    from anthropic.types import TextBlock

    return SimpleNamespace(stop_reason=stop, content=[TextBlock(type="text", text=text)])


def test_anthropic_llm_request_shape() -> None:
    messages = _Messages(_msg('{"ok": true}'))
    llm = AnthropicLLM(model="claude-test", client=SimpleNamespace(messages=messages))
    assert llm.complete("hello") == '{"ok": true}'
    [call] = messages.calls
    assert call["model"] == "claude-test"
    assert call["messages"] == [{"role": "user", "content": "hello"}]
    assert call["output_config"] == {"effort": "low"}


def test_anthropic_llm_refusal_raises() -> None:
    llm = AnthropicLLM(model="m", client=SimpleNamespace(messages=_Messages(_msg("", stop="refusal"))))
    with pytest.raises(ValueError, match="refused"):
        llm.complete("x")
