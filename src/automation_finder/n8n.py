"""Generate an importable n8n workflow for the automatable part of a process, and validate its structure.

Node types, type versions and parameter names were taken from n8n 2.49.9 (n8n-nodes-base 2.49.9 and
@n8n/n8n-nodes-langchain 2.49.9: each node's `defaultVersion` / latest `version` and its node-definitions types).
tools/n8n-check runs n8n's own validator (@n8n/workflow-sdk validateWorkflow with the node parameter schemas) on the
generated examples; `validate_workflow` below is the fast structural check the app and the unit tests use.

Mapping (one step -> one or two nodes):
  trigger    email_in -> IMAP Email trigger, form -> Webhook (POST), calendar -> Schedule trigger, none -> Manual trigger
  rule step  spreadsheet -> Google Sheets append, email_out -> Send Email, data -> Edit Fields (Set),
             anything else -> HTTP Request (the URL is left empty for the owner to fill in)
  AI step    Basic LLM Chain + Anthropic Chat Model sub-node (credential picked in n8n)
  approval   Send Email "send and wait" with Approve/Decline, then an If node: only "approved" continues
  human step in the middle -> Send Email "send and wait" with one "Done" button (the run waits for the person);
             human steps after the last automated step are listed on a sticky note only.
Credentials are never written: the owner connects their own accounts in n8n after importing.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

from .models import Kind, ProcessMap, Step, Tool

# type -> type versions the generator may emit (checked against n8n 2.49.9)
NODE_TYPES: dict[str, float] = {
    "n8n-nodes-base.manualTrigger": 1,
    "n8n-nodes-base.scheduleTrigger": 1.4,
    "n8n-nodes-base.webhook": 2.2,
    "n8n-nodes-base.emailReadImap": 2.2,
    "n8n-nodes-base.emailSend": 2.1,
    "n8n-nodes-base.googleSheets": 4.7,
    "n8n-nodes-base.httpRequest": 4.5,
    "n8n-nodes-base.set": 3.5,
    "n8n-nodes-base.if": 2.4,
    "n8n-nodes-base.stickyNote": 1,
    "@n8n/n8n-nodes-langchain.chainLlm": 1.9,
    "@n8n/n8n-nodes-langchain.lmChatAnthropic": 1.6,
}
TRIGGER_TYPES = {"n8n-nodes-base.manualTrigger", "n8n-nodes-base.scheduleTrigger", "n8n-nodes-base.webhook",
                 "n8n-nodes-base.emailReadImap"}
SUBNODE_TYPES = {"@n8n/n8n-nodes-langchain.lmChatAnthropic": "ai_languageModel"}
NOTE_TYPE = "n8n-nodes-base.stickyNote"
CONNECTION_TYPES = {"main", "ai_languageModel"}
ANTHROPIC_MODEL = {"__rl": True, "mode": "list", "value": "claude-sonnet-5", "cachedResultName": "Claude Sonnet 5"}  # n8n 2.49.9 default

X0, DX, Y_MAIN, Y_SUB = 0, 260, 300, 520
MAX_NAME = 60

_DAYS = {"sunday": 0, "monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6}


def _id(seed: str) -> str:
    """Stable UUID per node so the same process always gives the same file (easy to diff and test)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "automation-finder:" + seed))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "process"


class _Builder:
    def __init__(self, pmap: ProcessMap) -> None:
        self.pmap = pmap
        self.nodes: list[dict[str, Any]] = []
        self.connections: dict[str, dict[str, list[list[dict[str, Any]]]]] = {}
        self.names: set[str] = set()
        self.col = 0

    def name(self, label: str) -> str:
        base = " ".join(label.split())
        base = base if len(base) <= MAX_NAME else base[: MAX_NAME - 3].rstrip() + "..."
        name, n = base, 2
        while name in self.names:
            name = f"{base} ({n})"
            n += 1
        self.names.add(name)
        return name

    def add(self, label: str, type_: str, params: dict[str, Any], *, sub: bool = False, extra: dict[str, Any] | None = None) -> str:
        name = self.name(label)
        x = X0 + DX * self.col
        node: dict[str, Any] = {
            "parameters": params,
            "id": _id(f"{self.pmap.title}|{len(self.nodes)}|{name}"),
            "name": name,
            "type": type_,
            "typeVersion": NODE_TYPES[type_],
            "position": [x, Y_SUB if sub else Y_MAIN],
        }
        node.update(extra or {})
        self.nodes.append(node)
        if not sub:
            self.col += 1
        return name

    def link(self, src: str, dst: str, kind: str = "main", output: int = 0) -> None:
        outs = self.connections.setdefault(src, {}).setdefault(kind, [])
        while len(outs) <= output:
            outs.append([])
        outs[output].append({"node": dst, "type": kind, "index": 0})


