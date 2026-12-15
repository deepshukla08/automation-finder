import copy
import json
from pathlib import Path
from typing import Any

import pytest

from automation_finder import examples
from automation_finder.classify import RuleClassifier, map_process
from automation_finder.models import Kind, ProcessMap, Step, Tool
from automation_finder.n8n import NODE_TYPES, build_workflow, validate_workflow

ROOT = Path(__file__).resolve().parents[1]


def wf_for(example_id: str) -> dict[str, Any]:
    ex = examples.get(example_id)
    return build_workflow(map_process(ex["description"], RuleClassifier(), ex["title"]))


def by_type(wf: dict[str, Any], suffix: str) -> list[dict[str, Any]]:
    return [n for n in wf["nodes"] if n["type"].endswith(suffix)]


def main_chain(wf: dict[str, Any]) -> list[str]:
    """Follow output 0 from the trigger: the order the workflow runs in."""
    names = {n["name"]: n for n in wf["nodes"]}
    current = next(n["name"] for n in wf["nodes"] if n["type"].split(".")[-1] in {"emailReadImap", "webhook", "scheduleTrigger", "manualTrigger"})
    order = [current]
    while (outs := wf["connections"].get(current, {}).get("main")) and outs[0]:
        current = outs[0][0]["node"]
        assert current in names
        order.append(current)
    return order


@pytest.mark.parametrize("example_id", [e["id"] for e in examples.EXAMPLES])
def test_examples_are_valid_and_json_serialisable(example_id: str) -> None:
    wf = wf_for(example_id)
    assert validate_workflow(wf) == []
    assert json.loads(json.dumps(wf)) == wf
    assert all(n["typeVersion"] == NODE_TYPES[n["type"]] for n in wf["nodes"])
    assert not any("credentials" in n for n in wf["nodes"])
    assert wf["settings"] == {"executionOrder": "v1"}


@pytest.mark.parametrize("example_id", [e["id"] for e in examples.EXAMPLES])
def test_committed_example_files_are_current(example_id: str) -> None:
    """examples/*.workflow.json are what `automation-finder-export examples` writes today (and what tools/n8n-check validated)."""
    on_disk = json.loads((ROOT / "examples" / f"{example_id}.workflow.json").read_text(encoding="utf-8"))
    assert on_disk == wf_for(example_id)


def test_invoice_flow_shape() -> None:
    wf = wf_for("invoices")
    assert [n.split(":")[0] for n in main_chain(wf)] == [
        "Start", "2. AI", "3. Type the details into the invoices spreadsheet", "4. Approve", "4. Approved?",
        "5. Enter the bill in QuickBooks", "6. Email the supplier to confirm the payment date"]
    [imap] = by_type(wf, "emailReadImap")
    assert imap["parameters"]["mailbox"] == "INBOX"
    [approve] = [n for n in by_type(wf, "emailSend") if n["parameters"].get("operation") == "sendAndWait"]
    assert approve["parameters"]["approvalOptions"]["values"]["approvalType"] == "double"
    [if_node] = by_type(wf, ".if")
    cond = if_node["parameters"]["conditions"]["conditions"][0]
    assert cond["leftValue"] == "={{ $json.data.approved }}"
    assert len(wf["connections"][if_node["name"]]["main"]) == 1  # only "approved" continues
    [model] = by_type(wf, "lmChatAnthropic")
    [chain] = by_type(wf, "chainLlm")
    assert wf["connections"][model["name"]] == {"ai_languageModel": [[{"node": chain["name"], "type": "ai_languageModel", "index": 0}]]}
    assert model["position"][0] == chain["position"][0]
    assert chain["parameters"]["text"].startswith("=Task: Read the PDF invoice")


def test_form_trigger_and_trailing_human_step_goes_to_the_note() -> None:
    wf = wf_for("leads")
    [hook] = by_type(wf, "webhook")
    assert hook["parameters"]["httpMethod"] == "POST" and hook["parameters"]["path"] == "website-enquiries"
    assert hook["webhookId"]
    [note] = by_type(wf, "stickyNote")
    assert "Step 6: Call the customer if they have not answered after two days" in note["parameters"]["content"]
    assert not any("Call the customer" in n for n in main_chain(wf))


def test_schedule_first_step_is_still_work() -> None:
    wf = wf_for("report")
    [sched] = by_type(wf, "scheduleTrigger")
    assert sched["parameters"]["rule"]["interval"] == [{"field": "weeks", "triggerAtDay": [1], "triggerAtHour": 9}]
    assert main_chain(wf)[1].startswith("1. Every Monday at 9am, download")


def test_human_step_in_the_middle_waits_for_a_person() -> None:
    pmap = ProcessMap(title="T", steps=[
        Step(text="Copy the row into the sheet", kind=Kind.RULE, tool=Tool.SPREADSHEET),
        Step(text="Call the client", kind=Kind.HUMAN),
        Step(text="Send the invoice", kind=Kind.RULE, tool=Tool.EMAIL_OUT),
    ])
    wf = build_workflow(pmap)
    assert validate_workflow(wf) == []
    chain = main_chain(wf)
    assert chain == ["Start by hand", "1. Copy the row into the sheet", "2. Person: Call the client", "3. Send the invoice"]
    person = next(n for n in wf["nodes"] if n["name"] == "2. Person: Call the client")
    assert person["parameters"]["approvalOptions"]["values"] == {"approvalType": "single", "approveLabel": "Done"}


