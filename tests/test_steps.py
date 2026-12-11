import pytest

from automation_finder.steps import MAX_STEPS, split_steps


def texts(desc: str) -> list[str]:
    return [s.text for s in split_steps(desc)]


def test_numbered_list_with_times() -> None:
    steps = split_steps("1. Open the inbox (2 min)\n2) Copy the order into the sheet - takes 5 minutes\n3. Email the customer 1.5h")
    assert [s.text for s in steps] == ["Open the inbox", "Copy the order into the sheet", "Email the customer"]
    assert [s.minutes for s in steps] == [2, 5, 90]


def test_bullets_and_step_prefixes() -> None:
    assert texts("- copy the data\n* paste it\n• send it\nStep 4: archive the email") == [
        "Copy the data", "Paste it", "Send it", "Archive the email"]


def test_paragraph_split_on_then_and_sentences() -> None:
    desc = "First I open the email, then I copy the total into Excel. After that I send a reminder and finally I file the PDF."
    assert texts(desc) == ["I open the email", "I copy the total into Excel", "I send a reminder", "I file the PDF"]


def test_time_inside_the_step_is_not_its_duration() -> None:
    [step] = split_steps("Remind them 10 minutes before the call by SMS")
    assert step.minutes is None
    assert step.text == "Remind them 10 minutes before the call by SMS"


def test_time_markers_that_count() -> None:
    assert split_steps("Check the stock (about 3 mins)")[0].minutes == 3
    assert split_steps("Check the stock, takes 4 min")[0].minutes == 4
    assert split_steps("Check the stock ~2,5 minutes")[0].minutes == 2.5
    assert split_steps("Check the stock 2 hours")[0].minutes == 120


def test_noise_lines_are_dropped() -> None:
    assert texts("1. Open the file\n2. --\n3. 42\n4. Save it") == ["Open the file", "Save it"]


def test_non_english_letters_kept() -> None:
    assert texts("1. Écrire au client\n2. Übertrag ins CRM") == ["Écrire au client", "Übertrag ins CRM"]


@pytest.mark.parametrize("desc", ["", "   \n  ", "1.\n2.\n-"])
def test_nothing_usable(desc: str) -> None:
    with pytest.raises(ValueError):
        split_steps(desc)


def test_too_many_steps() -> None:
    with pytest.raises(ValueError, match="at most"):
        split_steps("\n".join(f"{i}. Copy row {i}" for i in range(MAX_STEPS + 1)))
