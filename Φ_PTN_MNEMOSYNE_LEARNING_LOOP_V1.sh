#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_MNEMOSYNE_LEARNING_LOOP_V1"
VERSION="0.2.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Mnemosyne Learning Loop: reads KPI/events and generates LearningNotes.md + NextDayPlan.md. Single metric: offers_sent target 10. Runs SMOKE then APPLY. Always emits SUMMARY.txt + REPORT.json."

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

ROOT=""; PTN_CORE=""; BASE_STAMP=""; STAMP=""; NOW_UTC=""
RUN_DIR=""; ART=""; SUMMARY_TXT=""; REPORT_JSON=""

DAY=""
LEADS_DIR=""
LEADS_JSONL=""
METRICS_JSON=""
LEARNING_DIR=""
DAILY_JSON=""
WEEKLY_JSON=""
ARCHIVE_JSONL=""
OUTREACH_QUEUE_JSONL=""
LEARNING_NOTES_MD=""
NEXT_DAY_PLAN_MD=""

SMOKE_OK="false"
SMOKE_REASONS=""
DAILY_OK="false"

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
    printf "%s\n" "day=${DAY}"
    printf "%s\n" "smoke_ok=${SMOKE_OK}"
    printf "%s\n" "smoke_reasons=${SMOKE_REASONS}"
    printf "%s\n" ""
    printf "%s\n" "inputs:"
    printf "%s\n" "leads_jsonl=${LEADS_JSONL}"
    printf "%s\n" "metrics_json=${METRICS_JSON}"
    printf "%s\n" ""
    printf "%s\n" "outputs:"
    printf "%s\n" "daily_json=${DAILY_JSON}"
    printf "%s\n" "weekly_rollup_json=${WEEKLY_JSON}"
    printf "%s\n" "archive_jsonl=${ARCHIVE_JSONL}"
    printf "%s\n" "learning_notes_md=${LEARNING_NOTES_MD}"
    printf "%s\n" "next_day_plan_md=${NEXT_DAY_PLAN_MD}"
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
  MODE="${MODE}" DAY="${DAY}" SMOKE_OK="${SMOKE_OK}" SMOKE_REASONS="${SMOKE_REASONS}" \
  LEADS_JSONL="${LEADS_JSONL}" METRICS_JSON="${METRICS_JSON}" DAILY_JSON="${DAILY_JSON}" WEEKLY_JSON="${WEEKLY_JSON}" ARCHIVE_JSONL="${ARCHIVE_JSONL}" \
  OUTREACH_QUEUE_JSONL="${OUTREACH_QUEUE_JSONL}" LEARNING_NOTES_MD="${LEARNING_NOTES_MD}" NEXT_DAY_PLAN_MD="${NEXT_DAY_PLAN_MD}" \
  FINAL_STATUS="${status}" EXIT_CODE="${rc}" ERROR_MSG="${ERROR_MSG}" \
  python3 - <<'PY' > "${REPORT_JSON}" 2>/dev/null || true
import json, os

def b(x): return str(x or "").strip().lower() in ("1","true","yes","y","ok")

def split_reasons(s):
  parts=[p.strip() for p in (s or "").split(";")]
  return [p for p in parts if p]

daily={}
try:
  p=os.environ.get("DAILY_JSON","")
  if p:
    daily=json.load(open(p,"r",encoding="utf-8"))
except Exception:
  daily={}

exit_code = int(os.environ.get("EXIT_CODE","1") or "1")
apply_ok = (os.environ.get("MODE","") == "apply") and (exit_code == 0)
kpis = daily.get("kpis", {}) if isinstance(daily, dict) else {}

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
    "day": os.environ.get("DAY",""),
  },
  "smoke":{
    "ok": b(os.environ.get("SMOKE_OK","")),
    "reasons": split_reasons(os.environ.get("SMOKE_REASONS","")),
  },
  "apply":{
    "ok": apply_ok,
    "reasons": split_reasons(os.environ.get("ERROR_MSG","")),
    "outputs":{
      "daily_json": os.environ.get("DAILY_JSON",""),
      "weekly_rollup_json": os.environ.get("WEEKLY_JSON",""),
      "archive_jsonl": os.environ.get("ARCHIVE_JSONL",""),
      "learning_notes_md": os.environ.get("LEARNING_NOTES_MD",""),
      "next_day_plan_md": os.environ.get("NEXT_DAY_PLAN_MD",""),
      "outreach_queue_jsonl": os.environ.get("OUTREACH_QUEUE_JSONL",""),
      "leads_jsonl": os.environ.get("LEADS_JSONL",""),
      "metrics_json": os.environ.get("METRICS_JSON",""),
    },
  },
  "kpi": kpis,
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
  if [ $# -gt 0 ]; then
    ERROR_MSG="unknown_args"
    exit 2
  fi
}

