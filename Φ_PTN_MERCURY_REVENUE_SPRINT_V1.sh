#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_MERCURY_REVENUE_SPRINT_V1"
VERSION="0.2.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Mercury Revenue Sprint: orchestrates a daily sell + follow-up + deliver loop (NO auto-send). Runs SMOKE then APPLY. Always emits SUMMARY.txt + REPORT.json."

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

latest_dir_with_prefix(){
  local parent="$1" prefix="$2"
  local found=""
  found="$(ls -1dt "${parent%/}/${prefix}"*/ 2>/dev/null | head -n 1 || true)"
  found="${found%/}"
  printf "%s" "${found}"
}

json_get(){
  local file="$1" key="$2"
  python3 - <<'PY' "$file" "$key" 2>/dev/null || true
import json, sys
p=sys.argv[1]; k=sys.argv[2]
try:
  d=json.load(open(p,"r",encoding="utf-8"))
except Exception:
  d={}
cur=d
for part in k.split("."):
  if isinstance(cur, dict) and part in cur:
    cur=cur[part]
  else:
    cur=None
    break
if cur is None:
  print("")
else:
  print(cur if isinstance(cur,str) else json.dumps(cur,ensure_ascii=False))
PY
}

MODE="apply"

SELF_DIR=""
ROOT=""; PTN_CORE=""; NOW_UTC=""; DAY=""
BASE_STAMP=""; STAMP=""
RUN_DIR=""; ART=""; SUMMARY_TXT=""; REPORT_JSON=""

REPORTS_ROOT=""; ECON_REPORTS_ROOT=""
BUNDLE_DIR=""

VALIDATOR=""
SCHEMA_OFFER=""; SCHEMA_LEADLIST=""; SCHEMA_QUEUE=""; SCHEMA_DELIVERY=""; SCHEMA_KPI=""

S_OFFER=""
S_LEADS=""
S_QUEUE=""
S_DELIVERY=""
S_LEARNING=""

SMOKE_OK="false"; SMOKE_REASONS=""
APPLY_OK="false"; APPLY_REASONS=""
ERROR_MSG=""

OFFER_RUN_DIR=""; OFFER_REPORT=""; OFFER_OUT_DIR=""; OFFER_PACK_JSON=""
LEADS_RUN_DIR=""; LEADS_REPORT=""; LEADLIST_JSON=""; LEADS_JSONL=""; METRICS_JSON=""
QUEUE_RUN_DIR=""; QUEUE_REPORT=""; OUTREACH_QUEUE_JSONL=""; TEMPLATES_MD=""; TRACKER_MD=""; KPI_JSON=""
DELIVERY_RUN_DIR=""; DELIVERY_REPORT=""; DELIVERY_REPORT_JSON=""; DELIVERY_REPORT_MD=""
LEARNING_RUN_DIR=""; LEARNING_REPORT=""; LEARNING_NOTES_MD=""; NEXT_DAY_PLAN_MD=""

DAILY_ACTIONS_MD=""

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
    printf "%s\n" "bundle_dir=${BUNDLE_DIR}"
    printf "%s\n" "daily_actions_md=${DAILY_ACTIONS_MD}"
    printf "%s\n" ""
    printf "%s\n" "module_reports:"
    printf "%s\n" "offer_factory=${OFFER_REPORT}"
    printf "%s\n" "lead_pipeline=${LEADS_REPORT}"
    printf "%s\n" "outreach_queue=${QUEUE_REPORT}"
    printf "%s\n" "delivery_forge=${DELIVERY_REPORT}"
    printf "%s\n" "learning_loop=${LEARNING_REPORT}"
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
  BUNDLE_DIR="${BUNDLE_DIR}" DAILY_ACTIONS_MD="${DAILY_ACTIONS_MD}" \
  OFFER_REPORT="${OFFER_REPORT}" LEADS_REPORT="${LEADS_REPORT}" QUEUE_REPORT="${QUEUE_REPORT}" DELIVERY_REPORT="${DELIVERY_REPORT}" LEARNING_REPORT="${LEARNING_REPORT}" \
  OFFER_OUT_DIR="${OFFER_OUT_DIR}" OFFER_PACK_JSON="${OFFER_PACK_JSON}" LEADLIST_JSON="${LEADLIST_JSON}" OUTREACH_QUEUE_JSONL="${OUTREACH_QUEUE_JSONL}" \
  DELIVERY_REPORT_JSON="${DELIVERY_REPORT_JSON}" KPI_JSON="${KPI_JSON}" \
  FINAL_STATUS="${status}" EXIT_CODE="${rc}" ERROR_MSG="${ERROR_MSG}" \
  python3 - <<'PY' > "${REPORT_JSON}" 2>/dev/null || true
import json, os

def b(x): return str(x or "").strip().lower() in ("1","true","yes","y","ok")

