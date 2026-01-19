#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_HERMES_OFFER_FACTORY_V1"
VERSION="0.2.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Hermes Offer Factory: generates a sellable service pack (Offer + Listing Copy + Outreach + Delivery SOP) with an offline deterministic fallback. Runs SMOKE then APPLY. Always emits SUMMARY.txt + REPORT.json."

say(){ printf "%s\n" "$*"; }
hr(){ printf "%s\n" "============================================================"; }

need(){
  command -v "$1" >/dev/null 2>&1 || { ERROR_MSG="missing_dependency:$1"; say "[${NAME}] ERROR: missing dependency: $1"; exit 2; }
}

detect_root(){
  if [ -n "${PTN_ROOT:-}" ] && [ -d "${PTN_ROOT%/}/PTN_CORE" ]; then printf "%s" "${PTN_ROOT%/}"; return 0; fi
  if [ -d "/Volumes/ssd4tb/PTN_CORE" ]; then printf "%s" "/Volumes/ssd4tb"; return 0; fi
  if [ -d "/Volumes" ]; then
    for c in /Volumes/*; do [ -d "${c%/}/PTN_CORE" ] && { printf "%s" "${c%/}"; return 0; }; done
  fi
  if [ -d "${HOME%/}/PTN_CORE" ]; then printf "%s" "${HOME%/}"; return 0; fi
  printf "%s" "$(pwd -P)"
}

utc_stamp(){ date -u +"%Y%m%dT%H%M%SZ" 2>/dev/null || date +"%Y%m%dT%H%M%SZ"; }
utc_iso(){ date -u +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || date +"%Y-%m-%dT%H:%M:%SZ"; }

http_code(){
  local url="$1"
  local code
  code="$(curl -sS -o /dev/null -w "%{http_code}" --connect-timeout 2 --max-time 6 "$url" 2>/dev/null || true)"
  [ -n "${code}" ] || code="000"
  printf "%s" "${code}"
}

pick_gateway(){
  local base="" p
  for p in 5680 5681 5682 5683 5684 5685 5686 5687 5688 5689; do
    if [ "$(http_code "http://127.0.0.1:${p}/health")" = "200" ]; then
      base="http://127.0.0.1:${p}"
      printf "%s" "${base}"
      return 0
    fi
  done
  printf "%s" ""
  return 0
}

resolve_gateway(){
  GATEWAY_BASE=""
  GATEWAY_PACK_PATH=""
  GATEWAY_SOURCE=""
  GATEWAY_PACK_URL=""

  local gw_py="${PTN_CORE%/}/PTN_ECON_AI/aethon_gateway.py"
  [ -f "${gw_py}" ] || return 0

  local line base path source url
  line="$(python3 "${gw_py}" resolve --ptn-core "${PTN_CORE}" --format tsv 2>/dev/null || true)"
  IFS=$'\t' read -r base path source url <<<"${line}"
  GATEWAY_BASE="${base}"
  GATEWAY_PACK_PATH="${path}"
  GATEWAY_SOURCE="${source}"
  GATEWAY_PACK_URL="${url}"
}

choose_stamp(){
  local base="$1" reports_root="$2"
  local stamp="$base" i=0
  while [ -e "${reports_root%/}/${stamp}" ]; do
    i=$((i+1))
    stamp="${base}_${i}"
  done
  printf "%s" "${stamp}"
}

MODE="apply"

ROOT=""; PTN_CORE=""; BASE_STAMP=""; STAMP=""; NOW_UTC=""
RUN_DIR=""; ART=""; SUMMARY_TXT=""; REPORT_JSON=""
OUT_DIR=""

SCHEMA_OFFER=""
VALIDATOR=""

GATEWAY_BASE=""; GATEWAY_HEALTH="000"
GATEWAY_PACK_PATH=""; GATEWAY_PACK_URL=""; GATEWAY_SOURCE=""
INTERNET_OK="false"
SMOKE_OK="false"; SMOKE_REASONS=""

PACK_SOURCE="template"
OFFER_PACK_JSON=""
OFFER_PACK_SCHEMA_OK="false"

ERROR_MSG=""

finalize(){
  local rc="${1:-0}"
  set +e
  set +u

  local status="OK"
  if [ "${rc}" -ne 0 ]; then status="ERROR"; fi

  mkdir -p "${RUN_DIR}" "${ART}" >/dev/null 2>&1 || true

  {
    printf "%s\n" "PTN_SUMMARY"
    printf "%s\n" "greeting=${GREETING}"
    printf "%s\n" "name=${NAME}"
    printf "%s\n" "version=${VERSION}"
    printf "%s\n" "phi=${PHI} | ${SEP} | ${LEP} | ${MAAT}"
    printf "%s\n" "alignment=${ALIGNMENT}"
    printf "%s\n" "identity=${IDENTITY}"
    printf "%s\n" "timestamp_utc=${NOW_UTC}"
    printf "%s\n" "root=${ROOT}"
    printf "%s\n" "ptn_core=${PTN_CORE}"
    printf "%s\n" ""
    printf "%s\n" "mode=${MODE}"
    printf "%s\n" "smoke_ok=${SMOKE_OK}"
    printf "%s\n" "smoke_reasons=${SMOKE_REASONS}"
    printf "%s\n" "gateway_base=${GATEWAY_BASE}"
    printf "%s\n" "gateway_pack_path=${GATEWAY_PACK_PATH}"
    printf "%s\n" "gateway_pack_url=${GATEWAY_PACK_URL}"
    printf "%s\n" "gateway_source=${GATEWAY_SOURCE}"
    printf "%s\n" "gateway_health_code=${GATEWAY_HEALTH}"
    printf "%s\n" "internet_ok=${INTERNET_OK}"
    printf "%s\n" ""
    printf "%s\n" "pack_source=${PACK_SOURCE}"
    printf "%s\n" "out_dir=${OUT_DIR}"
    printf "%s\n" "offer_pack_json=${OFFER_PACK_JSON}"
    printf "%s\n" "offer_pack_schema_ok=${OFFER_PACK_SCHEMA_OK}"
    printf "%s\n" ""
    printf "%s\n" "paths:"
    printf "%s\n" "run_dir=${RUN_DIR}"
    printf "%s\n" "artifacts_dir=${ART}"
    printf "%s\n" "summary=${SUMMARY_TXT}"
    printf "%s\n" "report=${REPORT_JSON}"
    printf "%s\n" ""
    printf "%s\n" "final_status=${status}"
    printf "%s\n" "exit_code=${rc}"
    printf "%s\n" "error=${ERROR_MSG}"
  } > "${SUMMARY_TXT}" 2>/dev/null || true

  printf "%s\n" "{}" > "${REPORT_JSON}" 2>/dev/null || true

  GREETING="${GREETING}" NAME="${NAME}" VERSION="${VERSION}" PHI="${PHI}" SEP="${SEP}" LEP="${LEP}" MAAT="${MAAT}" \
  ALIGNMENT="${ALIGNMENT}" IDENTITY="${IDENTITY}" NOW_UTC="${NOW_UTC}" ROOT="${ROOT}" RUN_DIR="${RUN_DIR}" \
  MODE="${MODE}" SMOKE_OK="${SMOKE_OK}" SMOKE_REASONS="${SMOKE_REASONS}" \
  GATEWAY_BASE="${GATEWAY_BASE}" GATEWAY_PACK_PATH="${GATEWAY_PACK_PATH}" GATEWAY_PACK_URL="${GATEWAY_PACK_URL}" GATEWAY_SOURCE="${GATEWAY_SOURCE}" \
  GATEWAY_HEALTH="${GATEWAY_HEALTH}" INTERNET_OK="${INTERNET_OK}" \
  PACK_SOURCE="${PACK_SOURCE}" OUT_DIR="${OUT_DIR}" OFFER_PACK_JSON="${OFFER_PACK_JSON}" \
  OFFER_PACK_SCHEMA_OK="${OFFER_PACK_SCHEMA_OK}" SCHEMA_OFFER="${SCHEMA_OFFER}" \
  FINAL_STATUS="${status}" EXIT_CODE="${rc}" ERROR_MSG="${ERROR_MSG}" \
  python3 - <<'PY' > "${REPORT_JSON}" 2>/dev/null || true
import json, os

def b(x): return str(x or "").strip().lower() in ("1","true","yes","y","ok")

def split_reasons(s):
  parts=[p.strip() for p in (s or "").split(";")]
  return [p for p in parts if p]

exit_code = int(os.environ.get("EXIT_CODE","1") or "1")
apply_ok = (os.environ.get("MODE","") == "apply") and (exit_code == 0)

out={
  "meta":{
    "greeting": os.environ.get("GREETING",""),
    "name": os.environ.get("NAME",""),
    "version": os.environ.get("VERSION",""),
    "phi": os.environ.get("PHI",""),
    "protocols": {"SEP": os.environ.get("SEP",""), "LEP": os.environ.get("LEP",""), "MAAT": os.environ.get("MAAT","")},
    "alignment": os.environ.get("ALIGNMENT",""),
    "identity": os.environ.get("IDENTITY",""),
    "timestamp_utc": os.environ.get("NOW_UTC",""),
    "root": os.environ.get("ROOT",""),
    "run_dir": os.environ.get("RUN_DIR",""),
    "mode": os.environ.get("MODE",""),
  },
  "smoke":{
    "ok": b(os.environ.get("SMOKE_OK","")),
    "reasons": split_reasons(os.environ.get("SMOKE_REASONS","")),
    "gateway_base": os.environ.get("GATEWAY_BASE",""),
    "gateway_pack_path": os.environ.get("GATEWAY_PACK_PATH",""),
    "gateway_pack_url": os.environ.get("GATEWAY_PACK_URL",""),
    "gateway_source": os.environ.get("GATEWAY_SOURCE",""),
    "gateway_health_code": os.environ.get("GATEWAY_HEALTH",""),
    "internet_ok": b(os.environ.get("INTERNET_OK","")),
  },
  "apply":{
    "ok": apply_ok,
    "reasons": split_reasons(os.environ.get("ERROR_MSG","")),
    "outputs":{
      "pack_source": os.environ.get("PACK_SOURCE",""),
      "out_dir": os.environ.get("OUT_DIR",""),
      "offer_pack_json": os.environ.get("OFFER_PACK_JSON",""),
      "offer_pack_md": os.path.join(os.environ.get("OUT_DIR",""), "OfferPack.md") if os.environ.get("OUT_DIR","") else "",
      "listing_copy_md": os.path.join(os.environ.get("OUT_DIR",""), "ListingCopy.md") if os.environ.get("OUT_DIR","") else "",
      "offer_pack_schema": os.environ.get("SCHEMA_OFFER",""),
      "offer_pack_schema_ok": b(os.environ.get("OFFER_PACK_SCHEMA_OK","")),
    },
  },
  "kpi":{
    "metric": "offers_sent",
    "target_per_day": 10,
  },
  "final_status": os.environ.get("FINAL_STATUS",""),
  "exit_code": exit_code,
  "error": os.environ.get("ERROR_MSG",""),
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY

  hr
  cat "${SUMMARY_TXT}" 2>/dev/null || true
  hr
  cat "${REPORT_JSON}" 2>/dev/null || true
  hr
  say "[${NAME}] DONE"
}

on_signal(){
  ERROR_MSG="interrupted"
  exit 130
}

write_templates(){
  mkdir -p "${OUT_DIR}" >/dev/null 2>&1 || true

  cat > "${OUT_DIR%/}/OfferPack.md" <<'MD'
# PTN Mercury Offer Pack (Evidence-First, No Advice)

## Guardrails (Always On)
- No trading advice. No buy/sell signals. No price targets.
- No private keys. No custody. No fund transfers.
- Evidence-first: every claim links to public evidence or a reproducible method.

## Service 1 — Due Diligence Snapshot (24h) — One-Off
**Buyer profile:** founders, communities, operators who need a fast evidence pack  
**Deliverable:** `DeliveryReport.json` + readable `DeliveryReport.md` with evidence links  
**Timeline:** 24h  
**Pricing placeholders:** EUR 250 / USD 275  
**Excludes:** trading advice, legal advice, private key handling

## Service 2 — Weekly On-Chain Pulse — Subscription
**Buyer profile:** communities and operators who need recurring updates  
**Deliverable:** weekly JSON + readable summary (MD/PDF-ready)  
**Pricing placeholders:** EUR 300 / USD 330  
**Excludes:** buy/sell language, price targets

## Service 3 — Whale / Concentration Alerts — Subscription
**Buyer profile:** teams that want monitoring + weekly recap (noise-free)  
**Deliverable:** JSON alert feed + weekly recap  
**Pricing placeholders:** EUR 400 / USD 440  
**Excludes:** personal data, gated scraping
MD

  cat > "${OUT_DIR%/}/ListingCopy.md" <<'MD'
# Listing Copy

## Upwork
**Title:** Evidence-First On-Chain Research Pack (No trading advice) — Pulse + Risk Map + Links  
**Body:** I deliver client-ready on-chain research in 24h: a structured JSON report plus a readable summary. You get distribution risk, concentration flags, major flow changes, and “what changed since last period” — with public evidence links. No buy/sell signals, no private keys, no fund transfers.

## Fiverr
**Title:** I will create an evidence-first on-chain pulse report in 24h (no trading advice)  
**Body:** You receive a structured JSON report + summary with evidence links: risk map, concentration, major transfers, and open questions to validate. No trading advice. No private keys. No fund transfers.

## X / Twitter
Building PTN Mercury: evidence-first on-chain pulse reports (no trading advice).  
24h delivery: JSON + summary + public links. DM for weekly pulse or a due diligence snapshot.
MD

  cat > "${OUT_DIR%/}/Outreach.md" <<'MD'
# Outreach

## 10 short DMs
1) I deliver evidence-first on-chain pulse reports (no trading advice): JSON + summary + links in 24h. Want a sample outline?
2) If you share contract + a few known wallets, I’ll return a concentration/risk map with public evidence links (24h).
3) I can set up whale + concentration alerts as JSON + weekly recap. No keys, no transfers.
4) I don’t do signals — I do evidence. Weekly pulse report for your community?
5) I can produce a due diligence snapshot: checklist + red flags + “unknowns to verify”.
6) Want a “what changed this week” report for your holders? JSON + readable summary.
7) I can tailor the JSON schema to your dashboard.
8) If you want, I’ll deliver a mini-report first so you can judge quality.
9) I include disclaimers and avoid advice language by design.
10) If you reply with chain + contract, I’ll send a sample structure.

## 3 email templates
Subject: Evidence-first on-chain pulse report (24h, no trading advice)
Body: I deliver a structured JSON + summary focused on distribution risk, concentration, and major flow changes — with public evidence links. No buy/sell signals, no private keys, no fund transfers. If you share contract + 2–5 known wallets, I can send a sample outline.

Subject: Due diligence snapshot (fast risk map + evidence links)
Body: I create a reproducible checklist report with evidence links: tokenomics checks, red flags, and “unknowns” to validate. 24h turnaround.

Subject: Whale / concentration alerts (noise-free)
Body: I provide an alert feed in JSON with weekly recap—large transfers, exchange inflow/outflow flags, and concentration changes. No gated scraping. No personal data.
MD

  cat > "${OUT_DIR%/}/DeliverySOP.md" <<'MD'
# Delivery SOP (24h)

## 1) Intake (10 min)
- Chain + contract address
- 2–10 relevant wallets (team/treasury/exchange wallets if public)
- Goal: community update vs risk map vs due diligence snapshot

## 2) Evidence Collection (1–2h)
- Public explorer links (contract, holders, transfers)
- Reproducible queries + timestamps
- Concentration + flow heuristics

## 3) Draft Report (1–2h)
- JSON report (schema)
- Readable summary (MD/PDF-ready)

## 4) QA (15 min)
- Every claim has a link
- No advice language
- No secrets included

## 5) Delivery (5 min)
- Send JSON + summary + links
- Include disclaimers and next steps
MD

  python3 - <<'PY' > "${OUT_DIR%/}/DailyMetric.json"
import json
out = {
  "daily_metric": "offers_sent",
  "daily_target": 10,
  "rule": "Send 10 DMs/emails per day for 7 days. Track replies and iterate weekly."
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY
}

write_offer_pack_json(){
  OFFER_PACK_JSON="${OUT_DIR%/}/OfferPack.json"
  GREETING="${GREETING}" \
  NAME="${NAME}" \
  VERSION="${VERSION}" \
  PHI="${PHI}" \
  SEP="${SEP}" \
  LEP="${LEP}" \
  MAAT="${MAAT}" \
  ALIGNMENT="${ALIGNMENT}" \
  IDENTITY="${IDENTITY}" \
  NOW_UTC="${NOW_UTC}" \
  python3 - <<'PY' > "${OFFER_PACK_JSON}"
import json, os, time
greeting=os.environ.get("GREETING","")
name=os.environ.get("NAME","")
version=os.environ.get("VERSION","")
phi=os.environ.get("PHI","")
sep=os.environ.get("SEP","")
lep=os.environ.get("LEP","")
maat=os.environ.get("MAAT","")
alignment=os.environ.get("ALIGNMENT","")
identity=os.environ.get("IDENTITY","")
ts=os.environ.get("NOW_UTC","") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

disclaimers=[
  "This is general information and research support. Not financial, legal, or tax advice.",
  "No buy/sell signals. No price targets. No fund transfers. No private keys.",
  "Evidence-first: every claim should link to public sources or reproducible methods.",
]

offers=[
  {
    "sku":"PTN-DD-SNAPSHOT-24H",
    "name":"Due Diligence Snapshot (24h)",
    "buyer_profile":"Founders / communities who need a fast evidence pack",
    "deliverable":"DeliveryReport.json + DeliveryReport.md",
    "timeline":"24h",
    "price_model":"one_off",
    "pricing_placeholder_eur":250,
    "pricing_placeholder_usd":275,
    "scope":[
      "checklist-style risk map",
      "knowns vs unknowns to validate",
      "public evidence links + reproducible steps",
    ],
    "excludes":[
      "trading advice",
      "legal advice",
      "private keys / signing",
    ],
  },
  {
    "sku":"PTN-PULSE-WEEKLY",
    "name":"Weekly On-Chain Pulse",
    "buyer_profile":"Operators who want recurring updates for their community",
    "deliverable":"weekly JSON + readable summary",
    "timeline":"weekly",
    "price_model":"subscription",
    "pricing_placeholder_eur":300,
    "pricing_placeholder_usd":330,
    "scope":[
      "distribution/concentration summary",
      "major flow changes (public evidence only)",
      "what changed since last period",
    ],
    "excludes":[
      "buy/sell language",
      "price targets",
      "private data handling",
    ],
  },
  {
    "sku":"PTN-WHALE-ALERTS",
    "name":"Whale / Concentration Alerts",
    "buyer_profile":"Teams who want monitoring + weekly recap (noise-free)",
    "deliverable":"JSON alert feed + weekly recap",
    "timeline":"setup+weekly",
    "price_model":"subscription",
    "pricing_placeholder_eur":400,
    "pricing_placeholder_usd":440,
    "scope":[
      "large transfer flags",
      "concentration drift warnings",
      "weekly recap",
    ],
    "excludes":[
      "gated scraping",
      "personal data",
      "trading advice",
    ],
  },
]

out={
  "meta":{
    "greeting":greeting,
    "name":name,
    "version":version,
    "phi":phi,
    "protocols":{"SEP":sep,"LEP":lep,"MAAT":maat},
    "alignment":alignment,
    "identity":identity,
    "timestamp_utc":ts,
  },
  "offers":offers,
  "listing_copy":{
    "upwork":{
      "title":"Evidence-First Due Diligence Snapshot (24h, no trading advice) — JSON + Links",
      "body":"I deliver a client-ready evidence pack in 24h: structured JSON + readable summary with public links and reproducible steps. No buy/sell signals. No private keys. No fund transfers."
    },
    "fiverr":{
      "title":"I will create an evidence-first on-chain due diligence snapshot in 24h (no advice)",
      "body":"You receive a structured JSON evidence pack + readable summary with public links and reproducible steps. No trading advice. No keys. No transfers."
    },
    "x":{
      "post":"PTN Mercury: evidence-first due diligence snapshots (24h). JSON + summary + public links. No trading advice. DM for a sample outline."
    }
  },
  "outreach":{
    "dms":[
      "I deliver an evidence-first due diligence snapshot in 24h (no trading advice): JSON + summary + public links. Want a sample outline?",
      "If you share chain + contract, I’ll send a sample report structure (no keys, no transfers).",
      "I don’t do signals — I do evidence. Want a fast evidence pack you can share with your community?",
      "I can also run a weekly on-chain pulse (subscription): what changed + concentration + flow flags.",
      "If you’re open to a 15-minute scope call, I’ll propose 2 delivery options with 24h turnaround."
    ],
    "emails":[
      {
        "subject":"Evidence-first due diligence snapshot (24h, no trading advice)",
        "body":"I deliver a structured JSON evidence pack with public links + reproducible steps. No buy/sell signals, no private keys, no fund transfers. If you share chain + contract, I can send a sample outline."
      },
      {
        "subject":"Weekly on-chain pulse (subscription, no advice)",
        "body":"Weekly JSON + readable summary focused on concentration, flow changes, and what changed since last period — with public evidence links. No trading advice."
      },
      {
        "subject":"Scope call (15 minutes) → 24h delivery",
        "body":"If helpful, we can do a 15-minute scope call. I’ll propose a simple deliverables list and a 24h turnaround evidence pack format. No sensitive data required."
      }
    ]
  },
  "delivery_sop":{
    "steps":[
      {"title":"Intake","timebox":"10m","checklist":["chain + contract","2–10 public wallets (optional)","client goal"]},
      {"title":"Evidence Collection","timebox":"120m","checklist":["public explorer links","repro steps + timestamps","concentration + flow heuristics"]},
      {"title":"Draft Report","timebox":"120m","checklist":["DeliveryReport.json","DeliveryReport.md","disclaimers"]},
      {"title":"QA","timebox":"15m","checklist":["every claim has a link","no advice language","no secrets"]},
      {"title":"Delivery","timebox":"5m","checklist":["send JSON + MD","include next steps"]},
    ]
  },
  "daily_metric":{"metric":"offers_sent","target_per_day":10,"notes":"Track replies and iterate weekly."},
  "disclaimers":disclaimers,
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY
}

validate_offer_pack(){
  local out
  out="$(python3 "${VALIDATOR}" --schema "${SCHEMA_OFFER}" --json "${OFFER_PACK_JSON}" 2>&1 || true)"
  if echo "${out}" | grep -q "^[[]OK[]]"; then
    OFFER_PACK_SCHEMA_OK="true"
  else
    OFFER_PACK_SCHEMA_OK="false"
    ERROR_MSG="schema_validation_failed"
    printf "%s\n" "${out}" > "${ART%/}/offer_pack_schema_errors.txt" 2>/dev/null || true
    return 1
  fi
}

maybe_call_gateway(){
  [ -n "${GATEWAY_PACK_URL}" ] || return 0
  local ack="${ART%/}/gateway_ack.json"
  local res="${ART%/}/gateway_result.json"
  local payload="${ART%/}/gateway_payload.json"

  python3 - <<'PY' > "${payload}"
import json
payload={
  "prompt":"Output JSON only. Create 3 variants of listing copy and 10 outreach DMs for an evidence-first on-chain research service pack. Guardrails: no trading advice, no private keys, no fund transfers, no gated scraping.",
  "fast": True
}
print(json.dumps(payload, ensure_ascii=False))
PY

  if curl -sS --connect-timeout 2 --max-time 20 -H "Content-Type: application/json" \
    -d @"${payload}" "${GATEWAY_PACK_URL}" > "${ack}" 2>/dev/null; then
    PACK_SOURCE="gateway+template"
  else
    return 0
  fi

  local result_url
  result_url="$(python3 - <<'PY' "${ack}" 2>/dev/null
import json, sys
def find_key(o, key):
  if isinstance(o, dict):
    if key in o: return o.get(key)
    for v in o.values():
      r=find_key(v,key)
      if r: return r
  if isinstance(o, list):
    for v in o:
      r=find_key(v,key)
      if r: return r
  return None
try:
  d=json.load(open(sys.argv[1],"r",encoding="utf-8"))
except Exception:
  d={}
u=find_key(d,"result_url")
print(u or "")
PY
)"
  [ -n "${result_url}" ] || return 0

  curl -sS --connect-timeout 2 --max-time 20 "${result_url}" > "${res}" 2>/dev/null || true
}

smoke(){
  SMOKE_OK="true"
  SMOKE_REASONS=""

  need python3
  need curl

  if [ ! -d "${PTN_CORE}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}ptn_core_missing"
  fi

  SCHEMA_OFFER="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/offer_pack.schema.json"
  VALIDATOR="${PTN_CORE%/}/PTN_ECON_AI/validate_json.py"

  if [ ! -f "${SCHEMA_OFFER}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_offer_pack"
  fi
  if [ ! -f "${VALIDATOR}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}validator_missing"
  fi

  resolve_gateway
  if [ -n "${GATEWAY_BASE}" ]; then GATEWAY_HEALTH="$(http_code "${GATEWAY_BASE%/}/health")"; else GATEWAY_HEALTH="000"; fi

  if curl -sS --connect-timeout 2 --max-time 6 "https://example.com" >/dev/null 2>&1; then
    INTERNET_OK="true"
  else
    INTERNET_OK="false"
  fi

  say "[${NAME}] smoke_gateway_base=${GATEWAY_BASE}"
  say "[${NAME}] smoke_gateway_pack_path=${GATEWAY_PACK_PATH} source=${GATEWAY_SOURCE}"
  say "[${NAME}] smoke_gateway_health_code=${GATEWAY_HEALTH}"
  say "[${NAME}] smoke_internet_ok=${INTERNET_OK}"
  say "[${NAME}] smoke_ok=${SMOKE_OK} reasons=${SMOKE_REASONS}"

  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    return 1
  fi
  return 0
}

apply(){
  OUT_DIR="${PTN_CORE%/}/PTN_PRODUCTS/MERCURY_REVENUE_PACKS/${STAMP}"
  mkdir -p "${OUT_DIR}" >/dev/null 2>&1 || true

  write_templates
  write_offer_pack_json

  validate_offer_pack
  maybe_call_gateway
}

main(){
  if [ "${1:-}" = "smoke" ] || [ "${1:-}" = "apply" ]; then
    MODE="$1"
    shift || true
  fi

  trap 'finalize "$?"' EXIT
  trap on_signal INT
  trap on_signal TERM

  ROOT="$(detect_root)"
  PTN_CORE="${ROOT%/}/PTN_CORE"
  NOW_UTC="$(utc_iso)"

  BASE_STAMP="${PTN_SPRINT_STAMP:-$(utc_stamp)}"
  RUN_DIR="${PTN_CORE%/}/.ptn_runtime/PTN_REPORTS/ECON_AI"
  mkdir -p "${RUN_DIR}" >/dev/null 2>&1 || true
  STAMP="$(choose_stamp "${BASE_STAMP}" "${RUN_DIR}")"
  RUN_DIR="${RUN_DIR%/}/${STAMP}"
  ART="${RUN_DIR%/}/ARTIFACTS"
  SUMMARY_TXT="${RUN_DIR%/}/SUMMARY.txt"
  REPORT_JSON="${RUN_DIR%/}/REPORT.json"
  mkdir -p "${ART}" >/dev/null 2>&1 || true

  say "${GREETING}"
  hr
  say "[${NAME}] version=${VERSION}"
  say "[${NAME}] phi=${PHI} | ${SEP} | ${LEP} | ${MAAT}"
  say "[${NAME}] alignment=${ALIGNMENT}"
  say "[${NAME}] identity=${IDENTITY}"
  say "[${NAME}] timestamp_utc=${NOW_UTC}"
  say "[${NAME}] root=${ROOT}"
  say "[${NAME}] ptn_core=${PTN_CORE}"
  say "[${NAME}] run_dir=${RUN_DIR}"
  hr

  say "[${NAME}] SMOKE_BEGIN"
  smoke || { say "[${NAME}] SMOKE_FAIL"; exit 10; }
  say "[${NAME}] SMOKE_OK"
  hr

  if [ "${MODE}" = "smoke" ]; then
    return 0
  fi

  say "[${NAME}] APPLY_BEGIN"
  apply
  say "[${NAME}] APPLY_DONE"
}

main "$@"