def test_only_human_steps_gives_a_valid_trigger_only_workflow() -> None:
    wf = build_workflow(ProcessMap(title="T", steps=[Step(text="Meet the client", kind=Kind.HUMAN)]))
    assert validate_workflow(wf) == []
    assert [n["type"].split(".")[-1] for n in wf["nodes"]] == ["stickyNote", "manualTrigger"]


def test_long_and_duplicate_names_are_unique_and_short() -> None:
    steps = [Step(text="Copy " + "very " * 30 + "long", kind=Kind.RULE) for _ in range(3)]
    wf = build_workflow(ProcessMap(title="T", steps=steps))
    names = [n["name"] for n in wf["nodes"]]
    assert len(names) == len(set(names))
    assert max(len(n) for n in names) <= 60
    assert validate_workflow(wf) == []


def test_same_input_same_file() -> None:
    assert wf_for("invoices") == wf_for("invoices")


# ------------------------------------------------------------------ validator catches broken workflows

def broken(mutate: Any) -> list[str]:
    wf = copy.deepcopy(wf_for("invoices"))
    mutate(wf)
    return validate_workflow(wf)


def _first(wf: dict[str, Any], suffix: str) -> dict[str, Any]:
    return by_type(wf, suffix)[0]


@pytest.mark.parametrize(("mutate", "expected"), [
    (lambda wf: wf.update(nodes=[]), "nodes must be a non-empty list"),
    (lambda wf: wf.update(connections=[]), "connections must be an object"),
    (lambda wf: wf.update(name=""), "name must be a non-empty string"),
    (lambda wf: wf["nodes"][2].update(name=wf["nodes"][1]["name"]), "duplicate name"),
    (lambda wf: wf["nodes"][2].update(id=wf["nodes"][1]["id"]), "duplicate id"),
    (lambda wf: wf["nodes"][2].update(id="node-2"), "id is not a UUID"),
    (lambda wf: wf["nodes"][2].update(type="n8n-nodes-base.madeUp"), "unknown node type"),
    (lambda wf: _first(wf, "googleSheets").update(typeVersion=9), "typeVersion 9"),
    (lambda wf: wf["nodes"][2].update(position=[1]), "position"),
    (lambda wf: wf["nodes"][2].update(parameters=None), "parameters must be an object"),
    (lambda wf: wf["nodes"][2].update(credentials={"imap": {"id": "1"}}), "must not carry credentials"),
    (lambda wf: wf["connections"].update(Ghost={"main": [[]]}), "source 'Ghost' is not a node"),
    (lambda wf: wf["connections"][_first(wf, "emailReadImap")["name"]]["main"][0][0].update(node="Ghost"), "target 'Ghost' is not a node"),
    (lambda wf: wf["connections"][_first(wf, "emailReadImap")["name"]]["main"][0][0].update(index=-1), "index must be an int"),
    (lambda wf: wf["connections"][_first(wf, "emailReadImap")["name"]].update(ai_tool=[[]]), "unknown connection type"),
    (lambda wf: wf["connections"].pop(_first(wf, "emailReadImap")["name"]), "is not connected to the trigger"),
    (lambda wf: wf["connections"].pop(_first(wf, "lmChatAnthropic")["name"]), "Model for step 2' is not connected"),
    (lambda wf: wf["connections"][_first(wf, "lmChatAnthropic")["name"]].update(main=[[]]), "does not fit node type"),
    (lambda wf: wf["nodes"].append({**_first(wf, "manualTrigger" if by_type(wf, "manualTrigger") else "emailReadImap"),
                                     "name": "Second", "id": "6f1c1c9e-6b8e-4c39-9f43-2b8f4e1a0001"}), "exactly one trigger"),
])
def test_validator_rejects(mutate: Any, expected: str) -> None:
    problems = broken(mutate)
    assert any(expected in p for p in problems), problems


def test_validator_rejects_loops_and_inputs_into_triggers() -> None:
    wf = copy.deepcopy(wf_for("invoices"))
    chain = main_chain(wf)
    wf["connections"][chain[-1]] = {"main": [[{"node": chain[1], "type": "main", "index": 0}]]}
    assert "main connections contain a loop" in validate_workflow(wf)
    wf["connections"][chain[-1]] = {"main": [[{"node": chain[0], "type": "main", "index": 0}]]}
    assert any("is a trigger and cannot have inputs" in p for p in validate_workflow(wf))


def test_validator_handles_non_objects() -> None:
    assert validate_workflow([]) == ["workflow must be a JSON object"]
    assert validate_workflow({"name": "x", "nodes": [1], "connections": {}})[0] == "node 0: must be an object"
