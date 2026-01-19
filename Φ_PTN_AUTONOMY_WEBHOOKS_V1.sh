#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_AUTONOMY_WEBHOOKS_V1"
VERSION="0.1.0"

detect_root(){
  if [ -n "${PTN_ROOT:-}" ] && [ -d "${PTN_ROOT%/}/PTN_CORE" ]; then printf "%s" "${PTN_ROOT%/}"; return 0; fi
  if [ -d "/Volumes/ssd4tb/PTN_CORE" ]; then printf "%s" "/Volumes/ssd4tb"; return 0; fi
  if [ -d "/Volumes" ]; then
    for c in /Volumes/*; do [ -d "${c%/}/PTN_CORE" ] && { printf "%s" "${c%/}"; return 0; }; done
  fi
  if [ -d "${HOME%/}/PTN_CORE" ]; then printf "%s" "${HOME%/}"; return 0; fi
  printf "%s" "$(pwd -P)"
}

ROOT="$(detect_root)"
PTN_CORE="${ROOT%/}/PTN_CORE"
export PTN_ROOT="${ROOT%/}"

PY="${PTN_CORE%/}/PTN_ECON_AI/ptn_autonomy_webhooks.py"
if [ ! -f "${PY}" ]; then
  echo "[${NAME}] ERROR: missing ${PY}"
  exit 2
fi

echo "[${NAME}] version=${VERSION}"
echo "[${NAME}] ptn_core=${PTN_CORE}"
echo "[${NAME}] starting server..."
python3 "${PY}" --ptn-core "${PTN_CORE}" serve