def _schedule_rule(text: str) -> dict[str, Any]:
    low = text.lower()
    hour = 9
    m = re.search(r"\b(\d{1,2})\s*(am|pm)\b", low)
    if m:
        hour = int(m.group(1)) % 12 + (12 if m.group(2) == "pm" else 0)
    for day, num in _DAYS.items():
        if day in low:
            return {"field": "weeks", "triggerAtDay": [num], "triggerAtHour": hour}
    if "month" in low:
        return {"field": "months", "triggerAtDayOfMonth": 1, "triggerAtHour": hour}
    if "week" in low:
        return {"field": "weeks", "triggerAtDay": [1], "triggerAtHour": hour}
    return {"field": "days", "triggerAtHour": hour}


def _trigger(b: _Builder, pmap: ProcessMap, first: Step | None) -> str:
    label = f"Start: {first.text}" if first else {Tool.CALENDAR: "Schedule"}.get(pmap.trigger, "Start by hand")
    if pmap.trigger is Tool.EMAIL_IN:
        return b.add(label, "n8n-nodes-base.emailReadImap",
                     {"mailbox": "INBOX", "postProcessAction": "read", "format": "simple", "options": {}})
    if pmap.trigger is Tool.FORM:
        path = _slug(pmap.title)
        return b.add(label, "n8n-nodes-base.webhook",
                     {"httpMethod": "POST", "path": path, "responseMode": "onReceived", "options": {}},
                     extra={"webhookId": _id(f"{pmap.title}|webhook")})
    if pmap.trigger is Tool.CALENDAR:
        return b.add(label, "n8n-nodes-base.scheduleTrigger",
                     {"rule": {"interval": [_schedule_rule(first.text if first else "")]}})
    return b.add("Start by hand", "n8n-nodes-base.manualTrigger", {})


def _input_text() -> str:
    return "{{ JSON.stringify($json, null, 2) }}"


def _rule_node(b: _Builder, n: int, step: Step) -> str:
    label = f"{n}. {step.text}"
    if step.tool is Tool.SPREADSHEET:
        return b.add(label, "n8n-nodes-base.googleSheets", {
            "operation": "append",
            "documentId": {"__rl": True, "mode": "list", "value": ""},
            "sheetName": {"__rl": True, "mode": "list", "value": ""},
            "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [], "schema": []},
            "options": {},
        })
    if step.tool is Tool.EMAIL_OUT:
        return b.add(label, "n8n-nodes-base.emailSend", {
            "fromEmail": "", "toEmail": "", "subject": step.text, "emailFormat": "text",
            "text": f"={step.text}\n\n{_input_text()}", "options": {},
        })
    if step.tool is Tool.DATA:
        return b.add(label, "n8n-nodes-base.set", {
            "mode": "manual",
            "assignments": {"assignments": [{"id": _id(f"{b.pmap.title}|{n}|assign"), "name": "step_note",
                                             "value": step.text, "type": "string"}]},
            "includeOtherFields": True,
            "options": {},
        })
    return b.add(label, "n8n-nodes-base.httpRequest", {"method": "POST", "url": "", "options": {}})


def _ai_node(b: _Builder, n: int, step: Step) -> str:
    prompt = (f"=Task: {step.text}\n\nUse only the data below. If something needed is missing, say what is missing "
              f"instead of guessing.\n\nData:\n{_input_text()}")
    chain = b.add(f"{n}. AI: {step.text}", "@n8n/n8n-nodes-langchain.chainLlm",
                  {"promptType": "define", "text": prompt})
    b.col -= 1  # the model sits under its chain
    model = b.add(f"{n}. Model for step {n}", "@n8n/n8n-nodes-langchain.lmChatAnthropic",
                  {"model": dict(ANTHROPIC_MODEL), "options": {}}, sub=True)
    b.col += 1
    b.link(model, chain, "ai_languageModel")
    return chain


