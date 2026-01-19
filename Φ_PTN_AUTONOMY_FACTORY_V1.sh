#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_AUTONOMY_FACTORY_V1"
VERSION="0.1.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Autonomy Factory: orchestrates outreach (smart delegation) + inbound ingest + AI reply agent + paid→delivery fulfillment. Defaults to DRY RUN."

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
ROOT=""; PTN_CORE=""
NOW_UTC=""; BASE_STAMP=""; STAMP=""
RUN_DIR=""; ART=""; SUMMARY_TXT=""; REPORT_JSON=""

SMOKE_OK="false"; SMOKE_REASONS=""
APPLY_OK="false"; APPLY_REASONS=""
ERROR_MSG=""

CFG_PATH=""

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
    printf "%s\n" "config_path=${CFG_PATH}"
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
  ALIGNMENT="${ALIGNMENT}" IDENTITY="${IDENTITY}" NOW_UTC="${NOW_UTC}" ROOT="${ROOT}" PTN_CORE="${PTN_CORE}" \
  MODE="${MODE}" SMOKE_OK="${SMOKE_OK}" SMOKE_REASONS="${SMOKE_REASONS}" APPLY_OK="${APPLY_OK}" APPLY_REASONS="${APPLY_REASONS}" \
  CFG_PATH="${CFG_PATH}" RUN_DIR="${RUN_DIR}" ART="${ART}" SUMMARY_TXT="${SUMMARY_TXT}" REPORT_JSON="${REPORT_JSON}" \
  FINAL_STATUS="${status}" EXIT_CODE="${rc}" ERROR_MSG="${ERROR_MSG}" \
  python3 - <<'PY' > "${REPORT_JSON}" 2>/dev/null || true
import json, os

def b(x): return str(x or "").strip().lower() in ("1","true","yes","y","ok")
def split_reasons(s):
  parts=[p.strip() for p in (s or "").split(";")]
  return [p for p in parts if p]

exit_code=int(os.environ.get("EXIT_CODE","1") or "1")
apply_ok=(os.environ.get("MODE","")=="apply") and exit_code==0 and b(os.environ.get("APPLY_OK",""))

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
    "ptn_core": os.environ.get("PTN_CORE",""),
    "run_dir": os.environ.get("RUN_DIR",""),
    "mode": os.environ.get("MODE",""),
  },
  "smoke":{"ok": b(os.environ.get("SMOKE_OK","")), "reasons": split_reasons(os.environ.get("SMOKE_REASONS",""))},
  "apply":{"ok": apply_ok, "reasons": split_reasons(os.environ.get("APPLY_REASONS","")), "config_path": os.environ.get("CFG_PATH","")},
  "paths":{"artifacts_dir": os.environ.get("ART",""), "summary": os.environ.get("SUMMARY_TXT",""), "report": os.environ.get("REPORT_JSON","")},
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

usage(){
  cat <<'TXT'
Usage:
  bash Φ_PTN_AUTONOMY_FACTORY_V1.sh [smoke|apply]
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

  need python3

  [ -d "${PTN_CORE}" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}ptn_core_missing"; }
  [ -f "${PTN_CORE%/}/PTN_ECON_AI/ptn_smart_delegation.py" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_smart_delegation"; }
  [ -f "${PTN_CORE%/}/PTN_ECON_AI/ptn_autonomy_webhooks.py" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_autonomy_webhooks"; }
  [ -f "${PTN_CORE%/}/PTN_ECON_AI/ptn_reply_agent.py" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_reply_agent"; }
  [ -f "${PTN_CORE%/}/PTN_ECON_AI/ptn_fulfillment_worker.py" ] || { SMOKE_OK="false"; SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}missing_fulfillment_worker"; }

  say "[${NAME}] smoke_ok=${SMOKE_OK} reasons=${SMOKE_REASONS}"
  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    return 1
  fi
  return 0
}

ensure_config(){
  CFG_PATH="${PTN_CORE%/}/.ptn_runtime/PTN_CONFIG/autonomy_factory.json"
  mkdir -p "$(dirname "${CFG_PATH}")" >/dev/null 2>&1 || true
  if [ -f "${CFG_PATH}" ]; then
    return 0
  fi
  local tmpl="${PTN_CORE%/}/PTN_ECON_AI/autonomy_factory.template.json"
  if [ -f "${tmpl}" ]; then
    cp -f "${tmpl}" "${CFG_PATH}" >/dev/null 2>&1 || true
    return 0
  fi
  printf "%s\n" '{"mode":"dry_run"}' > "${CFG_PATH}"
  return 0
}

apply(){
  APPLY_OK="true"
  APPLY_REASONS=""

  ensure_config

  local log_sd="${ART%/}/smart_delegation.log"
  local log_imap="${ART%/}/imap_pull.log"
  local log_reply="${ART%/}/reply_agent.json"
  local log_fulfill="${ART%/}/fulfillment_worker.json"

  set +e
  python3 "${PTN_CORE%/}/PTN_ECON_AI/ptn_smart_delegation.py" --ptn-core "${PTN_CORE}" apply > "${log_sd}" 2>&1
  rc=$?
  set -e
  if [ "${rc}" -ne 0 ]; then APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}smart_delegation_failed"; fi

  # Optional: IMAP pull (will no-op unless configured)
  set +e
  python3 "${PTN_CORE%/}/PTN_ECON_AI/ptn_autonomy_webhooks.py" --ptn-core "${PTN_CORE}" imap_pull > "${log_imap}" 2>&1
  rc=$?
  set -e
  if [ "${rc}" -ne 0 ]; then APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}imap_pull_nonfatal"; fi

  python3 "${PTN_CORE%/}/PTN_ECON_AI/ptn_reply_agent.py" --ptn-core "${PTN_CORE}" --limit 25 > "${log_reply}" 2>&1 || { APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}reply_agent_failed"; }
  python3 "${PTN_CORE%/}/PTN_ECON_AI/ptn_fulfillment_worker.py" --ptn-core "${PTN_CORE}" --limit 10 > "${log_fulfill}" 2>&1 || { APPLY_OK="false"; APPLY_REASONS="${APPLY_REASONS:+${APPLY_REASONS};}fulfillment_worker_failed"; }

  say "[${NAME}] apply_ok=${APPLY_OK} reasons=${APPLY_REASONS}"
  return 0
}

main(){
  parse_args "$@"

  trap 'finalize "$?"' EXIT
  trap on_signal INT
  trap on_signal TERM

  ROOT="$(detect_root)"
  PTN_CORE="${ROOT%/}/PTN_CORE"
  export PTN_ROOT="${ROOT%/}"
  NOW_UTC="$(utc_iso)"

  BASE_STAMP="${PTN_SPRINT_STAMP:-$(utc_stamp)}"
  REPORTS_ROOT="${PTN_CORE%/}/.ptn_runtime/PTN_REPORTS/AUTONOMY_FACTORY"
  mkdir -p "${REPORTS_ROOT}" >/dev/null 2>&1 || true
  STAMP="$(choose_stamp "${BASE_STAMP}" "${REPORTS_ROOT}")"
  RUN_DIR="${REPORTS_ROOT%/}/${STAMP}"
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
  apply || { ERROR_MSG="${ERROR_MSG:-apply_failed}"; exit 12; }
}

main "$@"

