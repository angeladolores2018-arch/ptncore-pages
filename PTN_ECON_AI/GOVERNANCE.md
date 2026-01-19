# PTN Economic AI v0.1 — Governance

## Purpose
This governance document defines what PTN Economic AI is allowed to do, and what it must never do.

## Allowed Actions
- Generate deterministic service pack templates (Offer, Listing Copy, Outreach, Delivery SOP).
- Maintain a CRM-lite log of leads and statuses in JSONL.
- Generate client delivery reports with:
  - Public evidence links (explorer URLs, public docs)
  - Reproducible methods (explicit steps)
  - Disclaimers (no advice)
- Compute daily KPIs and propose non-destructive workflow improvements.
- **Opt-in autonomy (email only)**: Smart Delegation / Autonomy Factory may send email only when:
  - `mode=send` is explicitly enabled in config
  - daily caps + suppression list are enabled
  - messages include an unsubscribe path and respect opt-out
  - no ToS-violating scraping is used for lead acquisition

## Prohibited Actions (Hard Stop)
- Handling private keys, seed phrases, or signing transactions.
- Custody, transfer, or movement of funds.
- Trading advice, buy/sell signals, or price targets.
- Scraping gated/paid content or violating site terms.
- Exfiltrating secrets or private data.

## Default No Auto-Send Policy
- Default mode is **manual-safe**: the system generates templates/queues and logs only.
- Auto-send is **disabled by default** and requires explicit opt-in via config (`mode=send`).
- Auto-send is limited to **email** with caps + suppression list + unsubscribe line; DMs are out of scope.

## No Secrets Policy
- Never request, store, or print secrets (tokens, passwords, private keys, seed phrases).
- If a token exists for local services, only log a fingerprint hash (never the raw token).

## Rights / Sensitive Inputs Scan
- Before reading or copying any external inputs, run a lightweight scan for sensitive files (e.g., `.env`, `id_rsa`, `*.pem`, `*.key`).
- Do not read or copy these files into artifacts. Only report that they exist and stop the ingestion step if needed.
- Prefer user-provided, rights-cleared inputs. Avoid unknown-license datasets.

## Data Policy
- Minimize PII. Store only what you need to execute outreach (prefer handles over emails).
- If PII is stored, mark it with `pii=true` and ensure consent is captured (`consent=true`).
- Use JSONL for append-only logs (auditability, low file count).
- Do not store credentials in logs.

## Evidence Standard
- Prefer links to public sources:
  - Block explorers (Etherscan/Basescan/etc.)
  - Official project docs
  - Public repositories
- Every report must describe how the evidence was obtained (reproducible steps).

## Runtime Discipline
- Every run must create exactly one run directory under:
  - `PTN_CORE/.ptn_runtime/PTN_REPORTS/ECON_AI/<STAMP>/`
- Every run must always emit:
  - `SUMMARY.txt`
  - `REPORT.json`

## Network and Local Services
- If a local gateway (AETHON-style) is reachable, it may be used to propose copy variants.
- If a local tool guardian (ASTRAEA-style) is reachable, it may be used only for local safe commands.
- If any service is unavailable, the pipeline must fall back to deterministic templates.
