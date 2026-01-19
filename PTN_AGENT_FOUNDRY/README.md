# PTN Agent Foundry (MVP)

PTN Agent Foundry is a local-first skeleton for turning “vision → production” via:

- A **local Tool Server** (FastAPI) bound to `127.0.0.1` with **Bearer token auth**
- A **strict tool allowlist** (policy-driven)
- **JSONL audit logging** of every tool invocation
- A **data governance manifest** + offline rights/PII scanner
- Reusable “money wedge” **automation packs** (n8n templates)

This directory is intentionally small and offline-safe: destructive operations are **not** executed by default.

## Quickstart

From repo root (`PTN_CORE`):

```bash
bash Φ_PTN_ATHENA_AGENT_FOUNDRY_ONECLICK_V1.sh
```

Or run the CLI directly:

```bash
python3 PTN_AGENT_FOUNDRY/agent_cli.py smoke
python3 PTN_AGENT_FOUNDRY/agent_cli.py run-plan
```

## Tool Server

Install deps (optional; offline friendly if already present):

```bash
python3 -m pip install -r PTN_AGENT_FOUNDRY/requirements.txt
```

Run the server:

```bash
export PTN_TOOL_SERVER_TOKEN="change-me"
python3 PTN_AGENT_FOUNDRY/agent_cli.py serve --port 8711
```

## Data Governance (Rights + PII)

Manifest lives in:

- `PTN_AGENT_FOUNDRY/data/manifest/manifest.jsonl`
- schema: `PTN_AGENT_FOUNDRY/data/manifest/schema.json`

Scan (writes a `REPORT.json`):

```bash
python3 PTN_AGENT_FOUNDRY/scan_rights.py
```

## Offline Unit Tests

```bash
python3 -m unittest discover -s PTN_AGENT_FOUNDRY/tests
```

