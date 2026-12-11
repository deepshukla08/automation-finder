"""Write the demo examples (workflow JSON + proposal) to a folder, using the keyless rule classifier.

    uv run automation-finder-export examples/
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import examples
from .classify import RuleClassifier, map_process
from .estimate import estimate
from .models import Inputs
from .n8n import build_workflow, validate_workflow
from .proposal import build_proposal


def export(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for ex in examples.EXAMPLES:
        pmap = map_process(ex["description"], RuleClassifier(), title=ex["title"])
        est = estimate(pmap, Inputs(runs_per_month=ex["runs_per_month"], hourly_cost=ex["hourly_cost"], currency=ex["currency"]))
        wf = build_workflow(pmap)
        problems = validate_workflow(wf)
        if problems:
            raise SystemExit(f"{ex['id']}: generated workflow is invalid: {problems}")
        wf_path = out_dir / f"{ex['id']}.workflow.json"
        wf_path.write_text(json.dumps(wf, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        md_path = out_dir / f"{ex['id']}.proposal.md"
        md_path.write_text(build_proposal(pmap, est), encoding="utf-8")
        written += [wf_path, md_path]
    return written


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "examples")
    for p in export(out):
        print(p)
