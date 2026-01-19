# PTN Economic AI v0.1 — Acceptance Report

Acceptance stamp (UTC): `20260118T145811Z`  
Lead ID used: `lead_acceptance_20260118T145811Z`  
Run manifest: `PTN_ECON_AI/.acceptance_runs.json`

## What Was Verified
- Each script runs in `smoke` and `apply` modes (SMOKE → APPLY).
- Each run emits `SUMMARY.txt` and `REPORT.json` under `.ptn_runtime/PTN_REPORTS/ECON_AI/<STAMP>/`.
- Generated JSON artifacts validate against their schemas using the stdlib-only validator.

## Commands Executed
Run from the `PTN_CORE/` repo root:

### Offer Factory
- `bash Φ_PTN_HERMES_OFFER_FACTORY_V1.sh smoke`
- `bash Φ_PTN_HERMES_OFFER_FACTORY_V1.sh apply`

### Lead Pipeline
- `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh smoke status`
- `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply add_lead --lead_id lead_acceptance_20260118T145811Z --name "Acceptance Lead" --channel "x" --contact "@acceptance" --notes "offline test"`
- `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_sent --lead_id lead_acceptance_20260118T145811Z`
- `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_reply --lead_id lead_acceptance_20260118T145811Z --reply_excerpt "Sounds good; send details."`

### Delivery Forge
- `bash Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh smoke --chain base --contract 0x0000000000000000000000000000000000000000 --project "Acceptance Demo" --client "Acceptance Client"`
- `bash Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh apply --chain base --contract 0x0000000000000000000000000000000000000000 --project "Acceptance Demo" --client "Acceptance Client"`

### Learning Loop
- `bash Φ_PTN_MNEMOSYNE_LEARNING_LOOP_V1.sh smoke`
- `bash Φ_PTN_MNEMOSYNE_LEARNING_LOOP_V1.sh apply`

## Run Directories (One Folder Per Run)
Captured in `PTN_ECON_AI/.acceptance_runs.json`:

- Offer Factory (SMOKE): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145811Z/`
- Offer Factory (APPLY): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145812Z/`
- Lead Pipeline (SMOKE): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145813Z/`
- Lead Pipeline (add_lead): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145813Z_1/`
- Lead Pipeline (mark_sent): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145813Z_2/`
- Lead Pipeline (mark_reply): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145813Z_3/`
- Delivery Forge (SMOKE): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145814Z/`
- Delivery Forge (APPLY): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145814Z_1/`
- Learning Loop (SMOKE): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145814Z_2/`
- Learning Loop (APPLY): `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145814Z_3/`

## Schema Validation
Validator: `PTN_CORE/PTN_ECON_AI/validate_json.py`

### Validation Commands
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/offer_pack.schema.json --json PTN_PRODUCTS/MERCURY_REVENUE_PACKS/20260118T145812Z/offer_pack.json`
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/lead.schema.json --jsonl PTN_LEADS/leads_20260118.jsonl`
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/delivery_report.schema.json --json .ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145814Z_1/delivery_report.json`

### Result
- `offer_pack.json`: OK
- `leads_20260118.jsonl`: OK
- `delivery_report.json`: OK

## Output Locations (Artifacts)
Captured in `PTN_ECON_AI/.acceptance_runs.json`:

- Offer pack: `PTN_PRODUCTS/MERCURY_REVENUE_PACKS/20260118T145812Z/`
- Leads JSONL: `PTN_LEADS/leads_20260118.jsonl`
- Delivery report: `.ptn_runtime/PTN_REPORTS/ECON_AI/20260118T145814Z_1/delivery_report.json`
- Learning outputs:
  - `PTN_ECON_AI/LEARNING/daily_20260118.json`
  - `PTN_ECON_AI/LEARNING/weekly_rollup.json`

## Notes
- Local services (gateway/guardian) are optional; deterministic offline fallbacks are always generated.
- Runtime output is intentionally kept compact (one run directory per execution; JSONL for leads).

---

# PTN Revenue Sprint v0.2 — Acceptance Report

Acceptance stamp (UTC): `20260118T212956Z`  
Run manifest section: `PTN_ECON_AI/.acceptance_runs.json` → `revenue_sprint_v0_2`

## Commands Executed
- `bash Φ_PTN_MERCURY_REVENUE_SPRINT_V1.sh smoke`
- `bash Φ_PTN_MERCURY_REVENUE_SPRINT_V1.sh apply`

## Run Directories
- Sprint (SMOKE): `.ptn_runtime/PTN_REPORTS/MERCURY_REVENUE_SPRINT/20260118T212951Z/`
- Sprint (APPLY): `.ptn_runtime/PTN_REPORTS/MERCURY_REVENUE_SPRINT/20260118T212956Z/`

## Required Bundle Outputs
Bundle directory:
- `PTN_PRODUCTS/MERCURY_REVENUE_SPRINT/20260118T212956Z/`

Files:
- `OfferPack.json`, `OfferPack.md`, `ListingCopy.md`
- `LeadList.json`
- `OUTREACH_QUEUE.jsonl`, `TEMPLATES.md`, `TRACKER.md`, `KPI.json`
- `DeliveryReport.json`, `DeliveryReport.md`
- `DAILY_ACTIONS.md`

## Schema Validation
Validation commands (run from `PTN_CORE/`):
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/offer_pack.schema.json --json PTN_PRODUCTS/MERCURY_REVENUE_SPRINT/20260118T212956Z/OfferPack.json`
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/lead_list.schema.json --json PTN_PRODUCTS/MERCURY_REVENUE_SPRINT/20260118T212956Z/LeadList.json`
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/outreach_queue_item.schema.json --jsonl PTN_PRODUCTS/MERCURY_REVENUE_SPRINT/20260118T212956Z/OUTREACH_QUEUE.jsonl`
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/delivery_report.schema.json --json PTN_PRODUCTS/MERCURY_REVENUE_SPRINT/20260118T212956Z/DeliveryReport.json`
- `python3 PTN_ECON_AI/validate_json.py --schema PTN_ECON_AI/SCHEMAS/kpi.schema.json --json PTN_PRODUCTS/MERCURY_REVENUE_SPRINT/20260118T212956Z/KPI.json`

Result:
- All OK