smoke(){
  SMOKE_OK="true"
  SMOKE_REASONS=""

  need python3

  LEADS_DIR="${PTN_CORE%/}/PTN_LEADS"
  if [ ! -d "${LEADS_DIR}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}leads_dir_missing"
  fi

  if [ ! -f "${LEADS_JSONL}" ]; then
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}leads_jsonl_missing"
  fi

  say "[${NAME}] smoke_ok=${SMOKE_OK} reasons=${SMOKE_REASONS}"
  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    return 1
  fi
  return 0
}

compute_kpis_and_improvements(){
  python3 - <<'PY' "${LEADS_JSONL}" "${METRICS_JSON}" "${DAY}" "${NOW_UTC}" > "${DAILY_JSON}"
import json, os, sys
from collections import defaultdict

leads_path=sys.argv[1]
metrics_path=sys.argv[2]
day=sys.argv[3]
now_utc=sys.argv[4]

events=[]
try:
  with open(leads_path,"r",encoding="utf-8") as f:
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

for e in events:
  lid=str(e.get("lead_id","") or "")
  if not lid:
    continue
  by_id[lid]=e
  action_counts[str(e.get("action","") or "")] += 1

for lid, e in by_id.items():
  status_counts[str(e.get("status","") or "")] += 1

offers_sent=action_counts.get("mark_sent",0)
replies=action_counts.get("mark_reply",0)
calls_booked=action_counts.get("mark_booked",0)
paid_orders=action_counts.get("mark_won",0) + action_counts.get("mark_paid",0)
losses=action_counts.get("mark_lost",0)
added=action_counts.get("add_lead",0)

reply_rate = (replies / offers_sent) if offers_sent > 0 else 0.0
paid_rate = (paid_orders / replies) if replies > 0 else 0.0

improvements=[]
if offers_sent < 10:
  improvements.append("Increase outbound volume to 10 messages/day for 7 days. Track only offers_sent.")
if offers_sent > 0 and replies == 0:
  improvements.append("Test 2 new opening lines (A/B) and tighten targeting to one niche for 24h.")
if replies > 0 and calls_booked == 0:
  improvements.append("Add a clear next-step CTA: propose a 15-minute scope call and include a 24h sample outline.")
if not improvements:
  improvements = [
    "Keep the workflow stable for 7 days (same offer, same metric).",
    "Add one evidence-first case study example (template) to increase trust.",
    "Reduce delivery time variance: pre-fill schemas and reuse checklists."
  ]

out={
  "timestamp_utc": now_utc,
  "day": day,
  "inputs": {"leads_jsonl": leads_path, "metrics_json": metrics_path},
  "kpis": {
    "added": added,
    "offers_sent": offers_sent,
    "replies": replies,
    "calls_booked": calls_booked,
    "paid_orders": paid_orders,
    "losses": losses,
    "reply_rate": round(reply_rate, 4),
    "paid_rate": round(paid_rate, 4),
    "status_counts": dict(sorted(status_counts.items())),
  },
  "improvements_top3": improvements[:3],
  "notes": "No advice. No secrets. Evidence-first workflow improvements only."
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY
}

update_weekly_rollup(){
  python3 - <<'PY' "${LEARNING_DIR}" "${WEEKLY_JSON}" "${NOW_UTC}" "${ARCHIVE_JSONL}" >/dev/null 2>&1 || true
import json, os, sys, glob

learning_dir=sys.argv[1]
weekly_path=sys.argv[2]
now_utc=sys.argv[3]
archive_path=sys.argv[4]

daily_files=sorted(glob.glob(os.path.join(learning_dir, "daily_*.json")))
last7=daily_files[-7:]

days=[]
for p in last7:
  try:
    with open(p,"r",encoding="utf-8") as f:
      days.append(json.load(f))
  except Exception:
    pass

totals={"added":0,"offers_sent":0,"replies":0,"calls_booked":0,"paid_orders":0,"losses":0}
for d in days:
  k=d.get("kpis",{}) if isinstance(d, dict) else {}
  for kname in totals.keys():
    try:
      totals[kname]+=int(k.get(kname,0) or 0)
    except Exception:
      pass

reply_rate = (totals["replies"]/totals["offers_sent"]) if totals["offers_sent"] else 0.0
paid_rate = (totals["paid_orders"]/totals["replies"]) if totals["replies"] else 0.0

rollup={
  "generated_utc": now_utc,
  "days_included": [d.get("day","") for d in days if isinstance(d, dict)],
  "totals": totals,
  "reply_rate": round(reply_rate,4),
  "paid_rate": round(paid_rate,4),
  "notes": "Weekly rollup derived from daily_YYYYMMDD.json files."
}

try:
  with open(weekly_path,"w",encoding="utf-8") as f:
    json.dump(rollup, f, ensure_ascii=False, indent=2)
except Exception:
  pass

# Optional retention: if > 30 daily files, archive oldest into one JSONL file.
if len(daily_files) > 30:
  keep=set(daily_files[-21:])
  to_archive=[p for p in daily_files if p not in keep]
  if to_archive:
    try:
      with open(archive_path,"a",encoding="utf-8") as out:
        for p in to_archive:
          try:
            with open(p,"r",encoding="utf-8") as f:
              obj=json.load(f)
            out.write(json.dumps(obj, ensure_ascii=False) + "\n")
            os.remove(p)
          except Exception:
            pass
    except Exception:
      pass
PY
}

write_learning_notes(){
  LEARNING_NOTES_MD="${RUN_DIR%/}/LearningNotes.md"
  python3 - <<'PY' "${DAILY_JSON}" "${LEARNING_NOTES_MD}" "${DAY}" "${NOW_UTC}" >/dev/null 2>&1 || true
import json, sys

daily_path=sys.argv[1]
out_path=sys.argv[2]
day=sys.argv[3]
now_utc=sys.argv[4]

try:
  daily=json.load(open(daily_path,"r",encoding="utf-8"))
except Exception:
  daily={}

k=daily.get("kpis",{}) if isinstance(daily, dict) else {}
offers_sent=int(k.get("offers_sent",0) or 0)
replies=int(k.get("replies",0) or 0)
calls_booked=int(k.get("calls_booked",0) or 0)
paid_orders=int(k.get("paid_orders",0) or 0)
reply_rate=float(k.get("reply_rate",0.0) or 0.0)
paid_rate=float(k.get("paid_rate",0.0) or 0.0)
improvements=daily.get("improvements_top3",[]) if isinstance(daily, dict) else []

lines=[]
lines.append("# Learning Notes (No Advice)")
lines.append("")
lines.append(f"Day: {day}")
lines.append(f"Timestamp (UTC): {now_utc}")
lines.append("")
lines.append("## KPI Snapshot")
lines.append(f"- offers_sent: {offers_sent} (target 10)")
lines.append(f"- replies: {replies} (reply_rate={reply_rate})")
lines.append(f"- calls_booked: {calls_booked}")
lines.append(f"- paid_orders: {paid_orders} (paid_rate={paid_rate})")
lines.append("")
lines.append("## What Worked")
if replies > 0:
  lines.append("- You are getting replies. Keep the offer positioning evidence-first and no-advice.")
else:
  lines.append("- Not enough signal yet. Increase volume to reach the target and tighten targeting.")
lines.append("")
lines.append("## What Didn't")
if offers_sent < 10:
  lines.append("- offers_sent below target. The system cannot learn without enough attempts.")
else:
  lines.append("- Keep tracking quality: avoid spam, personalize one sentence, and respect platform rules.")
lines.append("")
lines.append("## Top 3 Improvements")
if improvements:
  for i, t in enumerate(improvements[:3], start=1):
    lines.append(f"{i}) {t}")
else:
  lines.append("1) Increase outbound volume to 10/day.")
  lines.append("2) Test 2 opening lines.")
  lines.append("3) Add a clear CTA to book a call.")
lines.append("")

with open(out_path,"w",encoding="utf-8") as f:
  f.write("\n".join(lines).rstrip() + "\n")
PY

  mkdir -p "${LEARNING_DIR}" >/dev/null 2>&1 || true
  cp -f "${LEARNING_NOTES_MD}" "${LEARNING_DIR%/}/LearningNotes_latest.md" >/dev/null 2>&1 || true
}

write_next_day_plan(){
  NEXT_DAY_PLAN_MD="${RUN_DIR%/}/NextDayPlan.md"
  python3 - <<'PY' "${OUTREACH_QUEUE_JSONL}" "${NEXT_DAY_PLAN_MD}" "${DAY}" "${NOW_UTC}" >/dev/null 2>&1 || true
import json, os, sys

queue_path=sys.argv[1]
out_path=sys.argv[2]
day=sys.argv[3]
now_utc=sys.argv[4]

items=[]
if os.path.isfile(queue_path):
  try:
    with open(queue_path,"r",encoding="utf-8") as f:
      for line in f:
        s=line.strip()
        if not s:
          continue
        try:
          obj=json.loads(s)
        except Exception:
          continue
        if isinstance(obj, dict):
          items.append(obj)
  except Exception:
    items=[]

rows=[]
for obj in items[:10]:
  rows.append((str(obj.get("lead_id","") or ""), str(obj.get("template_id","") or "")))

if not rows:
  for i in range(1, 11):
    rows.append((f"lead_placeholder_{i:02d}", "dm_01"))

lines=[]
lines.append("# Next Day Plan (Manual, No Auto-Send)")
lines.append("")
lines.append(f"Day: {day}")
lines.append(f"Timestamp (UTC): {now_utc}")
lines.append("")
lines.append("## Single Metric")
lines.append("- offers_sent target: 10")
lines.append("")
lines.append("## Next 10 Prospects + Template")
for i, (lid, tid) in enumerate(rows, start=1):
  lines.append(f"{i}) {lid} → {tid}")
lines.append("")
lines.append("## Rules")
lines.append("- Send manually (platform-native). No mass automation.")
lines.append("- Personalize 1 sentence using the lead context.")
lines.append("- Track outcomes with the Apollo Lead Pipeline (mark_sent / mark_reply / mark_booked / mark_won).")
lines.append("")

with open(out_path,"w",encoding="utf-8") as f:
  f.write("\n".join(lines).rstrip() + "\n")
PY

  mkdir -p "${LEARNING_DIR}" >/dev/null 2>&1 || true
  cp -f "${NEXT_DAY_PLAN_MD}" "${LEARNING_DIR%/}/NextDayPlan_latest.md" >/dev/null 2>&1 || true
}

apply(){
  mkdir -p "${LEARNING_DIR}" >/dev/null 2>&1 || true
  mkdir -p "${LEADS_DIR}" >/dev/null 2>&1 || true
  : >> "${LEADS_JSONL}" 2>/dev/null || true
  compute_kpis_and_improvements
  update_weekly_rollup
  write_learning_notes
  write_next_day_plan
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
  LEARNING_DIR="${PTN_CORE%/}/PTN_ECON_AI/LEARNING"
  DAILY_JSON="${LEARNING_DIR%/}/daily_${DAY}.json"
  WEEKLY_JSON="${LEARNING_DIR%/}/weekly_rollup.json"
  ARCHIVE_JSONL="${LEARNING_DIR%/}/daily_archive.jsonl"
  OUTREACH_QUEUE_JSONL="${LEADS_DIR%/}/outreach_queue_${DAY}.jsonl"

  say "${GREETING}"
  hr
  say "[${NAME}] version=${VERSION}"
  say "[${NAME}] phi=${PHI} | ${SEP} | ${LEP} | ${MAAT}"
  say "[${NAME}] alignment=${ALIGNMENT}"
  say "[${NAME}] identity=${IDENTITY}"
  say "[${NAME}] timestamp_utc=${NOW_UTC}"
  say "[${NAME}] root=${ROOT}"
  say "[${NAME}] ptn_core=${PTN_CORE}"
  say "[${NAME}] day=${DAY}"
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
  apply || { say "[${NAME}] APPLY_FAIL"; exit 12; }
  say "[${NAME}] APPLY_DONE"
}

main "$@"
