from typing import Any

import pytest
from fastapi.testclient import TestClient

from automation_finder import examples
from automation_finder.app import build_classifier, create_app
from automation_finder.classify import ModelClassifier, RuleClassifier
from automation_finder.llm import FakeLLM


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(RuleClassifier()))


def test_health_and_page(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok", "classifier": "rules"}
    page = client.get("/")
    assert page.status_code == 200 and "Automation finder" in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200


def test_examples(client: TestClient) -> None:
    got = client.get("/api/examples").json()
    assert [e["id"] for e in got] == ["invoices", "leads", "report"]


@pytest.mark.parametrize("example", examples.EXAMPLES, ids=lambda e: e["id"])
def test_map_then_plan_for_every_example(client: TestClient, example: dict[str, Any]) -> None:
    m = client.post("/api/map", json={"title": example["title"], "description": example["description"]})
    assert m.status_code == 200
    pmap = m.json()
    assert pmap["title"] == example["title"] and len(pmap["steps"]) == 6
    p = client.post("/api/plan", json={"map": pmap, "inputs": {"runs_per_month": example["runs_per_month"],
                                                                "hourly_cost": example["hourly_cost"]}})
    assert p.status_code == 200
    body = p.json()
    assert body["workflow_errors"] == []
    assert body["workflow"]["name"] == example["title"]
    assert body["estimate"]["hours_saved_per_month"] > 0
    assert body["proposal"].startswith(f'# Proposal: automating "{example["title"]}"')


def test_owner_can_override_a_step(client: TestClient) -> None:
    pmap = client.post("/api/map", json={"description": "1. Copy the row into the sheet (10 min)\n2. Call the client (5 min)"}).json()
    pmap["steps"][1]["kind"] = "rule"  # the owner says this one is automatable after all
    pmap["steps"][1]["minutes"] = 6
    body = client.post("/api/plan", json={"map": pmap, "inputs": {"runs_per_month": 60}}).json()
    assert body["estimate"]["hours_saved_per_month"] == 16  # (10 + 6) x 60 / 60
    assert body["estimate"]["value_per_month"] is None


def test_map_errors_are_readable(client: TestClient) -> None:
    r = client.post("/api/map", json={"description": "1.\n2."})
    assert r.status_code == 422 and "could not find any steps" in r.json()["detail"]
    assert client.post("/api/map", json={"description": ""}).status_code == 422
    assert client.post("/api/map", json={"description": "x" * 6001}).status_code == 422


def test_plan_rejects_bad_input(client: TestClient) -> None:
    pmap = client.post("/api/map", json={"description": "1. Copy the row into the sheet"}).json()
    assert client.post("/api/plan", json={"map": pmap, "inputs": {"runs_per_month": 0}}).status_code == 422
    pmap["steps"][0]["kind"] = "robot"
    assert client.post("/api/plan", json={"map": pmap, "inputs": {"runs_per_month": 5}}).status_code == 422
    assert client.post("/api/plan", json={"map": {**pmap, "steps": []}, "inputs": {"runs_per_month": 5}}).status_code == 422


def test_model_classifier_through_the_api() -> None:
    fake = FakeLLM('{"trigger": "none", "steps": [{"i": 0, "kind": "ai", "tool": "document", "why": "Free text."}]}')
    c = TestClient(create_app(ModelClassifier(fake)))
    pmap = c.post("/api/map", json={"description": "1. Look at the notes"}).json()
    assert pmap["source"] == "fake" and pmap["steps"][0]["kind"] == "ai"


def test_build_classifier_from_env() -> None:
    assert build_classifier({}).name == "rules"
    assert build_classifier({"FINDER_LLM": "rules"}).name == "rules"
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        build_classifier({"FINDER_LLM": "anthropic"})
    with pytest.raises(SystemExit, match="Unknown"):
        build_classifier({"FINDER_LLM": "gpt"})
    clf = build_classifier({"FINDER_LLM": "anthropic", "ANTHROPIC_API_KEY": "test-key", "FINDER_MODEL": "claude-test"})
    assert clf.name == "anthropic"
