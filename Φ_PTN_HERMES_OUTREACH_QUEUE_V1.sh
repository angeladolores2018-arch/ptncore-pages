#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_HERMES_OUTREACH_QUEUE_V1"
VERSION="0.2.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Hermes Outreach Queue: generates OUTREACH_QUEUE.jsonl + templates/tracker + KPI snapshot (NO auto-send). Runs SMOKE then APPLY. Always emits SUMMARY.txt + REPORT.json."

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
day_compact(){ date -u +"%Y%m%d" 2>/dev/null || date +"%Y%m%d"; }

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

ROOT=""; PTN_CORE=""; NOW_UTC=""; DAY=""
BASE_STAMP=""; STAMP=""
RUN_DIR=""; ART=""; SUMMARY_TXT=""; REPORT_JSON=""

LEADS_DIR=""
LEADLIST_JSON=""
LEADS_JSONL=""
OUTREACH_QUEUE_JSONL=""
TEMPLATES_MD=""
TRACKER_MD=""
KPI_JSON=""

VALIDATOR=""
SCHEMA_QUEUE=""
SCHEMA_KPI=""
SCHEMA_LEADLIST=""

KPI_UPDATER=""

SMOKE_OK="false"; SMOKE_REASONS=""
APPLY_OK="false"; APPLY_REASONS=""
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
    printf "%s\n" "apply_ok=${APPLY_OK}"
    printf "%s\n" "apply_reasons=${APPLY_REASONS}"
    printf "%s\n" ""
    printf "%s\n" "inputs:"
    printf "%s\n" "lead_list_json=${LEADLIST_JSON}"
    printf "%s\n" "leads_jsonl=${LEADS_JSONL}"
    printf "%s\n" ""
    printf "%s\n" "outputs:"
    printf "%s\n" "outreach_queue_jsonl=${OUTREACH_QUEUE_JSONL}"
    printf "%s\n" "templates_md=${TEMPLATES_MD}"
    printf "%s\n" "tracker_md=${TRACKER_MD}"
    printf "%s\n" "kpi_json=${KPI_JSON}"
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
  MODE="${MODE}" SMOKE_OK="${SMOKE_OK}" SMOKE_REASONS="${SMOKE_REASONS}" APPLY_OK="${APPLY_OK}" APPLY_REASONS="${APPLY_REASONS}" \
  LEADLIST_JSON="${LEADLIST_JSON}" LEADS_JSONL="${LEADS_JSONL}" OUTREACH_QUEUE_JSONL="${OUTREACH_QUEUE_JSONL}" \
  TEMPLATES_MD="${TEMPLATES_MD}" TRACKER_MD="${TRACKER_MD}" KPI_JSON="${KPI_JSON}" \
  FINAL_STATUS="${status}" EXIT_CODE="${rc}" ERROR_MSG="${ERROR_MSG}" \
  python3 - <<'PY' > "${REPORT_JSON}" 2>/dev/null || true
import json, os

def b(x): return str(x or "").strip().lower() in ("1","true","yes","y","ok")

def split_reasons(s):
  parts=[p.strip() for p in (s or "").split(";")]
  return [p for p in parts if p]

kpi={}
try:
  kp=os.environ.get("KPI_JSON","")
  if kp:
    kpi=json.load(open(kp,"r",encoding="utf-8"))
except Exception:
  kpi={}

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
  },
  "apply":{
    "ok": b(os.environ.get("APPLY_OK","")),
    "reasons": split_reasons(os.environ.get("APPLY_REASONS","")),
    "outputs":{
      "outreach_queue_jsonl": os.environ.get("OUTREACH_QUEUE_JSONL",""),
      "templates_md": os.environ.get("TEMPLATES_MD",""),
      "tracker_md": os.environ.get("TRACKER_MD",""),
      "kpi_json": os.environ.get("KPI_JSON",""),
      "lead_list_json": os.environ.get("LEADLIST_JSON",""),
      "leads_jsonl": os.environ.get("LEADS_JSONL",""),
    },
  },
  "kpi": kpi,
  "final_status": os.environ.get("FINAL_STATUS",""),
  "exit_code": int(os.environ.get("EXIT_CODE","1") or "1"),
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

usage(){
  cat <<'TXT'
Usage:
  bash Φ_PTN_HERMES_OUTREACH_QUEUE_V1.sh [smoke|apply]
TXT
}

