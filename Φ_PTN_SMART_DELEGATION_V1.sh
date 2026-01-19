#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_SMART_DELEGATION_V1"
VERSION="0.1.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Smart Delegation: lead ingestion + scoring + auto-send (high score) + approval queue (mid score). Defaults to DRY RUN and avoids ToS-violating scraping."

say(){ printf "%s\n" "$*"; }
hr(){ printf "%s\n" "============================================================"; }

detect_root(){
  if [ -n "${PTN_ROOT:-}" ] && [ -d "${PTN_ROOT%/}/PTN_CORE" ]; then printf "%s" "${PTN_ROOT%/}"; return 0; fi
  if [ -d "/Volumes/ssd4tb/PTN_CORE" ]; then printf "%s" "/Volumes/ssd4tb"; return 0; fi
  if [ -d "/Volumes" ]; then
    for c in /Volumes/*; do [ -d "${c%/}/PTN_CORE" ] && { printf "%s" "${c%/}"; return 0; }; done
  fi
  if [ -d "${HOME%/}/PTN_CORE" ]; then printf "%s" "${HOME%/}"; return 0; fi
  printf "%s" "$(pwd -P)"
}

usage(){
  cat <<'TXT'
Usage:
  bash Φ_PTN_SMART_DELEGATION_V1.sh [smoke|apply|digest]

Notes:
  - Config file is created at: PTN_CORE/.ptn_runtime/PTN_CONFIG/smart_delegation.json
  - Default mode is DRY RUN (no sends) until you set "mode":"send" and enable email.
TXT
}

MODE="${1:-apply}"
case "${MODE}" in
  smoke|apply|digest) ;;
  -h|--help) usage; exit 0 ;;
  *) usage; exit 2 ;;
esac

ROOT="$(detect_root)"
PTN_CORE="${ROOT%/}/PTN_CORE"
export PTN_ROOT="${ROOT%/}"

say "${GREETING}"
hr
say "[${NAME}] version=${VERSION}"
say "[${NAME}] phi=${PHI} | ${SEP} | ${LEP} | ${MAAT}"
say "[${NAME}] alignment=${ALIGNMENT}"
say "[${NAME}] identity=${IDENTITY}"
say "[${NAME}] root=${ROOT}"
say "[${NAME}] ptn_core=${PTN_CORE}"
say "[${NAME}] mode=${MODE}"
hr

PY="${PTN_CORE%/}/PTN_ECON_AI/ptn_smart_delegation.py"
if [ ! -f "${PY}" ]; then
  say "[${NAME}] ERROR: missing ${PY}"
  exit 2
fi

if [ "${MODE}" = "smoke" ]; then
  python3 "${PY}" --ptn-core "${PTN_CORE}" smoke
  exit $?
fi

if [ "${MODE}" = "digest" ]; then
  out="$(python3 "${PY}" --ptn-core "${PTN_CORE}" digest)"
  say "${out}"
  if [ -f "${out}" ]; then
    hr
    cat "${out}"
    hr
  fi
  exit 0
fi

out="$(python3 "${PY}" --ptn-core "${PTN_CORE}" apply)"
SUMMARY_TXT="$(printf "%s\n" "${out}" | head -n 1)"
REPORT_JSON="$(printf "%s\n" "${out}" | tail -n 1)"

hr
if [ -f "${SUMMARY_TXT}" ]; then
  cat "${SUMMARY_TXT}"
else
  say "[${NAME}] WARN: missing SUMMARY at ${SUMMARY_TXT}"
fi
hr
if [ -f "${REPORT_JSON}" ]; then
  cat "${REPORT_JSON}"
else
  say "[${NAME}] WARN: missing REPORT at ${REPORT_JSON}"
fi
hr
say "[${NAME}] DONE"
