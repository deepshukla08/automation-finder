"""Turn a free-text description of a manual process into a list of steps.

Accepts a numbered or bulleted list, one step per line, or a paragraph ("First I ..., then I ..., after that ...").
A time written on a step ("(10 min)", "takes 2 hours", "~5 mins") is read as the minutes that step takes per run.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

MAX_STEPS = 40
MAX_STEP_CHARS = 300

_BULLET = re.compile(r"^\s*(?:[-*\u2022\u2013>]+|\(?\d{1,2}[.):]|\(?[a-zA-Z][.)]|step\s+\d+\s*[:.\-)]?)\s+", re.I)
_SPLIT_PARA = re.compile(
    r"(?:(?<=[.;!?])\s+|,\s*(?=(?:and\s+)?then\b)|\s+(?=(?:and\s+then|then|after\s+that|afterwards|next|finally|lastly)\b))",
    re.I,
)
_LEAD_WORDS = re.compile(r"^(?:and\s+then|then|first(?:ly)?|after\s+that|afterwards|next|finally|lastly|and)\b[\s,:]*", re.I)
_TIME = re.compile(
    r"(?P<open>[(\[])?\s*(?P<pre>(?:it\s+)?takes\s+|about\s+|around\s+|approx\.?\s+|~\s*)?(?P<num>\d+(?:[.,]\d+)?)\s*"
    r"(?P<unit>hours?|hrs?|h|minutes?|mins?|m)\b\.?\s*(?:each(?:\s+time)?|per\s+(?:run|time|request|order|item))?\s*(?P<close>[)\]])?",
    re.I,
)


@dataclass(frozen=True)
class RawStep:
    text: str
    minutes: float | None  # None when the text says nothing about time


def _minutes(text: str) -> tuple[str, float | None]:
    """Pull the last written duration out of a step. Returns the text without it, and the minutes."""
    # Only a clear duration counts: "(10 min)", "takes 10 min", "~10 min", or a time at the very end of the step.
    # "remind them 10 minutes before the call" is not the time the step takes.
    end = len(text.rstrip(" .;"))
    found = [m for m in _TIME.finditer(text)
             if (m.group("open") and m.group("close")) or m.group("pre") or m.end() >= end]
    if not found:
        return text, None
    m = found[-1]
    value = float(m.group("num").replace(",", "."))
    unit = m.group("unit").lower()
    minutes = value * 60 if unit.startswith("h") else value
    cleaned = (text[: m.start()] + text[m.end():]).strip(" -,;:")
    return cleaned or text, round(minutes, 2)


def _clean(piece: str) -> str:
    piece = _BULLET.sub("", piece.strip())
    piece = _LEAD_WORDS.sub("", piece).strip(" .;,")
    piece = re.sub(r"[\s,]+(?:and|then|and then)$", "", piece, flags=re.I)
    return " ".join(piece.split())


def split_steps(description: str) -> list[RawStep]:
    """Split a description into steps. Raises ValueError when nothing usable is found."""
    text = description.replace("\r\n", "\n").strip()
    if not text:
        raise ValueError("Describe the process first: one step per line works best.")
    lines = [ln for ln in text.split("\n") if ln.strip()]
    listed = sum(1 for ln in lines if _BULLET.match(ln))
    if len(lines) >= 2 and (listed >= 2 or all(len(ln) < 200 for ln in lines)):
        pieces = lines
    else:
        pieces = [p for p in _SPLIT_PARA.split(" ".join(lines)) if p and p.strip()]

    steps: list[RawStep] = []
    for piece in pieces:
        body, minutes = _minutes(piece)
        cleaned = _clean(body)
        if len(cleaned) < 3 or not re.search(r"[a-zA-ZÀ-￿]{2}", cleaned):
            continue
        cleaned = cleaned[0].upper() + cleaned[1:]
        steps.append(RawStep(cleaned[:MAX_STEP_CHARS], minutes))
    if not steps:
        raise ValueError("I could not find any steps. Try one step per line, for example: 1. Open the order email.")
    if len(steps) > MAX_STEPS:
        raise ValueError(f"That is {len(steps)} steps. Split it into processes of at most {MAX_STEPS} steps.")
    return steps
