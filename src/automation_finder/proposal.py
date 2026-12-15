"""One-page proposal in Markdown. Every number in it comes from the estimate (the owner's own inputs)."""
from __future__ import annotations

from .models import Estimate, Kind, ProcessMap, Tool

_KIND_LABEL = {Kind.RULE: "Automatic (rule)", Kind.AI: "AI draft, person checks", Kind.HUMAN: "Stays with you"}
_TRIGGER_LABEL = {
    Tool.EMAIL_IN: "a new email arrives in the inbox",
    Tool.FORM: "someone submits the form (the form posts to a webhook)",
    Tool.CALENDAR: "a schedule fires",
    Tool.NONE: "you click Run (it can move to a schedule or webhook later)",
}


def _n(x: float) -> str:
    r = round(x, 1)
    return str(int(r)) if r == int(r) else f"{r:g}"


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def build_proposal(pmap: ProcessMap, est: Estimate) -> str:
    auto = [s for s in pmap.steps if s.kind is Kind.RULE]
    ai = [s for s in pmap.steps if s.kind is Kind.AI]
    human = [s for s in pmap.steps if s.kind is Kind.HUMAN]
    lines = [
        f"# Proposal: automating \"{pmap.title}\"",
        "",
        "## What happens today",
        f"{len(pmap.steps)} manual steps, about {_n(est.minutes_per_run_now)} minutes each time, "
        f"{_n(est.runs_per_month)} times a month: **{_n(est.hours_now_per_month)} hours a month**.",
        "",
        "## What I would build",
        f"An n8n workflow that starts when {_TRIGGER_LABEL[pmap.trigger]}.",
        f"- {len(auto)} step(s) run automatically by fixed rules.",
        f"- {len(ai)} step(s) are drafted by an AI model and checked by a person.",
        f"- {len(human)} step(s) stay with a person"
        + (" (sign-offs pause the workflow until someone clicks Approve)." if any(s.approval for s in human) else "."),
        "",
        "| # | Step | Who does it | Minutes now | Minutes saved |",
        "|---|------|-------------|-------------|---------------|",
    ]
    for i, (s, p) in enumerate(zip(pmap.steps, est.per_step, strict=True), start=1):
        lines.append(f"| {i} | {_cell(s.text)} | {_KIND_LABEL[s.kind]} | {_n(s.minutes)} | {_n(p.minutes_saved_per_run)} |")
    lines += [
        "",
        "## Time saved",
        f"**About {_n(est.hours_saved_per_month)} hours a month** "
        f"({_n(est.hours_left_per_month)} hours of the work stays with people).",
    ]
    if est.value_per_month is not None:
        lines.append(f"At your hourly cost that is about **{_n(est.value_per_month)} {est.currency} a month**.")
    lines += ["", "How this was worked out (your numbers):"] + [f"- {w}" for w in est.worked]
    lines += [
        "",
        "Not included in this number: the time to build and look after the workflow, fixing runs that fail, "
        "and any speed-up of the steps that stay with people.",
    ]
    if est.missing_minutes:
        lines += ["", "Steps with no time entered count as 0 minutes: " + "; ".join(est.missing_minutes) + "."]
    lines += [
        "",
        "## How I would deliver it",
        "1. Run the workflow on 5 to 10 real past examples with you and fix what does not match how you work.",
        "2. Connect your accounts (email, sheets, apps) with your own logins inside n8n. I never need your passwords.",
        "3. Turn it on with the AI steps in review mode; you approve each AI draft for the first weeks.",
        "4. Hand over a short guide: what runs, where to see failed runs, how to switch it off.",
        "",
        "## Next step",
        "A 15-minute call to walk through one real example of this process together.",
    ]
    return "\n".join(lines) + "\n"
