#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_APOLLO_LEAD_PIPELINE_V1"
VERSION="0.2.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Apollo Lead Pipeline: CRM-lite lead tracker using JSONL + daily metrics. Non-interactive commands via args. Runs SMOKE then APPLY. Always emits SUMMARY.txt + REPORT.json."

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
ACTION="status"

ROOT=""; PTN_CORE=""; BASE_STAMP=""; STAMP=""; NOW_UTC=""
RUN_DIR=""; ART=""; SUMMARY_TXT=""; REPORT_JSON=""

LEADS_DIR=""; DAY=""
LEADS_JSONL=""; METRICS_JSON=""
LEADLIST_JSON=""
SCHEMA_LEAD=""; VALIDATOR=""
SCHEMA_LEADLIST=""

LEAD_ID=""
LEAD_NAME=""
CHANNEL="unknown"
CONTACT=""
OFFER_SKU="PTN-DD-SNAPSHOT-24H"
VALUE_USD="0"
TAGS_CSV=""
NOTES=""
CONSENT="false"
PII="false"
LOST_REASON=""

SMOKE_OK="false"
SMOKE_REASONS=""
ACTION_OK="false"

ERROR_MSG=""

usage(){
  cat <<'TXT'
Usage:
  bash Φ_PTN_APOLLO_LEAD_PIPELINE_V1.sh [smoke|apply] <command> [args]

Commands:
  add_lead    --name <name> --channel <channel> --contact <contact> [--lead_id <id>] [--offer <sku>] [--value_usd <n>] [--tags <csv>] [--notes <text>] [--consent true|false] [--pii true|false]
  mark_sent   --lead_id <id> [--notes <text>]
  mark_reply  --lead_id <id> [--notes <text>]
  mark_booked --lead_id <id> [--notes <text>]
  mark_won    --lead_id <id> [--value_usd <n>] [--notes <text>]   (paid order)
  mark_paid   --lead_id <id> [--value_usd <n>] [--notes <text>]   (alias of mark_won)
  mark_lost   --lead_id <id> [--lost_reason <reason>] [--notes <text>]
  build_lead_list  build/normalize LeadList.json from PTN_LEADS intake templates
  status      (default) compute daily metrics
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
    printf "%s\n" "action=${ACTION}"
    printf "%s\n" "action_ok=${ACTION_OK}"
    printf "%s\n" "lead_id=${LEAD_ID}"
    printf "%s\n" ""
    printf "%s\n" "smoke_ok=${SMOKE_OK}"
    printf "%s\n" "smoke_reasons=${SMOKE_REASONS}"
    printf "%s\n" ""
    printf "%s\n" "leads_jsonl=${LEADS_JSONL}"
    printf "%s\n" "metrics_json=${METRICS_JSON}"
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
  MODE="${MODE}" ACTION="${ACTION}" ACTION_OK="${ACTION_OK}" LEAD_ID="${LEAD_ID}" \
  SMOKE_OK="${SMOKE_OK}" SMOKE_REASONS="${SMOKE_REASONS}" \
  LEADS_JSONL="${LEADS_JSONL}" METRICS_JSON="${METRICS_JSON}" LEADLIST_JSON="${LEADLIST_JSON}" \
  SCHEMA_LEAD="${SCHEMA_LEAD}" SCHEMA_LEADLIST="${SCHEMA_LEADLIST}" \
  FINAL_STATUS="${status}" EXIT_CODE="${rc}" ERROR_MSG="${ERROR_MSG}" \
  python3 - <<'PY' > "${REPORT_JSON}" 2>/dev/null || true
import json, os

def b(x): return str(x or "").strip().lower() in ("1","true","yes","y","ok")

def split_reasons(s):
  parts=[p.strip() for p in (s or "").split(";")]
  return [p for p in parts if p]

metrics={}
try:
  mp=os.environ.get("METRICS_JSON","")
  if mp:
    metrics=json.load(open(mp,"r",encoding="utf-8"))
except Exception:
  metrics={}

exit_code = int(os.environ.get("EXIT_CODE","1") or "1")
apply_ok = (os.environ.get("MODE","") == "apply") and (exit_code == 0)

action_counts = metrics.get("action_counts", {}) if isinstance(metrics, dict) else {}
def ic(k):
  try:
    return int(action_counts.get(k, 0) or 0)
  except Exception:
    return 0

kpi={
  "offers_sent": ic("mark_sent"),
  "replies": ic("mark_reply"),
  "calls_booked": ic("mark_booked"),
  "paid_orders": ic("mark_won") + ic("mark_paid"),
}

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
    "ok": apply_ok and b(os.environ.get("ACTION_OK","")),
    "reasons": split_reasons(os.environ.get("ERROR_MSG","")),
    "outputs":{
      "action": os.environ.get("ACTION",""),
      "lead_id": os.environ.get("LEAD_ID",""),
      "leads_jsonl": os.environ.get("LEADS_JSONL",""),
      "metrics_json": os.environ.get("METRICS_JSON",""),
      "lead_list_json": os.environ.get("LEADLIST_JSON",""),
      "lead_schema": os.environ.get("SCHEMA_LEAD",""),
      "lead_list_schema": os.environ.get("SCHEMA_LEADLIST",""),
    },
  },
  "kpi": kpi,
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

  if [ -n "${1:-}" ]; then
    ACTION="$1"
    shift || true
  fi

  while [ $# -gt 0 ]; do
    case "$1" in
      --lead_id) LEAD_ID="${2:-}"; shift 2 ;;
      --name) LEAD_NAME="${2:-}"; shift 2 ;;
      --channel) CHANNEL="${2:-}"; shift 2 ;;
      --contact) CONTACT="${2:-}"; shift 2 ;;
      --offer) OFFER_SKU="${2:-}"; shift 2 ;;
      --value_usd) VALUE_USD="${2:-}"; shift 2 ;;
      --tags) TAGS_CSV="${2:-}"; shift 2 ;;
      --notes) NOTES="${2:-}"; shift 2 ;;
      --consent) CONSENT="${2:-}"; shift 2 ;;
      --pii) PII="${2:-}"; shift 2 ;;
      --lost_reason) LOST_REASON="${2:-}"; shift 2 ;;
      -h|--help) usage; exit 0 ;;
      *)
        ERROR_MSG="unknown_arg:$1"
        usage
        exit 2
        ;;
    esac
  done
}

