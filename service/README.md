# Mansa agent service

The Python service that runs the agents. The office app calls it; WhatsApp will too.
The plan for every feature is in `../docs/roadmap.md`; how Pablo is built is in `../docs/agents/purchasing/technical.md`.

## Run it

```bash
cd service
cp .env.example .env        # then fill in the Odoo staging values and a shared secret
uv sync
ant auth login              # or set ANTHROPIC_API_KEY in .env
uv run uvicorn mansa_agents.main:app --reload --port 8000
```

Checks: `uv run pytest`, `uv run ruff check .`, `uv run mypy src`.

## What is in it

| Path | What it does |
| --- | --- |
| `main.py` | HTTP API: `POST /runs` starts a run with a file, `GET /runs/{id}` reads it. Calls need the `X-Office-Secret` header. |
| `db.py` | Runs: agent, task, input file, state, plan, usage and error. |
| `odoo/client.py` | Odoo's JSON-2 API (`/json/2/<model>/<method>`, bearer API key). Each call is its own transaction. |
| `odoo/lookups.py` | Read-only lookups: products by internal reference, barcode, vendor code and name; vendors; categories; kit BoMs. |
| `files/excel.py` | Turns an .xlsx into text, row numbers kept. The Claude API takes PDFs, not Excel files. |
| `claude/` | Reads a purchase order with Claude into a fixed schema. Claude copies; it does not decide. |
| `purchasing/plan.py` | The plan, in plain code: matching, arithmetic checks, line kinds, packagings and questions. |
| `purchasing/intake.py` | Pablo's intake: file → Claude → Odoo and the purchasing sheet → plan. Writes nothing. |

## Rules

- Sprint 1 is read-only. Nothing writes to Odoo until a plan is approved (Sprint 2).
- Odoo writes go to the staging database first.
- A product is matched by SKU, barcode or vendor code. A name alone is only ever a question.
