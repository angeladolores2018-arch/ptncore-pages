#!/bin/bash
#
# Φ_PTN_ATHENA_AGENT_FOUNDRY_ONECLICK_V1.sh
# Athena Agent Foundry — SMOKE → APPLY (plan-only; NO-DELETE)
#

set -u
set -o pipefail
umask 077

PREFERRED_BASH="/opt/homebrew/bin/bash"
if [ -x "$PREFERRED_BASH" ] && [ "${BASH:-}" != "$PREFERRED_BASH" ]; then
  exec "$PREFERRED_BASH" "$0" "$@"
fi

if ! "$BASH" -n "$0" >/dev/null 2>&1; then
  printf '%s\n' "Self-check failed: $BASH -n $0"
  exit 2
fi

printf '%s\n' "If you see braceparam>/quote>, press Ctrl-C and paste the full block again."

SCRIPT_DIR="$(cd "$(dirname "$0")" >/dev/null 2>&1 && pwd)"
PTN_CORE_DIR="$SCRIPT_DIR"

if [ ! -d "$PTN_CORE_DIR/PTN_AGENT_FOUNDRY" ]; then
  printf '%s\n' "ERROR: Expected PTN_AGENT_FOUNDRY at: $PTN_CORE_DIR/PTN_AGENT_FOUNDRY"
  printf '%s\n' "Hint: run this from the PTN_CORE repo root."
  exit 1
fi

UTCSTAMP="$(date -u +\"%Y%m%dT%H%M%SZ\")"
REPORT_DIR="$PTN_CORE_DIR/.ptn_runtime/PTN_REPORTS/ATHENA_AGENT_FOUNDRY/$UTCSTAMP"

mkdir -p "$REPORT_DIR" || true

printf '%s\n' "ATHENA AGENT FOUNDRY — ONECLICK"
printf '%s\n' "PTN_CORE: $PTN_CORE_DIR"
printf '%s\n' "Report dir: $REPORT_DIR"
printf '\n'

printf '%s\n' "Phase: SMOKE"
python3 "$PTN_CORE_DIR/PTN_AGENT_FOUNDRY/agent_cli.py" smoke --report-dir "$REPORT_DIR"
printf '\n'

printf '%s\n' "Phase: APPLY (plan-only)"
python3 "$PTN_CORE_DIR/PTN_AGENT_FOUNDRY/agent_cli.py" run-plan --report-dir "$REPORT_DIR"
printf '\n'

printf '%s\n' "Done."
printf '%s\n' "Wrote: $REPORT_DIR/SUMMARY.txt"
printf '%s\n' "Wrote: $REPORT_DIR/REPORT.json"
printf '%s\n' "Wrote: $REPORT_DIR/APPLY_PLAN.txt"