def _wait_for_person(b: _Builder, n: int, step: Step, approval: bool) -> str:
    values: dict[str, Any] = ({"approvalType": "double", "approveLabel": "Approve", "disapproveLabel": "Decline"}
                              if approval else {"approvalType": "single", "approveLabel": "Done"})
    return b.add(f"{n}. {'Approve' if approval else 'Person'}: {step.text}", "n8n-nodes-base.emailSend", {
        "operation": "sendAndWait",
        "fromEmail": "", "toEmail": "",
        "subject": ("Approval needed: " if approval else "Your turn: ") + step.text,
        "message": f"={step.text}\n\n{_input_text()}",
        "responseType": "approval",
        "approvalOptions": {"values": values},
        "options": {},
    })


def _approved_if(b: _Builder, n: int) -> str:
    return b.add(f"{n}. Approved?", "n8n-nodes-base.if", {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": [{"id": _id(f"{b.pmap.title}|{n}|cond"), "leftValue": "={{ $json.data.approved }}", "rightValue": "",
                            "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
            "combinator": "and",
        },
        "options": {},
    })


def _note(pmap: ProcessMap, manual: list[tuple[int, Step]], first_is_trigger: bool) -> str:
    lines = [f"## {pmap.title}", "", "Generated by automation-finder. Connect your own credentials in each node, "
             "fill the empty fields (email addresses, URLs, sheet), then test with one real example before turning it on."]
    if first_is_trigger:
        lines += ["", f"Step 1 starts the workflow: {pmap.steps[0].text}"]
    if manual:
        lines += ["", "Stays with a person (not in this workflow):"] + [f"- Step {n}: {s.text}" for n, s in manual]
    return "\n".join(lines)


def build_workflow(pmap: ProcessMap) -> dict[str, Any]:
    """Build the n8n workflow JSON (a dict ready for json.dumps) for a mapped process."""
    b = _Builder(pmap)
    numbered = list(enumerate(pmap.steps, start=1))
    # An email or form submission is an event: the first step *is* the trigger. A schedule only starts the run,
    # so with a schedule the first step is still work the workflow has to do.
    first_is_trigger = pmap.trigger in (Tool.EMAIL_IN, Tool.FORM)
    body = numbered[1:] if first_is_trigger else numbered
    last_auto = max((i for i, (_, s) in enumerate(body) if s.kind is not Kind.HUMAN or s.approval), default=-1)

    prev = _trigger(b, pmap, pmap.steps[0] if first_is_trigger else None)
    if pmap.trigger is Tool.CALENDAR:
        b.nodes[-1]["parameters"] = {"rule": {"interval": [_schedule_rule(pmap.steps[0].text)]}}
    prev_output = 0
    manual: list[tuple[int, Step]] = []
    for i, (n, step) in enumerate(body):
        if step.kind is Kind.HUMAN and not step.approval:
            if i > last_auto:
                manual.append((n, step))
                continue
            node = _wait_for_person(b, n, step, approval=False)
        elif step.kind is Kind.HUMAN:
            node = _wait_for_person(b, n, step, approval=True)
            b.link(prev, node, output=prev_output)
            prev, prev_output = node, 0
            node = _approved_if(b, n)
            b.link(prev, node)
            prev, prev_output = node, 0  # output 0 = approved; "declined" (output 1) ends the run
            continue
        elif step.kind is Kind.AI:
            node = _ai_node(b, n, step)
        else:
            node = _rule_node(b, n, step)
        b.link(prev, node, output=prev_output)
        prev, prev_output = node, 0

    note_text = _note(pmap, manual, first_is_trigger)
    b.nodes.insert(0, {
        "parameters": {"content": note_text, "height": 260 + 24 * len(manual), "width": 520, "color": 7},
        "id": _id(f"{pmap.title}|note"),
        "name": b.name("About this workflow"),
        "type": NOTE_TYPE,
        "typeVersion": NODE_TYPES[NOTE_TYPE],
        "position": [X0 - 40, 0 - 40 - 24 * len(manual)],
    })
    return {
        "name": pmap.title,
        "nodes": b.nodes,
        "connections": b.connections,
        "settings": {"executionOrder": "v1"},
        "pinData": {},
    }


