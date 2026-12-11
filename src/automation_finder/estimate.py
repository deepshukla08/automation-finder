"""Hours saved per month. Every number comes from the owner's inputs; the formula is returned with the result.

    hours saved per month = runs per month x sum over steps of (minutes per run x share automated) / 60

    share automated: rule step = 1 (the workflow does all of it)
                     AI step   = ai_share (the owner's own assumption, default 0.75: a person still checks the rest)
                     human     = 0 (it stays with the person, including sign-offs)

What it leaves out on purpose: time to build and maintain the workflow, time spent fixing failed runs, and any
speed-up of the human steps. The proposal says so next to the number.
"""
from __future__ import annotations

from .models import Estimate, Inputs, Kind, ProcessMap, StepSaving

FORMULA = ("hours saved per month = runs per month x sum of (step minutes x share automated) / 60; "
           "share automated: rule step 1, AI step = your AI share, human step 0")


def _fmt(x: float) -> str:
    """Short number for the worked lines: 12 -> '12', 12.5 -> '12.5', 1/3 -> '0.33'."""
    r = round(x, 2)
    return str(int(r)) if r == int(r) else f"{r:g}"


def share(kind: Kind, inputs: Inputs) -> float:
    if kind is Kind.RULE:
        return 1.0
    if kind is Kind.AI:
        return inputs.ai_share
    return 0.0


def estimate(pmap: ProcessMap, inputs: Inputs) -> Estimate:
    per_step: list[StepSaving] = []
    for s in pmap.steps:
        sh = share(s.kind, inputs)
        per_step.append(StepSaving(text=s.text, kind=s.kind, minutes=s.minutes, share=sh, minutes_saved_per_run=round(s.minutes * sh, 4)))

    now_run = sum(s.minutes for s in pmap.steps)
    saved_run = sum(p.minutes_saved_per_run for p in per_step)
    runs = inputs.runs_per_month
    hours_now = now_run * runs / 60
    hours_saved = saved_run * runs / 60
    # from the rounded hours, so the worked line (hours x rate = value) adds up exactly as printed
    value = round(round(hours_saved, 2) * inputs.hourly_cost, 2) if inputs.hourly_cost is not None else None

    terms = [f"{_fmt(p.minutes)} x {_fmt(p.share)}" for p in per_step if p.minutes and p.share]
    worked = [
        f"Time per run today: {' + '.join(_fmt(s.minutes) for s in pmap.steps)} = {_fmt(now_run)} min",
        f"Saved per run: {' + '.join(terms) if terms else '0'} = {_fmt(saved_run)} min",
        f"Hours saved per month: {_fmt(saved_run)} min x {_fmt(runs)} runs / 60 = {_fmt(hours_saved)} h "
        f"(of {_fmt(hours_now)} h spent today)",
    ]
    if value is not None and inputs.hourly_cost is not None:
        worked.append(f"Value per month: {_fmt(hours_saved)} h x {_fmt(inputs.hourly_cost)} {inputs.currency}/h = "
                      f"{_fmt(value)} {inputs.currency}")

    return Estimate(
        runs_per_month=runs,
        minutes_per_run_now=round(now_run, 2),
        minutes_saved_per_run=round(saved_run, 2),
        hours_now_per_month=round(hours_now, 2),
        hours_saved_per_month=round(hours_saved, 2),
        hours_left_per_month=round(hours_now - hours_saved, 2),
        value_per_month=value,
        currency=inputs.currency.upper(),
        per_step=per_step,
        formula=FORMULA,
        worked=worked,
        missing_minutes=[s.text for s in pmap.steps if s.minutes == 0],
    )
