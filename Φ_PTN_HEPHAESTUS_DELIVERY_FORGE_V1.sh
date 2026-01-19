#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1"
VERSION="0.2.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Hephaestus Delivery Forge: generates DeliveryReport.json + DeliveryReport.md with public evidence links and reproducible steps. No advice. Runs SMOKE then APPLY. Always emits SUMMARY.txt + REPORT.json."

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

SCHEMA_DELIVERY=""; VALIDATOR=""
DELIVERY_REPORT_JSON=""
DELIVERY_REPORT_MD=""

CHAIN="base"
CONTRACT="TBD"
PROJECT="PTN Client Delivery"
CLIENT="Client"
OFFER_SKU="PTN-DD-SNAPSHOT-24H"
PROJECT_URL=""
LEAD_ID=""
LEADLIST_JSON=""
DELIVERABLE_ID=""
PLACEHOLDERS_OK="true"

SMOKE_OK="false"
SMOKE_REASONS=""
SCHEMA_OK="false"

ERROR_MSG=""

usage(){
  cat <<'TXT'
Usage:
  bash Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh [smoke|apply] --chain <chain> --contract <0x..|TBD> --project <name> --client <name> [--offer_sku <sku>] [--project_url <url>] [--lead_id <id>] [--lead_list <path>] [--deliverable_id <id>]
TXT
}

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
    printf "%s\n" "chain=${CHAIN}"
    printf "%s\n" "contract=${CONTRACT}"
    printf "%s\n" "project=${PROJECT}"
    printf "%s\n" "client=${CLIENT}"
    printf "%s\n" "deliverable_id=${DELIVERABLE_ID}"
    printf "%s\n" "placeholders_ok=${PLACEHOLDERS_OK}"
    printf "%s\n" ""
    printf "%s\n" "smoke_ok=${SMOKE_OK}"
    printf "%s\n" "smoke_reasons=${SMOKE_REASONS}"
    printf "%s\n" "delivery_schema_ok=${SCHEMA_OK}"
    printf "%s\n" ""
    printf "%s\n" "outputs:"
    printf "%s\n" "delivery_report_json=${DELIVERY_REPORT_JSON}"
    printf "%s\n" "delivery_report_md=${DELIVERY_REPORT_MD}"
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
  MODE="${MODE}" CHAIN="${CHAIN}" CONTRACT="${CONTRACT}" PROJECT="${PROJECT}" CLIENT="${CLIENT}" \
  OFFER_SKU="${OFFER_SKU}" PROJECT_URL="${PROJECT_URL}" LEAD_ID="${LEAD_ID}" LEADLIST_JSON="${LEADLIST_JSON}" \
  DELIVERABLE_ID="${DELIVERABLE_ID}" PLACEHOLDERS_OK="${PLACEHOLDERS_OK}" \
  SMOKE_OK="${SMOKE_OK}" SMOKE_REASONS="${SMOKE_REASONS}" SCHEMA_OK="${SCHEMA_OK}" \
  DELIVERY_REPORT_JSON="${DELIVERY_REPORT_JSON}" DELIVERY_REPORT_MD="${DELIVERY_REPORT_MD}" SCHEMA_DELIVERY="${SCHEMA_DELIVERY}" \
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
  "smoke": {"ok": b(os.environ.get("SMOKE_OK","")), "reasons": split_reasons(os.environ.get("SMOKE_REASONS",""))},
  "apply":{
    "ok": apply_ok,
    "reasons": split_reasons(os.environ.get("ERROR_MSG","")),
    "outputs":{
      "delivery_report_json": os.environ.get("DELIVERY_REPORT_JSON",""),
      "delivery_report_md": os.environ.get("DELIVERY_REPORT_MD",""),
      "delivery_schema": os.environ.get("SCHEMA_DELIVERY",""),
      "delivery_schema_ok": b(os.environ.get("SCHEMA_OK","")),
      "offer_sku": os.environ.get("OFFER_SKU",""),
      "project_url": os.environ.get("PROJECT_URL",""),
      "lead_id": os.environ.get("LEAD_ID",""),
      "lead_list_json": os.environ.get("LEADLIST_JSON",""),
    },
  },
  "kpi": {},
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

parse_args(){
  if [ "${1:-}" = "smoke" ] || [ "${1:-}" = "apply" ]; then
    MODE="$1"
    shift || true
  fi

  while [ $# -gt 0 ]; do
    case "$1" in
      --chain) CHAIN="${2:-}"; shift 2 ;;
      --contract) CONTRACT="${2:-}"; shift 2 ;;
      --project) PROJECT="${2:-}"; shift 2 ;;
      --client) CLIENT="${2:-}"; shift 2 ;;
      --offer_sku) OFFER_SKU="${2:-}"; shift 2 ;;
      --project_url) PROJECT_URL="${2:-}"; shift 2 ;;
      --lead_id) LEAD_ID="${2:-}"; shift 2 ;;
      --lead_list) LEADLIST_JSON="${2:-}"; shift 2 ;;
      --deliverable_id) DELIVERABLE_ID="${2:-}"; shift 2 ;;
      -h|--help) usage; exit 0 ;;
      *)
        ERROR_MSG="unknown_arg:$1"
        usage
        exit 2
        ;;
    esac
  done
}