def split_reasons(s):
  parts=[p.strip() for p in (s or "").split(";")]
  return [p for p in parts if p]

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
      "bundle_dir": os.environ.get("BUNDLE_DIR",""),
      "daily_actions_md": os.environ.get("DAILY_ACTIONS_MD",""),
      "offer_out_dir": os.environ.get("OFFER_OUT_DIR",""),
      "offer_pack_json": os.environ.get("OFFER_PACK_JSON",""),
      "lead_list_json": os.environ.get("LEADLIST_JSON",""),
      "outreach_queue_jsonl": os.environ.get("OUTREACH_QUEUE_JSONL",""),
      "delivery_report_json": os.environ.get("DELIVERY_REPORT_JSON",""),
      "kpi_json": os.environ.get("KPI_JSON",""),
    },
    "modules":{
      "offer_factory_report": os.environ.get("OFFER_REPORT",""),
      "lead_pipeline_report": os.environ.get("LEADS_REPORT",""),
      "outreach_queue_report": os.environ.get("QUEUE_REPORT",""),
      "delivery_forge_report": os.environ.get("DELIVERY_REPORT",""),
      "learning_loop_report": os.environ.get("LEARNING_REPORT",""),
    },
  },
  "kpi":{},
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
  bash Φ_PTN_MERCURY_REVENUE_SPRINT_V1.sh [smoke|apply]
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

