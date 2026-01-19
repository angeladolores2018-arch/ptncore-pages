# Lead Discovery Guide (Manual-Safe, No Scraping)

This guide is for building a small, high-quality lead list without violating Terms of Service, privacy expectations, or basic ethics.

## Non-Negotiables
- No automated scraping of gated/paid content.
- Default is manual-safe. Auto-send is **opt-in** (config `mode=send`) and limited to **email** with caps + suppression + unsubscribe; DMs remain manual.
- Prefer public handles over emails. If an email is stored, set `pii=true` and require `consent=true`.

## Safe Lead Sources (Examples)
- Your existing network: past clients, warm intros, communities you already participate in.
- Public project pages and docs that explicitly list contact channels (website “Contact”, public email for partnerships).
- Public GitHub repositories with a clearly listed maintainer contact (README / SECURITY / contact section).
- Public community channels where outreach is allowed by channel rules (Discord/Telegram with opt-in partnerships channel).
- Marketplaces where clients explicitly request services (Upwork/Fiverr briefs). Follow platform messaging rules.

## Manual Intake Workflow (5–10 minutes)
1) Pick 10 targets that match a single offer (start with `PTN-DD-SNAPSHOT-24H`).
2) Add them to one of:
   - `PTN_LEADS/leads_intake.csv`
   - `PTN_LEADS/leads_intake.jsonl`
3) Run: `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply build_lead_list`
4) Generate today’s outreach queue: `bash Φ_PTN_HERMES_OUTREACH_QUEUE_V1.sh apply`

## Data Hygiene
- Keep notes short and factual.
- Never store private keys, seed phrases, tokens, or passwords.
- Do not store sensitive PII unless necessary and consented.
