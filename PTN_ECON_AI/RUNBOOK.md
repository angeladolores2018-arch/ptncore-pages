# PTN Economic AI v0.1 — Runbook

## Daily Money Loop in 20 Minutes (Manual, Measurable)
1) Generate today’s outbound queue + KPI + dashboard:
   - `python3 PTN_ECON_AI/ptn_money_loop.py apply`
2) Open today’s dashboard:
   - `PTN_LEADS/money_dashboard_YYYYMMDD.md`
3) Send 10 outreaches manually (platform-native; no auto-send).
4) Log outcomes as they happen:
   - Sent: `python3 PTN_ECON_AI/ptn_money_loop.py event --lead-id "<id>" --event sent --channel x --offer-sku PTN-DD-SNAPSHOT-24H`
   - Replied: `python3 PTN_ECON_AI/ptn_money_loop.py event --lead-id "<id>" --event replied --channel x --offer-sku PTN-DD-SNAPSHOT-24H`
   - Call booked: `python3 PTN_ECON_AI/ptn_money_loop.py event --lead-id "<id>" --event call_booked --channel x --offer-sku PTN-DD-SNAPSHOT-24H`
   - Paid: `python3 PTN_ECON_AI/ptn_money_loop.py event --lead-id "<id>" --event paid --channel x --offer-sku PTN-DD-SNAPSHOT-24H --value-usd 300`
5) Refresh KPI + dashboard anytime:
   - `python3 PTN_ECON_AI/ptn_money_loop.py apply --day YYYYMMDD`

## Daily Workflow (15–45 minutes)
### One-Click (Recommended)
1) Run the full Revenue Sprint loop:
   - `bash Φ_PTN_MERCURY_REVENUE_SPRINT_V1.sh apply`

### Manual (Modules)
1) Generate/refresh your service pack:
   - `bash Φ_PTN_HERMES_OFFER_FACTORY_V1.sh apply`
2) Maintain your outreach queue (CRM-lite):
   - Add a lead: `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply add_lead --name "Acme" --channel "x" --contact "@acme"`
   - Mark sent: `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_sent --lead_id "<id>"`
   - Mark reply: `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_reply --lead_id "<id>"`
   - Mark won: `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_won --lead_id "<id>"`
   - Mark lost: `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_lost --lead_id "<id>" --lost_reason "no_budget"`
3) Produce a delivery report (24h workflow):
   - `bash Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh apply --chain base --contract 0x0000000000000000000000000000000000000000 --project "Demo" --client "Acme"`
4) Run the learning loop (daily KPIs + 3 improvements):
   - `bash Φ_PTN_MNEMOSYNE_LEARNING_LOOP_V1.sh apply`

## Lead Intake (Manual-Safe)
- Edit `PTN_LEADS/leads_intake.csv` or `PTN_LEADS/leads_intake.jsonl`
- Build/normalize: `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply build_lead_list`
- Generate today’s queue: `bash Φ_PTN_HERMES_OUTREACH_QUEUE_V1.sh apply`

## Where Outputs Land
- Offer packs: `PTN_PRODUCTS/MERCURY_REVENUE_PACKS/<STAMP>/`
- Leads + metrics: `PTN_LEADS/leads_YYYYMMDD.jsonl` and `PTN_LEADS/metrics_YYYYMMDD.json`
- Runtime reports: `PTN_CORE/.ptn_runtime/PTN_REPORTS/ECON_AI/<STAMP>/`
- Learning: `PTN_ECON_AI/LEARNING/daily_YYYYMMDD.json` and `PTN_ECON_AI/LEARNING/weekly_rollup.json`
- Money loop (queue + ledger + KPI + dashboard): `PTN_LEADS/outbound_queue_YYYYMMDD.jsonl`, `PTN_LEADS/event_ledger_YYYYMMDD.jsonl`, `PTN_LEADS/money_kpi_YYYYMMDD.json`, `PTN_LEADS/money_dashboard_YYYYMMDD.md`

## Non-Interactive Defaults
- Scripts never prompt. Missing fields fall back to safe placeholders.
- Network is optional. If offline, deterministic templates are used.
- Gateway/guardian are optional. If unreachable, scripts proceed without them.

## Safety
- Never store or transmit private keys or seed phrases.
- Never provide trading advice or price targets.
- Use only public evidence links.
