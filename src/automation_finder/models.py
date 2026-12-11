"""Data shapes shared by the mapper, the estimator, the n8n generator and the proposal."""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class Kind(StrEnum):
    """Who does a step once the process is automated."""

    RULE = "rule"    # fixed logic: n8n does it every time, no judgement needed
    AI = "ai"        # reading or writing free text: a model drafts it, a person spot-checks
    HUMAN = "human"  # judgement, relationships or sign-off: stays with a person


class Tool(StrEnum):
    """The system a step touches. It decides which n8n node the step becomes."""

    EMAIL_IN = "email_in"          # reading an inbox
    EMAIL_OUT = "email_out"        # sending an email
    SPREADSHEET = "spreadsheet"    # Google Sheets / Excel
    API = "api"                    # CRM, accounting tool, chat app or any other web app with an API
    FORM = "form"                  # a web form someone fills in
    DOCUMENT = "document"          # PDFs, attachments, scanned files
    CALENDAR = "calendar"          # a schedule ("every Monday")
    DATA = "data"                  # reshaping or calculating values inside the workflow
    NONE = "none"                  # phone calls, meetings, judgement


class Step(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    kind: Kind
    tool: Tool = Tool.NONE
    why: str = Field(default="", max_length=300)
    minutes: float = Field(default=0, ge=0, le=24 * 60)  # minutes a person spends on this step, per run
    approval: bool = False  # a human step that is a yes/no sign-off (it can sit inside the workflow)

    @field_validator("text", "why")
    @classmethod
    def _one_line(cls, v: str) -> str:
        return " ".join(v.split())


class ProcessMap(BaseModel):
    title: str = Field(default="My process", min_length=1, max_length=120)
    trigger: Tool = Tool.NONE  # what starts a run: email_in, form, calendar, or none (started by hand)
    steps: list[Step] = Field(min_length=1, max_length=40)
    source: str = "rules"  # which classifier produced it: "rules", "anthropic", "fake" ...


class Inputs(BaseModel):
    """What the business owner tells us. Nothing here is guessed by the app."""

    runs_per_month: float = Field(gt=0, le=100_000)
    ai_share: float = Field(default=0.75, ge=0, le=1)  # share of an AI step's time the model takes over
    hourly_cost: float | None = Field(default=None, ge=0, le=10_000)  # what an hour of the person's time costs
    currency: str = Field(default="USD", pattern=r"^[A-Za-z]{3}$")

    @field_validator("currency")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class StepSaving(BaseModel):
    text: str
    kind: Kind
    minutes: float
    share: float
    minutes_saved_per_run: float


class Estimate(BaseModel):
    runs_per_month: float
    minutes_per_run_now: float
    minutes_saved_per_run: float
    hours_now_per_month: float
    hours_saved_per_month: float
    hours_left_per_month: float
    value_per_month: float | None
    currency: str
    per_step: list[StepSaving]
    formula: str          # the general formula in words
    worked: list[str]     # the same formula with the owner's numbers, line by line
    missing_minutes: list[str]  # steps with no time entered (they count as 0)