validate_inputs(){
  PLACEHOLDERS_OK="false"

  if [ -z "${CHAIN}" ]; then CHAIN="base"; fi
  if [ -z "${CONTRACT}" ]; then CONTRACT="TBD"; fi
  if [ -z "${PROJECT}" ]; then PROJECT="PTN Client Delivery"; fi
  if [ -z "${CLIENT}" ]; then CLIENT="Client"; fi

  if [ -z "${DELIVERABLE_ID}" ]; then
    DELIVERABLE_ID="delivery_${STAMP}"
  fi

  if [ "${CONTRACT}" = "TBD" ] || [ "${CONTRACT}" = "PLACEHOLDER" ]; then
    PLACEHOLDERS_OK="true"
    return 0
  fi

  if [ "${CONTRACT}" = "0x0000000000000000000000000000000000000000" ]; then
    PLACEHOLDERS_OK="true"
    return 0
  fi

  if echo "${CONTRACT}" | grep -qE "^0x[0-9a-fA-F]{40}$"; then
    PLACEHOLDERS_OK="false"
    return 0
  fi

  ERROR_MSG="invalid_contract_format"
  return 1
}

explorer_base(){
  case "${CHAIN}" in
    base) printf "%s" "https://basescan.org" ;;
    eth|ethereum) printf "%s" "https://etherscan.io" ;;
    polygon) printf "%s" "https://polygonscan.com" ;;
    arbitrum) printf "%s" "https://arbiscan.io" ;;
    optimism) printf "%s" "https://optimistic.etherscan.io" ;;
    *) printf "%s" "" ;;
  esac
}

