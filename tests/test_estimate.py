import pytest
from pydantic import ValidationError

from automation_finder.estimate import FORMULA, estimate
from automation_finder.models import Inputs, Kind, ProcessMap, Step


def pmap(*steps: tuple[Kind, float]) -> ProcessMap:
    return ProcessMap(title="T", steps=[Step(text=f"Step {i}", kind=k, minutes=m) for i, (k, m) in enumerate(steps)])


def test_formula_by_hand() -> None:
    # rule 10 min x 1 + ai 8 min x 0.75 + human 6 min x 0 = 16 min per run; 30 runs -> 8 h of 12 h
    est = estimate(pmap((Kind.RULE, 10), (Kind.AI, 8), (Kind.HUMAN, 6)), Inputs(runs_per_month=30))
    assert est.minutes_per_run_now == 24
    assert est.minutes_saved_per_run == 16
    assert est.hours_now_per_month == 12
    assert est.hours_saved_per_month == 8
    assert est.hours_left_per_month == 4
    assert est.value_per_month is None
    assert [p.share for p in est.per_step] == [1.0, 0.75, 0.0]
    assert est.worked == [
        "Time per run today: 10 + 8 + 6 = 24 min",
        "Saved per run: 10 x 1 + 8 x 0.75 = 16 min",
        "Hours saved per month: 16 min x 30 runs / 60 = 8 h (of 12 h spent today)",
    ]
    assert est.formula == FORMULA


def test_ai_share_is_the_owners_input() -> None:
    est = estimate(pmap((Kind.AI, 60)), Inputs(runs_per_month=10, ai_share=0.5))
    assert est.hours_saved_per_month == 5
    assert estimate(pmap((Kind.AI, 60)), Inputs(runs_per_month=10, ai_share=0)).hours_saved_per_month == 0


def test_approval_steps_save_nothing() -> None:
    p = ProcessMap(title="T", steps=[Step(text="Approve it", kind=Kind.HUMAN, approval=True, minutes=5)])
    assert estimate(p, Inputs(runs_per_month=100)).hours_saved_per_month == 0


def test_value_matches_the_printed_line() -> None:
    est = estimate(pmap((Kind.RULE, 47.75)), Inputs(runs_per_month=4.33, hourly_cost=45, currency="eur"))
    assert est.hours_saved_per_month == 3.45
    assert est.value_per_month == 155.25  # 3.45 x 45, the same numbers the owner sees
    assert est.currency == "EUR"
    assert est.worked[-1] == "Value per month: 3.45 h x 45 EUR/h = 155.25 EUR"


def test_missing_minutes_are_listed() -> None:
    est = estimate(pmap((Kind.RULE, 0), (Kind.AI, 3)), Inputs(runs_per_month=1))
    assert est.missing_minutes == ["Step 0"]


@pytest.mark.parametrize("bad", [{"runs_per_month": 0}, {"runs_per_month": -1}, {"runs_per_month": 5, "ai_share": 1.5},
                                 {"runs_per_month": 5, "hourly_cost": -3}, {"runs_per_month": 5, "currency": "dollars"}])
def test_inputs_are_validated(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Inputs.model_validate(bad)