def validate_workflow(wf: Any) -> list[str]:
    """Structural check of an n8n workflow JSON. Returns a list of problems (empty = valid)."""
    errors: list[str] = []
    if not isinstance(wf, dict):
        return ["workflow must be a JSON object"]
    if not isinstance(wf.get("name"), str) or not wf["name"].strip():
        errors.append("name must be a non-empty string")
    nodes, conns = wf.get("nodes"), wf.get("connections")
    if not isinstance(nodes, list) or not nodes:
        return [*errors, "nodes must be a non-empty list"]
    if not isinstance(conns, dict):
        return [*errors, "connections must be an object"]
    if "settings" in wf and not isinstance(wf["settings"], dict):
        errors.append("settings must be an object")

    by_name: dict[str, dict[str, Any]] = {}
    ids: set[str] = set()
    for i, node in enumerate(nodes):
        where = f"node {i}"
        if not isinstance(node, dict):
            errors.append(f"{where}: must be an object")
            continue
        name = node.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{where}: name must be a non-empty string")
            continue
        where = f"node {name!r}"
        if name in by_name:
            errors.append(f"{where}: duplicate name")
        by_name[name] = node
        nid = node.get("id")
        if not isinstance(nid, str):
            errors.append(f"{where}: id must be a string")
        else:
            try:
                uuid.UUID(nid)
            except ValueError:
                errors.append(f"{where}: id is not a UUID")
            if nid in ids:
                errors.append(f"{where}: duplicate id")
            ids.add(nid)
        type_ = node.get("type")
        if type_ not in NODE_TYPES:
            errors.append(f"{where}: unknown node type {type_!r}")
        elif node.get("typeVersion") != NODE_TYPES[type_]:
            errors.append(f"{where}: typeVersion {node.get('typeVersion')!r} is not {NODE_TYPES[type_]}")
        pos = node.get("position")
        if (not isinstance(pos, list) or len(pos) != 2
                or not all(isinstance(v, int | float) and not isinstance(v, bool) for v in pos)):
            errors.append(f"{where}: position must be [x, y] numbers")
        if not isinstance(node.get("parameters"), dict):
            errors.append(f"{where}: parameters must be an object")
        if "credentials" in node:
            errors.append(f"{where}: must not carry credentials")

    graph: dict[str, set[str]] = {n: set() for n in by_name}
    attached: set[str] = set()
    for src, outs in conns.items():
        if src not in by_name:
            errors.append(f"connections: source {src!r} is not a node")
            continue
        if not isinstance(outs, dict):
            errors.append(f"connections[{src!r}] must be an object")
            continue
        for kind, lists in outs.items():
            if kind not in CONNECTION_TYPES:
                errors.append(f"connections[{src!r}]: unknown connection type {kind!r}")
                continue
            sub_kind = SUBNODE_TYPES.get(str(by_name[src].get("type")))
            if (kind == "main") == (sub_kind is not None) or (sub_kind is not None and kind != sub_kind):
                errors.append(f"connections[{src!r}]: {kind!r} does not fit node type {by_name[src].get('type')!r}")
            if not isinstance(lists, list) or not all(isinstance(x, list) for x in lists):
                errors.append(f"connections[{src!r}][{kind!r}] must be a list of lists")
                continue
            for out in lists:
                for target in out:
                    if not isinstance(target, dict) or set(target) != {"node", "type", "index"}:
                        errors.append(f"connections[{src!r}]: each target needs exactly node, type, index")
                        continue
                    dst = target["node"]
                    if dst not in by_name:
                        errors.append(f"connections[{src!r}]: target {dst!r} is not a node")
                    elif target["type"] != kind:
                        errors.append(f"connections[{src!r}]: target type {target['type']!r} != {kind!r}")
                    elif not isinstance(target["index"], int) or isinstance(target["index"], bool) or target["index"] < 0:
                        errors.append(f"connections[{src!r}]: target index must be an int >= 0")
                    elif by_name[dst].get("type") in TRIGGER_TYPES:
                        errors.append(f"connections[{src!r}]: {dst!r} is a trigger and cannot have inputs")
                    elif kind == "main":
                        graph[src].add(dst)
                    else:
                        attached.add(src)

    triggers = [n for n, node in by_name.items() if node.get("type") in TRIGGER_TYPES]
    if len(triggers) != 1:
        errors.append(f"expected exactly one trigger node, found {len(triggers)}")
    else:
        seen, stack = set(triggers), list(triggers)
        while stack:
            for nxt in graph[stack.pop()]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        for n, node in by_name.items():
            t = node.get("type")
            if t == NOTE_TYPE or n in seen:
                continue
            if t in SUBNODE_TYPES and n in attached:
                continue
            errors.append(f"node {n!r} is not connected to the trigger")
        if _has_cycle(graph):
            errors.append("main connections contain a loop")
    return errors


def _has_cycle(graph: dict[str, set[str]]) -> bool:
    state: dict[str, int] = {}

    def visit(n: str) -> bool:
        state[n] = 1
        for m in graph[n]:
            if state.get(m) == 1 or (m not in state and visit(m)):
                return True
        state[n] = 2
        return False

    return any(n not in state and visit(n) for n in graph)
