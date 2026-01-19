# PTN Economic AI v0.1 — Blueprint

## Objective
PTN Economic AI is a local-first pipeline that produces sellable, legal, ethical deliverables:
- Service packs (Offer + Listing Copy + Outreach + Delivery SOP)
- A CRM-lite lead pipeline (JSONL event log + daily metrics)
- A 24h delivery workflow (JSON report + evidence links + readable summary)
- A lightweight learning loop (daily KPIs + weekly improvement proposals)

## Core Principles
- Evidence-first: every claim should link to public evidence or a reproducible method.
- Offline-first: deterministic templates always work without network access.
- Optional acceleration: if a local gateway is reachable, use it to propose copy variants, but never depend on it.
- Low file count: one run directory per execution; JSONL for event logs; avoid scattering tiny files (exFAT penalty).

## Guardrails (Non-Negotiable)
- No private keys, seed phrases, signing, custody, or fund transfers.
- No trading advice, no buy/sell language, no price targets.
- No scraping gated/paid content.
- Only public links and user-provided inputs.

## Data Flow (Happy Path)
0) **Revenue Sprint Orchestrator** runs the daily loop:
   - `bash Φ_PTN_MERCURY_REVENUE_SPRINT_V1.sh apply`
0b) **(Optional) GenAI Hibrit Autonomy Layer** closes the loop (lead→outreach→reply→paid→delivery):
   - Smart delegation (scoring + auto-send + approval): `bash Φ_PTN_SMART_DELEGATION_V1.sh apply`
   - Webhooks server (inbound email + Stripe): `bash Φ_PTN_AUTONOMY_WEBHOOKS_V1.sh`
   - Orchestrator (one cycle): `bash Φ_PTN_AUTONOMY_FACTORY_V1.sh apply`
   - Defaults to **DRY RUN** until you explicitly enable `mode=send` in config.
1) **Offer Factory** generates a pack and writes:
   - `PTN_PRODUCTS/MERCURY_REVENUE_PACKS/<STAMP>/...`
   - `.ptn_runtime/PTN_REPORTS/ECON_AI/<STAMP>/{SUMMARY.txt,REPORT.json}`
2) **Lead Pipeline** appends CRM events into:
   - `PTN_LEADS/leads_YYYYMMDD.jsonl`
   - `PTN_LEADS/metrics_YYYYMMDD.json`
   - Builds a normalized lead list:
     - `PTN_LEADS/LeadList.json`
3) **Outreach Queue** creates a manual-safe queue and KPI snapshot:
   - `PTN_LEADS/outreach_queue_YYYYMMDD.jsonl`
   - `PTN_LEADS/kpi_YYYYMMDD.json`
4) **Money Loop (human-in-the-loop)** can be used as a daily operator console:
   - `python3 PTN_ECON_AI/ptn_money_loop.py apply`
   - Writes:
     - `PTN_LEADS/outbound_queue_YYYYMMDD.jsonl`
     - `PTN_LEADS/event_ledger_YYYYMMDD.jsonl`
     - `PTN_LEADS/money_kpi_YYYYMMDD.json`
     - `PTN_LEADS/money_dashboard_YYYYMMDD.md`
5) **Delivery Forge** produces a client-ready delivery report:
   - `.ptn_runtime/PTN_REPORTS/ECON_AI/<STAMP>/DeliveryReport.json`
   - `.ptn_runtime/PTN_REPORTS/ECON_AI/<STAMP>/DeliveryReport.md`
6) **Learning Loop** reads KPI/events and writes:
   - `PTN_ECON_AI/LEARNING/daily_YYYYMMDD.json`
   - `PTN_ECON_AI/LEARNING/weekly_rollup.json`

## Runtime Reports (One Folder Per Run)
All scripts create a single run directory:
`PTN_CORE/.ptn_runtime/PTN_REPORTS/ECON_AI/<STAMP>/`

Each run directory contains:
- `SUMMARY.txt` (human-readable)
- `REPORT.json` (machine-readable)
- Small artifacts only (avoid many files)

## Integrations (Optional)
- Local gateway (AETHON-style): discovered via `/openapi.json` when available (fallback: probe candidates).
- Gateway config is persisted at:
  - `PTN_CORE/.ptn_runtime/PTN_CONFIG/aethon_gateway.json`
- Revenue scripts read this config automatically and never hardcode pack endpoints.
- Local tool guardian (ASTRAEA-style): typically `http://127.0.0.1:5692/health` with token auth

If reachable, scripts may save gateway/guardian responses as artifacts, but outputs must remain valid without them.