smoke(){
  SMOKE_OK="true"
  SMOKE_REASONS=""

  need python3

  if [ ! -d "${PTN_CORE}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}ptn_core_missing"
  fi

  SCHEMA_DELIVERY="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/delivery_report.schema.json"
  VALIDATOR="${PTN_CORE%/}/PTN_ECON_AI/validate_json.py"
  if [ ! -f "${SCHEMA_DELIVERY}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_delivery_report"
  fi
  if [ ! -f "${VALIDATOR}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}validator_missing"
  fi

  validate_inputs || {
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}invalid_input"
  }

  say "[${NAME}] smoke_ok=${SMOKE_OK} reasons=${SMOKE_REASONS}"
  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    return 1
  fi
  return 0
}

write_delivery_report(){
  DELIVERY_REPORT_JSON="${RUN_DIR%/}/DeliveryReport.json"
  DELIVERY_REPORT_MD="${RUN_DIR%/}/DeliveryReport.md"

  local explorer
  explorer="$(explorer_base)"

  GREETING="${GREETING}" NAME="${NAME}" VERSION="${VERSION}" PHI="${PHI}" SEP="${SEP}" LEP="${LEP}" MAAT="${MAAT}" \
  ALIGNMENT="${ALIGNMENT}" IDENTITY="${IDENTITY}" NOW_UTC="${NOW_UTC}" \
  CHAIN="${CHAIN}" CONTRACT="${CONTRACT}" PROJECT="${PROJECT}" CLIENT="${CLIENT}" \
  OFFER_SKU="${OFFER_SKU}" PROJECT_URL="${PROJECT_URL}" LEAD_ID="${LEAD_ID}" \
  DELIVERABLE_ID="${DELIVERABLE_ID}" PLACEHOLDERS_OK="${PLACEHOLDERS_OK}" EXPLORER="${explorer}" \
  python3 - <<'PY' > "${DELIVERY_REPORT_JSON}"
import json, os, time

def now_utc():
  return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

chain=os.environ.get("CHAIN","base")
contract=os.environ.get("CONTRACT","TBD")
explorer=os.environ.get("EXPLORER","")
project=os.environ.get("PROJECT","PTN Client Delivery")
client=os.environ.get("CLIENT","Client")
deliverable_id=os.environ.get("DELIVERABLE_ID","delivery")
offer_sku=(os.environ.get("OFFER_SKU","") or "").strip()
project_url=(os.environ.get("PROJECT_URL","") or "").strip()
lead_id=(os.environ.get("LEAD_ID","") or "").strip()
placeholders_ok=os.environ.get("PLACEHOLDERS_OK","true").lower() in ("1","true","yes","y","ok")

links=[]
if project_url.startswith("http://") or project_url.startswith("https://"):
  links.append({"label":"Project URL","url": project_url})

if explorer and contract and contract not in ("TBD","PLACEHOLDER"):
  links.append({"label":"Contract (address)","url": f"{explorer}/address/{contract}"})
  links.append({"label":"Contract (token)","url": f"{explorer}/token/{contract}"})

if not links:
  links=[{"label":"Contract (placeholder)","url":"https://example.com"}]

disclaimers=[
  "This is general information and research support. Not financial, legal, or tax advice.",
  "No buy/sell signals. No price targets. No fund transfers. No private keys.",
  "Evidence-first: every claim should link to public evidence or a reproducible method.",
]

subject={
  "project": project,
  "client": client,
  "chain": chain,
  "contract": contract,
  "deliverable_id": deliverable_id,
  "placeholders_ok": placeholders_ok,
}
if offer_sku:
  subject["offer_sku"]=offer_sku
if lead_id:
  subject["lead_id"]=lead_id
if project_url.startswith("http://") or project_url.startswith("https://"):
  subject["project_url"]=project_url

out={
  "meta":{
    "greeting": os.environ.get("GREETING",""),
    "name": os.environ.get("NAME",""),
    "version": os.environ.get("VERSION",""),
    "phi": os.environ.get("PHI",""),
    "protocols": {"SEP": os.environ.get("SEP",""), "LEP": os.environ.get("LEP",""), "MAAT": os.environ.get("MAAT","")},
    "alignment": os.environ.get("ALIGNMENT",""),
    "identity": os.environ.get("IDENTITY",""),
    "timestamp_utc": os.environ.get("NOW_UTC","") or now_utc(),
  },
  "subject": subject,
  "evidence_links": links,
  "reproducible_method":{
    "steps":[
      "Open the public explorer link(s) for the contract or project URL.",
      "Record timestamps and URLs for every referenced observation.",
      "Summarize distribution and concentration using public holder pages (if available).",
      "List unknowns explicitly (what cannot be verified from public data).",
    ]
  },
  "findings":{
    "summary":"Template delivery report. Populate with measured observations and evidence links. No advice language.",
    "risk_flags":[
      "placeholder_findings: replace with measured flags",
    ],
    "unknowns":[
      "team wallets not provided",
      "treasury wallets not provided",
      "off-chain agreements not observable from public data",
    ]
  },
  "next_steps":[
    "Provide 2–10 known public wallets (team/treasury) to improve accuracy.",
    "Confirm chain + contract (and project URL if applicable).",
    "Decide cadence: weekly pulse vs one-off snapshot.",
  ],
  "disclaimers": disclaimers,
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY

  cat > "${DELIVERY_REPORT_MD}" <<MD
# Delivery Report (No Advice)

Project: ${PROJECT}  
Client: ${CLIENT}  
Offer SKU: ${OFFER_SKU}  
Chain: ${CHAIN}  
Contract: ${CONTRACT}  
Deliverable ID: ${DELIVERABLE_ID}  
Project URL: ${PROJECT_URL}

## Disclaimers
- This is general information and research support. Not financial, legal, or tax advice.
- No buy/sell signals. No price targets. No fund transfers. No private keys.
- Evidence-first: every claim should link to public evidence or a reproducible method.

## Evidence Links (Template)
- ${PROJECT_URL}
- ${explorer}/address/${CONTRACT}
- ${explorer}/token/${CONTRACT}

## Reproducible Method (Template)
1) Open the public explorer link(s) for the contract or project URL.
2) Record timestamps and URLs for every referenced observation.
3) Summarize distribution and concentration using public holder pages (if available).
4) List unknowns explicitly.
MD
}

validate_delivery_schema(){
  local out
  out="$(python3 "${VALIDATOR}" --schema "${SCHEMA_DELIVERY}" --json "${DELIVERY_REPORT_JSON}" 2>&1 || true)"
  if echo "${out}" | grep -q "^[[]OK[]]"; then
    SCHEMA_OK="true"
    return 0
  fi
  SCHEMA_OK="false"
  ERROR_MSG="schema_validation_failed"
  printf "%s\n" "${out}" > "${ART%/}/delivery_schema_errors.txt" 2>/dev/null || true
  return 1
}

apply(){
  write_delivery_report
  validate_delivery_schema
}

main(){
  parse_args "$@"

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
  GREETING="${GREETING}" NAME="${NAME}" VERSION="${VERSION}" PHI="${PHI}" SEP="${SEP}" LEP="${LEP}" MAAT="${MAAT}" \
  ALIGNMENT="${ALIGNMENT}" IDENTITY="${IDENTITY}" NOW_UTC="${NOW_UTC}" \
  CHAIN="${CHAIN}" CONTRACT="${CONTRACT}" PROJECT="${PROJECT}" CLIENT="${CLIENT}" DELIVERABLE_ID="${DELIVERABLE_ID}" \
  PLACEHOLDERS_OK="${PLACEHOLDERS_OK}" EXPLORER="$(explorer_base)" \
  apply || { say "[${NAME}] APPLY_FAIL"; exit 12; }
  say "[${NAME}] APPLY_DONE"
}

main "$@"