infer_pii(){
  if [ -n "${CONTACT}" ] && echo "${CONTACT}" | grep -qE "@.+[.].+"; then
    PII="true"
  fi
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

  SCHEMA_LEAD="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/lead.schema.json"
  SCHEMA_LEADLIST="${PTN_CORE%/}/PTN_ECON_AI/SCHEMAS/lead_list.schema.json"
  VALIDATOR="${PTN_CORE%/}/PTN_ECON_AI/validate_json.py"
  if [ ! -f "${SCHEMA_LEAD}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_lead"
  fi
  if [ ! -f "${SCHEMA_LEADLIST}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}schema_missing_lead_list"
  fi
  if [ ! -f "${VALIDATOR}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}validator_missing"
  fi

  say "[${NAME}] smoke_ok=${SMOKE_OK} reasons=${SMOKE_REASONS}"
  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    return 1
  fi
  return 0
}

write_record_and_validate(){
  local record_json="$1"
  printf "%s\n" "${record_json}" >> "${LEADS_JSONL}"

  local out
  out="$(python3 "${VALIDATOR}" --schema "${SCHEMA_LEAD}" --jsonl "${LEADS_JSONL}" 2>&1 || true)"
  if echo "${out}" | grep -q "^[[]OK[]]"; then
    return 0
  fi
  printf "%s\n" "${out}" > "${ART%/}/lead_schema_errors.txt" 2>/dev/null || true
  ERROR_MSG="lead_schema_validation_failed"
  return 1
}

compute_metrics(){
  python3 - <<'PY' "${LEADS_JSONL}" > "${METRICS_JSON}"
import json, sys
from collections import defaultdict

path=sys.argv[1]
events=[]
try:
  with open(path,"r",encoding="utf-8") as f:
    for line in f:
      s=line.strip()
      if not s: continue
      try:
        events.append(json.loads(s))
      except Exception:
        pass
except FileNotFoundError:
  events=[]

by_id={}
action_counts=defaultdict(int)
status_counts=defaultdict(int)
stage_counts=defaultdict(int)

for e in events:
  lid=str(e.get("lead_id","") or "")
  if not lid:
    continue
  by_id[lid]=e
  action_counts[str(e.get("action","") or "")] += 1
  stage_counts[str(e.get("stage","") or "")] += 1

for lid, e in by_id.items():
  status_counts[str(e.get("status","") or "")] += 1

out={
  "total_events": len(events),
  "unique_leads": len(by_id),
  "status_counts": dict(sorted(status_counts.items())),
  "action_counts": dict(sorted(action_counts.items())),
  "stage_counts": dict(sorted(stage_counts.items())),
  "kpi": {
    "offers_sent": int(action_counts.get("mark_sent",0)),
    "replies": int(action_counts.get("mark_reply",0)),
    "calls_booked": int(action_counts.get("mark_booked",0)),
    "paid_orders": int(action_counts.get("mark_won",0)) + int(action_counts.get("mark_paid",0)),
  },
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY
}

build_lead_list(){
  LEADLIST_JSON="${LEADS_DIR%/}/LeadList.json"

  GREETING="${GREETING}" NAME="${NAME}" VERSION="${VERSION}" PHI="${PHI}" SEP="${SEP}" LEP="${LEP}" MAAT="${MAAT}" \
  ALIGNMENT="${ALIGNMENT}" IDENTITY="${IDENTITY}" NOW_UTC="${NOW_UTC}" OFFER_SKU="${OFFER_SKU}" \
  python3 - <<'PY' "${LEADS_DIR%/}/leads_intake.csv" "${LEADS_DIR%/}/leads_intake.jsonl" "${LEADLIST_JSON}"
import csv, json, os, sys, time

csv_path=sys.argv[1]
jsonl_path=sys.argv[2]
out_path=sys.argv[3]

def b(x):
  return str(x or "").strip().lower() in ("1","true","yes","y","ok")

def fnum(x):
  try:
    v=float(str(x or "0").strip())
    return v if v >= 0 else 0.0
  except Exception:
    return 0.0

def parse_tags(value):
  if value is None:
    return []
  if isinstance(value, list):
    return [str(x) for x in value if str(x).strip()]
  out=[]
  for p in str(value).split(","):
    t=p.strip()
    if t:
      out.append(t)
  return out

def infer_pii(contact, pii):
  if b(pii):
    return True
  s=str(contact or "").strip()
  if "@" in s and "." in s:
    return True
  return False

def normalize_row(d, source):
  lead_id=str(d.get("lead_id","") or "").strip()
  if not lead_id:
    return None
  channel=str(d.get("channel","") or "unknown").strip() or "unknown"
  contact=str(d.get("contact","") or "").strip()
  offer_sku=str(d.get("offer_sku","") or os.environ.get("OFFER_SKU","PTN-DD-SNAPSHOT-24H")).strip() or os.environ.get("OFFER_SKU","PTN-DD-SNAPSHOT-24H")
  value=fnum(d.get("value_estimate_usd", d.get("value_usd", 0)))
  tags=parse_tags(d.get("tags",""))
  notes=str(d.get("notes","") or "").strip()
  consent=b(d.get("consent","false"))
  pii=infer_pii(contact, d.get("pii","false"))
  return {
    "lead_id": lead_id,
    "name": str(d.get("name","") or "").strip(),
    "channel": channel,
    "contact": contact,
    "offer_sku": offer_sku,
    "value_estimate_usd": value,
    "tags": tags,
    "notes": notes,
    "pii": pii,
    "consent": consent,
    "source": source,
  }

by_id={}

if os.path.isfile(csv_path):
  try:
    with open(csv_path,"r",encoding="utf-8",newline="") as f:
      r=csv.DictReader(f)
      for row in r:
        obj=normalize_row(row, "csv")
        if obj:
          by_id[obj["lead_id"]]=obj
  except Exception:
    pass

if os.path.isfile(jsonl_path):
  try:
    with open(jsonl_path,"r",encoding="utf-8") as f:
      for line in f:
        s=line.strip()
        if not s:
          continue
        try:
          row=json.loads(s)
        except Exception:
          continue
        if not isinstance(row, dict):
          continue
        obj=normalize_row(row, "jsonl")
        if obj:
          by_id[obj["lead_id"]]=obj
  except Exception:
    pass

now=os.environ.get("NOW_UTC","") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

out={
  "meta":{
    "greeting": os.environ.get("GREETING",""),
    "name": os.environ.get("NAME",""),
    "version": os.environ.get("VERSION",""),
    "phi": os.environ.get("PHI",""),
    "protocols":{"SEP": os.environ.get("SEP",""), "LEP": os.environ.get("LEP",""), "MAAT": os.environ.get("MAAT","")},
    "alignment": os.environ.get("ALIGNMENT",""),
    "identity": os.environ.get("IDENTITY",""),
    "timestamp_utc": now,
  },
  "leads": list(by_id.values()),
  "generated_from": {"csv": csv_path, "jsonl": jsonl_path},
}

with open(out_path,"w",encoding="utf-8") as f:
  json.dump(out, f, ensure_ascii=False, indent=2)
  f.write("\n")
PY

  local out
  out="$(python3 "${VALIDATOR}" --schema "${SCHEMA_LEADLIST}" --json "${LEADLIST_JSON}" 2>&1 || true)"
  if echo "${out}" | grep -q "^[[]OK[]]"; then
    return 0
  fi
  printf "%s\n" "${out}" > "${ART%/}/lead_list_schema_errors.txt" 2>/dev/null || true
  ERROR_MSG="lead_list_schema_validation_failed"
  return 1
}

apply_action(){
  ACTION_OK="false"

  infer_pii
  if [ -z "${LEAD_ID}" ]; then
    LEAD_ID="lead_${DAY}_$(date -u +%H%M%S 2>/dev/null || date +%H%M%S)_$$"
  fi
  if [ -z "${LEAD_NAME}" ]; then LEAD_NAME=""; fi
  if [ -z "${CONTACT}" ]; then CONTACT=""; fi
  if [ -z "${NOTES}" ]; then NOTES=""; fi
  if [ -z "${TAGS_CSV}" ]; then TAGS_CSV=""; fi
  if [ -z "${VALUE_USD}" ]; then VALUE_USD="0"; fi

  if [ "${ACTION}" = "status" ]; then
    compute_metrics
    ACTION_OK="true"
    return 0
  fi
  if [ "${ACTION}" = "build_lead_list" ]; then
    build_lead_list
    compute_metrics
    ACTION_OK="true"
    return 0
  fi

  local record_json
  record_json="$(python3 - <<'PY' \
    "${NOW_UTC}" "${LEAD_ID}" "${ACTION}" "${LEAD_NAME}" "${CHANNEL}" "${CONTACT}" "${OFFER_SKU}" "${VALUE_USD}" \
    "${PII}" "${CONSENT}" "${TAGS_CSV}" "${NOTES}" "${LOST_REASON}" "${LEADS_JSONL}"
import json, sys, os

ts=sys.argv[1]
lead_id=sys.argv[2]
action=sys.argv[3]
name=sys.argv[4]
channel=sys.argv[5]
contact=sys.argv[6]
offer_sku=sys.argv[7]
value_usd=sys.argv[8]
pii=sys.argv[9]
consent=sys.argv[10]
tags_csv=sys.argv[11]
notes=sys.argv[12]
lost_reason=sys.argv[13]
leads_path=sys.argv[14]

def b(x):
  return str(x or "").strip().lower() in ("1","true","yes","y","ok")

def fnum(x):
  try:
    v=float(str(x or "0").strip())
    return v if v >= 0 else 0.0
  except Exception:
    return 0.0

def parse_tags(s):
  out=[]
  for p in (s or "").split(","):
    t=p.strip()
    if t:
      out.append(t)
  return out

def last_record(path, lead_id):
  try:
    with open(path,"r",encoding="utf-8") as f:
      last=None
      for line in f:
        s=line.strip()
        if not s: continue
        try:
          obj=json.loads(s)
        except Exception:
          continue
        if str(obj.get("lead_id","")) == lead_id:
          last=obj
      return last
  except Exception:
    return None

prev=last_record(leads_path, lead_id) or {}

status_map={
  "add_lead": ("new","captured"),
  "mark_sent": ("sent","outreach_sent"),
  "mark_reply": ("replied","reply_received"),
  "mark_booked": ("booked","call_booked"),
  "mark_paid": ("paid","paid"),
  "mark_won": ("paid","paid"),
  "mark_lost": ("lost","lost"),
}
status, stage = status_map.get(action, ("new","captured"))

record={
  "timestamp_utc": ts,
  "lead_id": lead_id,
  "action": action,
  "status": status,
  "stage": stage,
  "name": name if action=="add_lead" else str(prev.get("name","") or name),
  "channel": channel if action=="add_lead" else str(prev.get("channel","") or channel),
  "contact": contact if action=="add_lead" else str(prev.get("contact","") or contact),
  "offer_sku": offer_sku if action=="add_lead" else str(prev.get("offer_sku","") or offer_sku),
  "value_estimate_usd": fnum(value_usd) if action in ("add_lead","mark_won","mark_paid") else fnum(prev.get("value_estimate_usd",0)),
  "pii": b(pii) if action=="add_lead" else bool(prev.get("pii", b(pii))),
  "consent": b(consent) if action=="add_lead" else bool(prev.get("consent", b(consent))),
  "tags": parse_tags(tags_csv) if action=="add_lead" else list(prev.get("tags", parse_tags(tags_csv))),
  "notes": notes or "",
}

if action == "mark_lost" and lost_reason:
  record["lost_reason"]=lost_reason

print(json.dumps(record, ensure_ascii=False))
PY
  )"

  write_record_and_validate "${record_json}"
  compute_metrics

  ACTION_OK="true"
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

  LEADS_DIR="${PTN_CORE%/}/PTN_LEADS"
  LEADS_JSONL="${LEADS_DIR%/}/leads_${DAY}.jsonl"
  METRICS_JSON="${LEADS_DIR%/}/metrics_${DAY}.json"
  LEADLIST_JSON="${LEADS_DIR%/}/LeadList.json"

  say "${GREETING}"
  hr
  say "[${NAME}] version=${VERSION}"
  say "[${NAME}] phi=${PHI} | ${SEP} | ${LEP} | ${MAAT}"
  say "[${NAME}] alignment=${ALIGNMENT}"
  say "[${NAME}] identity=${IDENTITY}"
  say "[${NAME}] timestamp_utc=${NOW_UTC}"
  say "[${NAME}] root=${ROOT}"
  say "[${NAME}] ptn_core=${PTN_CORE}"
  say "[${NAME}] action=${ACTION}"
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
  apply_action || { say "[${NAME}] APPLY_FAIL"; exit 12; }
  say "[${NAME}] APPLY_DONE"
}

main "$@"