smoke(){
  SMOKE_OK="true"
  SMOKE_REASONS=""

  need bash
  need python3

  if [ ! -d "${PTN_CORE}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}ptn_core_missing"
  fi

  VALIDATOR="${PTN_CORE%/}/PTN_ECON_AI/validate_json.py"
  if [ ! -f "${VALIDATOR}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}validator_missing"
  fi

  SCHEMA_OFFER="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/offer_pack.schema.json"
  SCHEMA_LEADLIST="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/lead_list.schema.json"
  SCHEMA_QUEUE="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/outreach_queue_item.schema.json"
  SCHEMA_DELIVERY="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/delivery_report.schema.json"
  SCHEMA_KPI="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/kpi.schema.json"

  if [ ! -f "${SCHEMA_OFFER}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_offer_pack"; fi
  if [ ! -f "${SCHEMA_LEADLIST}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_lead_list"; fi
  if [ ! -f "${SCHEMA_QUEUE}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_outreach_queue"; fi
  if [ ! -f "${SCHEMA_DELIVERY}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_delivery_report"; fi
  if [ ! -f "${SCHEMA_KPI}" ]; then SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_kpi"; fi

  S_OFFER="${PTN_CORE%/}/Φ_PTN_HERMES_OFFER_FACTORY_V1.sh"
  S_LEADS="${PTN_CORE%/}/Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh"
  S_QUEUE="${PTN_CORE%/}/Φ_PTN_HERMES_OUTREACH_QUEUE_V1.sh"
  S_DELIVERY="${PTN_CORE%/}/Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh"
  S_LEARNING="${PTN_CORE%/}/Φ_PTN_MNEMOSYNE_LEARNING_LOOP_V1.sh"

  [ -f "${S_OFFER}" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_offer_factory_script"; }
  [ -f "${S_LEADS}" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_lead_pipeline_script"; }
  [ -f "${S_QUEUE}" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_outreach_queue_script"; }
  [ -f "${S_DELIVERY}" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_delivery_forge_script"; }
  [ -f "${S_LEARNING}" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_learning_loop_script"; }

  say "[${NAME}] smoke_ok=${SMOKE_OK} reasons=${SMOKE_REASONS}"
  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    return 1
  fi
  return 0
}

write_daily_actions(){
  DAILY_ACTIONS_MD="${BUNDLE_DIR%/}/DAILY_ACTIONS.md"
  cat > "${DAILY_ACTIONS_MD}" <<'MD'
# Daily Actions (10/day target)

## Non-Negotiables
- NO auto-send. This system generates a queue + templates only. Sending is manual.
- NO trading advice. NO buy/sell language. NO price targets.
- NO private keys / seed phrases / signing / custody / fund transfers.

## Today’s Loop (45–90 min)
1) Pick 10 prospects from `OUTREACH_QUEUE.jsonl`
2) Personalize 1 sentence using `personalization_fields`
3) Send manually (platform-native), then record status:
   - `mark_sent` after sending
   - `mark_reply` when a reply arrives
   - `mark_booked` when a call is booked
   - `mark_won` when paid (paid order)

## Single Metric
- `offers_sent` target: 10

## End-of-Day
- Run learning loop to propose improvements for tomorrow.
MD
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

copy_if_exists(){
  local src="$1" dst="$2"
  if [ -f "${src}" ]; then
    cp -f "${src}" "${dst}" >/dev/null 2>&1 || true
    return 0
  fi
  return 1
}

run_child(){
  local label="$1" ; shift
  local log="${ART%/}/${label}.log"
  set +e
  "$@" > "${log}" 2>&1
  local rc=$?
  set -e
  if [ "${rc}" -ne 0 ]; then
    APPLY_OK="false"
    APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}${label}_failed"
  fi
  return 0
}

apply(){
  APPLY_OK="true"
  APPLY_REASONS=""

  export PTN_SPRINT_STAMP="${BASE_STAMP}"
  mkdir -p "${BUNDLE_DIR}" >/dev/null 2>&1 || true

  write_daily_actions

  say "[${NAME}] APPLY_BEGIN (no auto-send)"

  run_child "offer_factory_apply" bash "${S_OFFER}" apply
  OFFER_RUN_DIR="$(latest_dir_with_prefix "${ECON_REPORTS_ROOT}" "${BASE_STAMP}")"
  OFFER_REPORT="${OFFER_RUN_DIR%/}/REPORT.json"
  OFFER_OUT_DIR="$(json_get "${OFFER_REPORT}" "apply.outputs.out_dir")"
  OFFER_PACK_JSON="$(json_get "${OFFER_REPORT}" "apply.outputs.offer_pack_json")"

  run_child "lead_pipeline_build_lead_list" bash "${S_LEADS}" apply build_lead_list
  LEADS_RUN_DIR="$(latest_dir_with_prefix "${ECON_REPORTS_ROOT}" "${BASE_STAMP}")"
  LEADS_REPORT="${LEADS_RUN_DIR%/}/REPORT.json"
  LEADLIST_JSON="$(json_get "${LEADS_REPORT}" "apply.outputs.lead_list_json")"
  LEADS_JSONL="$(json_get "${LEADS_REPORT}" "apply.outputs.leads_jsonl")"
  METRICS_JSON="$(json_get "${LEADS_REPORT}" "apply.outputs.metrics_json")"

  run_child "outreach_queue_apply" bash "${S_QUEUE}" apply
  QUEUE_RUN_DIR="$(latest_dir_with_prefix "${ECON_REPORTS_ROOT}" "${BASE_STAMP}")"
  QUEUE_REPORT="${QUEUE_RUN_DIR%/}/REPORT.json"
  OUTREACH_QUEUE_JSONL="$(json_get "${QUEUE_REPORT}" "apply.outputs.outreach_queue_jsonl")"
  TEMPLATES_MD="$(json_get "${QUEUE_REPORT}" "apply.outputs.templates_md")"
  TRACKER_MD="$(json_get "${QUEUE_REPORT}" "apply.outputs.tracker_md")"
  KPI_JSON="$(json_get "${QUEUE_REPORT}" "apply.outputs.kpi_json")"

  run_child "delivery_forge_apply" bash "${S_DELIVERY}" apply --chain base --contract "TBD" --project "PTN Revenue Sprint" --client "Client" --offer_sku "PTN-DD-SNAPSHOT-24H"
  DELIVERY_RUN_DIR="$(latest_dir_with_prefix "${ECON_REPORTS_ROOT}" "${BASE_STAMP}")"
  DELIVERY_REPORT="${DELIVERY_RUN_DIR%/}/REPORT.json"
  DELIVERY_REPORT_JSON="$(json_get "${DELIVERY_REPORT}" "apply.outputs.delivery_report_json")"
  DELIVERY_REPORT_MD="$(json_get "${DELIVERY_REPORT}" "apply.outputs.delivery_report_md")"

  run_child "learning_loop_apply" bash "${S_LEARNING}" apply
  LEARNING_RUN_DIR="$(latest_dir_with_prefix "${ECON_REPORTS_ROOT}" "${BASE_STAMP}")"
  LEARNING_REPORT="${LEARNING_RUN_DIR%/}/REPORT.json"
  LEARNING_NOTES_MD="$(json_get "${LEARNING_REPORT}" "apply.outputs.learning_notes_md")"
  NEXT_DAY_PLAN_MD="$(json_get "${LEARNING_REPORT}" "apply.outputs.next_day_plan_md")"

  copy_if_exists "${OFFER_PACK_JSON}" "${BUNDLE_DIR%/}/OfferPack.json" || true
  copy_if_exists "${OFFER_OUT_DIR%/}/OfferPack.md" "${BUNDLE_DIR%/}/OfferPack.md" || true
  copy_if_exists "${OFFER_OUT_DIR%/}/ListingCopy.md" "${BUNDLE_DIR%/}/ListingCopy.md" || true

  copy_if_exists "${LEADLIST_JSON}" "${BUNDLE_DIR%/}/LeadList.json" || true
  copy_if_exists "${OUTREACH_QUEUE_JSONL}" "${BUNDLE_DIR%/}/OUTREACH_QUEUE.jsonl" || true
  copy_if_exists "${TEMPLATES_MD}" "${BUNDLE_DIR%/}/TEMPLATES.md" || true
  copy_if_exists "${TRACKER_MD}" "${BUNDLE_DIR%/}/TRACKER.md" || true
  copy_if_exists "${KPI_JSON}" "${BUNDLE_DIR%/}/KPI.json" || true

  copy_if_exists "${DELIVERY_REPORT_JSON}" "${BUNDLE_DIR%/}/DeliveryReport.json" || true
  copy_if_exists "${DELIVERY_REPORT_MD}" "${BUNDLE_DIR%/}/DeliveryReport.md" || true

  copy_if_exists "${LEARNING_NOTES_MD}" "${BUNDLE_DIR%/}/LearningNotes.md" || true
  copy_if_exists "${NEXT_DAY_PLAN_MD}" "${BUNDLE_DIR%/}/NextDayPlan.md" || true

  if [ -f "${BUNDLE_DIR%/}/OfferPack.json" ]; then
    validate_file "offer_pack" "${SCHEMA_OFFER}" "json" "${BUNDLE_DIR%/}/OfferPack.json" || { APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}offer_pack_schema_fail"; }
  else
    APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}missing_offer_pack_json"
  fi

  if [ -f "${BUNDLE_DIR%/}/LeadList.json" ]; then
    validate_file "lead_list" "${SCHEMA_LEADLIST}" "json" "${BUNDLE_DIR%/}/LeadList.json" || { APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}lead_list_schema_fail"; }
  else
    APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}missing_lead_list_json"
  fi

  if [ -f "${BUNDLE_DIR%/}/OUTREACH_QUEUE.jsonl" ]; then
    validate_file "outreach_queue" "${SCHEMA_QUEUE}" "jsonl" "${BUNDLE_DIR%/}/OUTREACH_QUEUE.jsonl" || { APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}outreach_queue_schema_fail"; }
  else
    APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}missing_outreach_queue_jsonl"
  fi

  if [ -f "${BUNDLE_DIR%/}/DeliveryReport.json" ]; then
    validate_file "delivery_report" "${SCHEMA_DELIVERY}" "json" "${BUNDLE_DIR%/}/DeliveryReport.json" || { APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}delivery_report_schema_fail"; }
  else
    APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}missing_delivery_report_json"
  fi

  if [ -f "${BUNDLE_DIR%/}/KPI.json" ]; then
    validate_file "kpi" "${SCHEMA_KPI}" "json" "${BUNDLE_DIR%/}/KPI.json" || { APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}kpi_schema_fail"; }
  fi

  say "[${NAME}] APPLY_DONE ok=${APPLY_OK} reasons=${APPLY_REASONS}"
  return 0
}

main(){
  parse_args "$@"

  trap 'finalize "$?"' EXIT
  trap on_signal INT
  trap on_signal TERM

  SELF_DIR="$(cd "$(dirname "$0")" && pwd -P)"

  ROOT="$(detect_root)"
  PTN_CORE="${ROOT%/}/PTN_CORE"
  export PTN_ROOT="${ROOT%/}"
  NOW_UTC="$(utc_iso)"
  DAY="$(day_compact)"

  BASE_STAMP="${PTN_SPRINT_STAMP:-$(utc_stamp)}"

  REPORTS_ROOT="${PTN_CORE%/}/.ptn_runtime/PTN_REPORTS/MERCURY_REVENUE_SPRINT"
  ECON_REPORTS_ROOT="${PTN_CORE%/}/.ptn_runtime/PTN_REPORTS/ECON_AI"
  mkdir -p "${REPORTS_ROOT}" "${ECON_REPORTS_ROOT}" >/dev/null 2>&1 || true
  STAMP="$(choose_stamp "${BASE_STAMP}" "${REPORTS_ROOT}")"
  RUN_DIR="${REPORTS_ROOT%/}/${STAMP}"
  ART="${RUN_DIR%/}/ARTIFACTS"
  SUMMARY_TXT="${RUN_DIR%/}/SUMMARY.txt"
  REPORT_JSON="${RUN_DIR%/}/REPORT.json"
  mkdir -p "${ART}" >/dev/null 2>&1 || true

  BUNDLE_DIR="${PTN_CORE%/}/PTN_PRODUCTS/MERCURY_REVENUE_SPRINT/${STAMP}"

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
  say "[${NAME}] bundle_dir=${BUNDLE_DIR}"
  hr

  say "[${NAME}] SMOKE_BEGIN"
  smoke || { say "[${NAME}] SMOKE_FAIL"; exit 10; }
  say "[${NAME}] SMOKE_OK"
  hr

  if [ "${MODE}" = "smoke" ]; then
    APPLY_OK="false"
    return 0
  fi

  apply || { ERROR_MSG="${ERROR_MSG:-apply_failed}"; exit 12; }
}

main "$@"
