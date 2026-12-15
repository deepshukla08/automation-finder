# Automation finder

Describe a boring task you do by hand. The app:

1. **Maps the steps** and marks each one as *rule* (a workflow does it), *AI* (a model drafts it, a person checks)
   or *human* (stays with a person; yes/no sign-offs can pause the workflow).
2. **Estimates hours saved per month** from your own numbers, and shows the formula with your numbers filled in.
3. **Generates an n8n workflow** (JSON you can import) for the automatable part.
4. **Writes a one-page proposal** in Markdown.

It runs with **no API keys**: the step mapping uses fixed rules. With `FINDER_LLM=anthropic` a Claude model suggests
the mapping instead, and code validates every field (anything invalid falls back to the rules). The model never sets
times, prices or hours.

![Light](docs/screenshots/app-light.png)

## Run

```bash
uv sync
uv run automation-finder            # http://127.0.0.1:8000
```

Click one of the three examples (Supplier invoices, Website enquiries, Weekly sales report) to see the full flow.

Settings (see `.env.example`): `FINDER_LLM` = `rules` (default) or `anthropic` (needs `ANTHROPIC_API_KEY`;
model from `FINDER_MODEL`, default `claude-opus-5-5`), `HOST`, `PORT`.

Docker: `docker build -t automation-finder . && docker run -p 8000:8000 automation-finder`

## Test

```bash
uv run pytest -q            # unit + API tests
uv run ruff check .
uv run mypy src tests
```

Checking the generated workflows with n8n's own validator (Node 22+):

```bash
./tools/n8n-check/setup.sh                 # installs @n8n/workflow-sdk 0.42.7, unpacks n8n 2.49.9 node schemas
cd tools/n8n-check && npm run check        # validates examples/*.workflow.json
node tools/n8n-check/check.mjs my.json     # or any workflow file
```

`check.mjs` runs `validateWorkflow` from `@n8n/workflow-sdk` with the node parameter schemas shipped in
`n8n-nodes-base` / `@n8n/n8n-nodes-langchain` 2.49.9, and fails on any error, any warning, or a node type/version
that has no schema in that release. Refresh the committed examples with `uv run automation-finder-export examples`
(a test fails if they drift from the generator).

## How it works

| File | What it does |
|------|--------------|
| `steps.py` | Splits a list or a paragraph into steps; reads a duration only when it is clearly the step's time (`(5 min)`, `takes 5 min`, or at the end). |
| `classify.py` | `RuleClassifier` (keywords; first match wins: sign-off, human, mechanical lead verb, AI, rule) and `ModelClassifier` (LLM JSON, validated per step). Also picks the system each step touches and what starts a run (email, form, schedule, by hand). |
| `estimate.py` | `hours saved = runs/month x sum(step minutes x share) / 60`; share = 1 for rule steps, your AI share for AI steps, 0 for human steps. |
| `n8n.py` | Builds the workflow and has a structural validator (unique names/UUIDs, known type + version, connections point at real nodes, one trigger, everything reachable, no loops, no credentials). |
| `proposal.py` | The Markdown proposal; every number comes from the estimate. |
| `app.py` | FastAPI: `POST /api/map`, `POST /api/plan`, `GET /api/examples`, `GET /health`, the page at `/`. |

Step to n8n node (types and versions taken from n8n 2.49.9):

| Step | Node |
|------|------|
| Starts on an email / a form / a schedule / by hand | IMAP Email trigger 2.2 / Webhook 2.2 (POST) / Schedule Trigger 1.4 / Manual Trigger 1 |
| Rule: spreadsheet | Google Sheets 4.7, append row (auto-map columns) |
| Rule: send email | Send Email 2.1 |
| Rule: calculate / reformat | Edit Fields (Set) 3.5 |
| Rule: any other app | HTTP Request 4.5 (URL left empty for you) |
| AI | Basic LLM Chain 1.9 + Anthropic Chat Model 1.6 |
| Sign-off | Send Email 2.1 "send and wait" (Approve / Decline) + If 2.4: only approved runs continue |
| Person, mid-flow | Send Email 2.1 "send and wait" with one Done button |
| Person, after the last automated step | Listed on the sticky note only |

No credentials are written into the JSON. After importing, connect your own accounts in each node and fill the empty
fields (addresses, URLs, sheet).

## Limits (honest list)

- The rule mapper is keyword-based. It gets the common cases right (see `tests/test_classify.py`) and puts unclear
  steps on *human*; the page lets you change any step before building the plan.
- The hours estimate leaves out build and upkeep time, failed runs, and any speed-up of the human steps.
- The generated workflows passed n8n's own validator (above). They have **not** been imported into a running n8n
  instance in this repo's checks: n8n 2.49.9 needs Node 24 and the build sandbox only had Node 22.
