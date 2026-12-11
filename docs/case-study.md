# Case study: Automation finder

## The problem

Small business owners know a task is boring; they rarely know which parts of it a workflow could take over, how much
time that would really save, or what the automation would look like. A sales call about "automation" usually stays
abstract.

## What I built

A small web app where the owner types the steps of one manual process (or picks one of three examples). It returns,
in one screen:

- every step marked rule / AI / human, with a one-line reason, editable by the owner;
- hours saved per month with the formula and the owner's own numbers written out line by line;
- an n8n workflow JSON for the automatable part, ready to import;
- a one-page proposal in Markdown.

## How it works

- **Python 3.12 + FastAPI**, plain HTML/CSS/JS page (no build step), light and dark mode, works at 390 px wide.
- **Step mapping** runs with no API key (keyword rules). An optional Claude model can suggest the mapping instead;
  its JSON is validated field by field and anything invalid falls back to the rules. The model never sets minutes,
  prices or hours.
- **Estimator**: `hours saved = runs/month x sum(minutes x share) / 60`, share 1 / AI share / 0. The value line uses
  the same rounded hours the owner sees, so the printed sum adds up.
- **n8n generator**: node types, versions and parameter names were read from the n8n 2.49.9 packages. Sign-offs pause
  the run with an email Approve/Decline and an If node; AI steps use n8n's LLM Chain with an Anthropic model sub-node.
  No credentials are ever written into the file.

## How I checked it

- 110 automated tests (`uv run pytest -q`): splitter, classifier (rules and a fake model, including bad and missing
  model output), estimator worked by hand, workflow generator and a structural validator with 23 broken-workflow checks,
  API, proposal, Anthropic adapter request shape.
- The three example workflows pass **n8n's own validator** (`validateWorkflow` from `@n8n/workflow-sdk` 0.42.7 with the
  2.49.9 node parameter schemas) with 0 errors and 0 warnings. I confirmed that check catches a wrong parameter value
  and an unknown node version before relying on it.
- Docker image built and run (`/health`, `/api/map` answered) from a copy of the build context that trusts the
  build sandbox's TLS proxy; the committed Dockerfile is unchanged.
- Headless Chromium run of the page: each example maps, estimates and downloads a workflow; editing a step and rebuilding
  changes the hours as expected (30 h to 33 h); no horizontal scroll at 390 px; no page errors.

## Not verified

- Importing into a live n8n instance (n8n 2.49.9 needs Node 24; my sandbox had Node 22).
- A live Claude call (no API key in the build environment; the adapter is tested with a fake client).