parse_args(){
  if [ "${1:-}" = "smoke" ] || [ "${1:-}" = "apply" ]; then
    MODE="$1"
    shift || true
  fi
  if [ $# -gt 0 ]; then
    usage
    exit 2
  fi
}

validate_file(){
  local label="$1" schema="$2" mode="$3" path="$4"
  local out="${ART%/}/validate_${label}.txt"
  if [ "${mode}" = "jsonl" ]; then
    python3 "${VALIDATOR}" --schema "${schema}" --jsonl "${path}" > "${out}" 2>&1 || return 1
  else
    python3 "${VALIDATOR}" --schema "${schema}" --json "${path}" > "${out}" 2>&1 || return 1
  fi
  return 0
}

smoke(){
  SMOKE_OK="true"
  SMOKE_REASONS=""

  need python3

  if [ ! -d "${PTN_CORE}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}ptn_core_missing"
  fi

  LEADS_DIR="${PTN_CORE%/}/PTN_LEADS"
  mkdir -p "${LEADS_DIR}" >/dev/null 2>&1 || true
  if [ ! -w "${LEADS_DIR}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}leads_dir_not_writable"
  fi

  VALIDATOR="${PTN_CORE%/}/PTN_ECON_AI/validate_json.py"
  SCHEMA_QUEUE="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/outreach_queue_item.schema.json"
  SCHEMA_KPI="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/kpi.schema.json"
  SCHEMA_LEADLIST="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/lead_list.schema.json"
  KPI_UPDATER="${PTN_CORE%/}/PTN_ECON_AI/ptn_kpi_update.py"

  if [ ! -f "${VALIDATOR}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}validator_missing"; fi
  if [ ! -f "${SCHEMA_QUEUE}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_outreach_queue"; fi
  if [ ! -f "${SCHEMA_KPI}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_kpi"; fi
  if [ ! -f "${SCHEMA_LEADLIST}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_lead_list"; fi
  if [ ! -f "${KPI_UPDATER}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}kpi_updater_missing"; fi

  say "[${NAME}] smoke_ok=${SMOKE_OK} reasons=${SMOKE_REASONS}"
  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    return 1
  fi
  return 0
}

write_templates(){
  TEMPLATES_MD="${RUN_DIR%/}/TEMPLATES.md"
  cat > "${TEMPLATES_MD}" <<'MD'
# Outreach Templates (NO Auto-Send)

These are templates only. Sending is manual and must follow platform rules and consent expectations.

## DM Templates (IDs: dm_01 ... dm_10)
dm_01: Quick question: do you want an evidence-first due diligence snapshot in 24h (no trading advice)? I can share a sample outline.
dm_02: I deliver a structured JSON evidence pack (links + reproducible steps) in 24h. If you share chain + contract, I’ll send a sample structure.
dm_03: I don’t do signals. I do evidence. Want a weekly on-chain pulse report for your community (JSON + summary)?
dm_04: If you already have public wallets (treasury/team), I can map concentration + risk flags with public evidence links.
dm_05: I can produce a “what changed this week” report for holders: flows + concentration + unknowns to verify (no advice).
dm_06: I can tailor the JSON schema to your dashboard and keep everything reproducible and non-sensitive.
dm_07: I can send a mini 1-page outline first so you can judge fit before committing.
dm_08: If you’re launching, I can prepare a transparency-style evidence pack format for your community.
dm_09: If you reply with the chain + contract, I’ll return a scope + timeline + deliverables (no keys, no transfers).
dm_10: Are you open to a 15-minute scope call? If yes, I’ll propose 2 delivery options and a 24h turnaround.

## Email Templates (3)
Subject: Evidence-first due diligence snapshot (24h, no trading advice)
Body: I deliver a structured JSON evidence pack with public links + reproducible steps. No buy/sell signals, no private keys, no fund transfers. If you share chain + contract + 2–5 known wallets, I can send a sample outline.

Subject: Weekly on-chain pulse report (subscription, no advice)
Body: You get a weekly JSON + readable summary focused on concentration, major flow changes, and what changed since last period — with public evidence links. No trading advice.

Subject: Scope call (15 minutes) → 24h delivery
Body: If helpful, we can do a 15-minute scope call. I’ll propose a simple deliverables list and a 24h turnaround evidence pack format. No sensitive data required.
MD
}

write_tracker(){
  TRACKER_MD="${RUN_DIR%/}/TRACKER.md"
  cat > "${TRACKER_MD}" <<'MD'
# Tracking (Manual Workflow)

## Source of Truth
Track outcomes using the lead event log (`PTN_LEADS/leads_YYYYMMDD.jsonl`) via the Apollo Lead Pipeline.

## After You Send a Message
1) Send manually (platform-native).
2) Record it:
   - `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_sent --lead_id "<lead_id>"`

## When You Get a Reply
- `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_reply --lead_id "<lead_id>" --notes "short reply excerpt"`

## When a Call Is Booked
- `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_booked --lead_id "<lead_id>" --notes "call date/time"`

## When You Get Paid (Paid Order)
- `bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh apply mark_won --lead_id "<lead_id>" --value_usd 250 --notes "paid"`

## KPI Snapshot
KPI is computed from the events log and written to `PTN_LEADS/kpi_YYYYMMDD.json`.
MD
}

generate_queue(){
  OUTREACH_QUEUE_JSONL="${LEADS_DIR%/}/outreach_queue_${DAY}.jsonl"
  LEADLIST_JSON="${LEADS_DIR%/}/LeadList.json"
  LEADS_JSONL="${LEADS_DIR%/}/leads_${DAY}.jsonl"
  KPI_JSON="${LEADS_DIR%/}/kpi_${DAY}.json"

  python3 - <<'PY' "${LEADLIST_JSON}" "${OUTREACH_QUEUE_JSONL}" "${NOW_UTC}"
import json, sys

lead_list_path=sys.argv[1]
queue_path=sys.argv[2]
now_utc=sys.argv[3]

def load_leads(path):
  try:
    d=json.load(open(path,"r",encoding="utf-8"))
  except Exception:
    return []
  leads=d.get("leads",[])
  if not isinstance(leads,list):
    return []
  out=[]
  for x in leads:
    if not isinstance(x, dict):
      continue
    lid=str(x.get("lead_id","") or "").strip()
    if not lid:
      continue
    out.append(x)
  return out

def choose_template(offer_sku):
  sku=str(offer_sku or "")
  if sku == "PTN-DD-SNAPSHOT-24H":
    return "dm_01"
  if sku == "PTN-PULSE-WEEKLY":
    return "dm_03"
  if sku == "PTN-WHALE-ALERTS":
    return "dm_04"
  return "dm_02"

leads=load_leads(lead_list_path)
items=[]
target=10

for i, lead in enumerate(leads[:target], start=1):
  items.append({
    "timestamp_utc": now_utc,
    "id": f"oq_{i:02d}",
    "lead_id": str(lead.get("lead_id","")),
    "channel": str(lead.get("channel","") or "unknown"),
    "template_id": choose_template(lead.get("offer_sku","")),
    "personalization_fields": {
      "lead_name": str(lead.get("name","") or ""),
      "offer_sku": str(lead.get("offer_sku","") or ""),
    },
    "status": "todo",
    "timestamps": {"created_utc": now_utc},
    "notes": "",
  })

while len(items) < target:
  i=len(items)+1
  items.append({
    "timestamp_utc": now_utc,
    "id": f"oq_{i:02d}",
    "lead_id": f"lead_placeholder_{i:02d}",
    "channel": "manual",
    "template_id": "dm_01",
    "personalization_fields": {"lead_name": "", "offer_sku": "PTN-DD-SNAPSHOT-24H"},
    "status": "todo",
    "timestamps": {"created_utc": now_utc},
    "notes": "placeholder (replace with a real lead)",
  })

with open(queue_path,"w",encoding="utf-8") as f:
  for obj in items:
    f.write(json.dumps(obj, ensure_ascii=False) + "\n")
PY
}

compute_kpi(){
  if [ -f "${LEADS_JSONL}" ]; then
    python3 "${KPI_UPDATER}" --events "${LEADS_JSONL}" --out "${KPI_JSON}" --day "${DAY}" --timestamp-utc "${NOW_UTC}" --notes "computed from lead events" >/dev/null 2>&1 || true
  fi
  if [ ! -f "${KPI_JSON}" ]; then
    python3 - <<'PY' "${KPI_JSON}" "${DAY}" "${NOW_UTC}"
import json, sys
out={
  "timestamp_utc": sys.argv[3],
  "day": sys.argv[2],
  "offers_sent": 0,
  "replies": 0,
  "calls_booked": 0,
  "paid_orders": 0,
  "revenue_usd": 0,
  "notes": "default (no events log yet)",
}
json.dump(out, open(sys.argv[1],"w",encoding="utf-8"), ensure_ascii=False, indent=2)
open(sys.argv[1],"a",encoding="utf-8").write("\n")
PY
  fi
}

apply(){
  APPLY_OK="true"
  APPLY_REASONS=""

  mkdir -p "${LEADS_DIR}" >/dev/null 2>&1 || true
  generate_queue
  write_templates
  write_tracker
  compute_kpi

  if ! validate_file "outreach_queue" "${SCHEMA_QUEUE}" "jsonl" "${OUTREACH_QUEUE_JSONL}"; then
    APPLY_OK="false"
    APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}outreach_queue_schema_fail"
  fi

  if ! validate_file "kpi" "${SCHEMA_KPI}" "json" "${KPI_JSON}"; then
    APPLY_OK="false"
    APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}kpi_schema_fail"
  fi

  say "[${NAME}] apply_ok=${APPLY_OK} reasons=${APPLY_REASONS}"
  if [ "${APPLY_OK}" != "true" ]; then
    ERROR_MSG="apply_failed:${APPLY_REASONS}"
    return 1
  fi
  return 0
}

main(){
  parse_args "$@"

  trap 'finalize "$?"' EXIT
  trap on_signal INT
  trap on_signal TERM

  ROOT="$(detect_root)"
  PTN_CORE="${ROOT%/}/PTN_CORE"
  NOW_UTC="$(utc_iso)"
  DAY="$(day_compact)"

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
    APPLY_OK="false"
    return 0
  fi

  say "[${NAME}] APPLY_BEGIN"
  apply || { say "[${NAME}] APPLY_FAIL"; exit 12; }
  say "[${NAME}] APPLY_DONE"
}

main "$@"
