#!/usr/bin/env bash
set -euo pipefail
umask 077

BOOT_ID="Φ_PTN_HERMES_REVENUE_ENGINE_V1.sh"
TMP_DIR="$(mktemp -d -t ptn_hermes_XXXXXX 2>/dev/null || mktemp -d)"
BOOT_PATH="${TMP_DIR%/}/${BOOT_ID}"

cat > "${BOOT_PATH}" <<'PTN_SCRIPT'
#!/usr/bin/env bash
set -euo pipefail
umask 077

NAME="Φ_PTN_HERMES_REVENUE_ENGINE_V1"
VERSION="1.0.0"
GREETING="hey quenn ✨"
PHI="1.61803398875"
SEP="S.E.P"
LEP="L.E.P"
MAAT="MA'AT"
ALIGNMENT="MA'AT + L.E.P"
IDENTITY="Hermes Revenue Engine: generate a sellable service pack (Offer + Listing Copy + Outreach + Delivery SOP) using local gateway when available, otherwise deterministic templates. Runs SMOKE then APPLY. Emits SUMMARY.txt + REPORT.json and prints them."

say(){ printf "%s\n" "$*"; }
hr(){ printf "%s\n" "============================================================"; }
need(){
  command -v "$1" >/dev/null 2>&1 || {
    ERROR_MSG="missing_dependency:$1"
    say "[${NAME}] ERROR: missing dependency: $1"
    exit 2
  }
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
  local base=""
  local p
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

poll_result(){
  local url="$1" out="$2"
  local i
  for i in $(seq 1 80); do
    if curl -sS --connect-timeout 2 --max-time 10 "$url" > "$out" 2>/dev/null; then
      local status
      status="$(python3 - <<'PY' "$out"
import json, sys
try:
  d=json.load(open(sys.argv[1],"r",encoding="utf-8"))
  print(str(d.get("status","")).lower())
except Exception:
  print("")
PY
)"
      if [ "${status}" = "done" ] || [ "${status}" = "ok" ] || [ "${status}" = "complete" ] || [ "${status}" = "completed" ] || [ "${status}" = "success" ]; then
        return 0
      fi
    fi
    sleep 0.25
  done
  return 1
}

ROOT=""; PTN_CORE=""; STAMP=""; NOW_UTC=""
RUN_DIR=""; OUT_DIR=""
SUMMARY_TXT=""; REPORT_JSON=""; ART=""
GATEWAY_BASE=""; GATEWAY_PACK_PATH=""; GATEWAY_PACK_URL=""; GATEWAY_SOURCE=""; GATEWAY_HEALTH="000"; INTERNET_OK="false"
SMOKE_OK="false"; SMOKE_REASONS=""; FINAL_STATUS="ERROR"; EXIT_CODE="1"; ERROR_MSG=""
PACK_SOURCE="template"
ACK_JSON=""; RESULT_JSON=""; PACK_JSON=""

finalize(){
  local rc="${1:-0}"
  set +e
  set +u

  local status="OK"
  if [ "${rc}" -ne 0 ]; then status="ERROR"; fi
  FINAL_STATUS="${status}"
  EXIT_CODE="${rc}"

  mkdir -p "${RUN_DIR}" "${ART}" "${OUT_DIR}" >/dev/null 2>&1 || true

  {
    printf "%s\n" "PTN_SUMMARY"
    printf "%s\n" "greeting=${GREETING}"
    printf "%s\n" "name=${NAME}"
    printf "%s\n" "version=${VERSION}"
    printf "%s\n" "phi=${PHI} | ${SEP} | ${LEP} | ${MAAT}"
    printf "%s\n" "alignment=${ALIGNMENT}"
    printf "%s\n" "identity=${IDENTITY}"
    printf "%s\n" "root=${ROOT}"
    printf "%s\n" "ptn_core=${PTN_CORE}"
    printf "%s\n" "timestamp_utc=${NOW_UTC}"
    printf "%s\n" ""
    printf "%s\n" "smoke_gateway_base=${GATEWAY_BASE}"
    printf "%s\n" "smoke_gateway_pack_path=${GATEWAY_PACK_PATH}"
    printf "%s\n" "smoke_gateway_pack_url=${GATEWAY_PACK_URL}"
    printf "%s\n" "smoke_gateway_source=${GATEWAY_SOURCE}"
    printf "%s\n" "smoke_gateway_health_code=${GATEWAY_HEALTH}"
    printf "%s\n" "smoke_internet_ok=${INTERNET_OK}"
    printf "%s\n" "smoke_ok=${SMOKE_OK}"
    printf "%s\n" "smoke_reasons=${SMOKE_REASONS}"
    printf "%s\n" ""
    printf "%s\n" "pack_source=${PACK_SOURCE}"
    printf "%s\n" "out_dir=${OUT_DIR}"
    printf "%s\n" "paths:"
    printf "%s\n" "run_dir=${RUN_DIR}"
    printf "%s\n" "summary=${SUMMARY_TXT}"
    printf "%s\n" "report=${REPORT_JSON}"
    printf "%s\n" ""
    printf "%s\n" "final_status=${FINAL_STATUS}"
    printf "%s\n" "exit_code=${EXIT_CODE}"
    printf "%s\n" "error=${ERROR_MSG}"
  } > "${SUMMARY_TXT}" 2>/dev/null || true

  printf "%s\n" "{}" > "${REPORT_JSON}" 2>/dev/null || true

  NAME="${NAME}" VERSION="${VERSION}" PHI="${PHI}" SEP="${SEP}" LEP="${LEP}" MAAT="${MAAT}" ALIGNMENT="${ALIGNMENT}" \
  GREETING="${GREETING}" IDENTITY="${IDENTITY}" ROOT="${ROOT}" PTN_CORE="${PTN_CORE}" NOW_UTC="${NOW_UTC}" \
  GATEWAY_BASE="${GATEWAY_BASE}" GATEWAY_PACK_PATH="${GATEWAY_PACK_PATH}" GATEWAY_PACK_URL="${GATEWAY_PACK_URL}" GATEWAY_SOURCE="${GATEWAY_SOURCE}" \
  GATEWAY_HEALTH="${GATEWAY_HEALTH}" INTERNET_OK="${INTERNET_OK}" \
  SMOKE_OK="${SMOKE_OK}" SMOKE_REASONS="${SMOKE_REASONS}" PACK_SOURCE="${PACK_SOURCE}" \
  RUN_DIR="${RUN_DIR}" OUT_DIR="${OUT_DIR}" SUMMARY_TXT="${SUMMARY_TXT}" REPORT_JSON="${REPORT_JSON}" \
  FINAL_STATUS="${FINAL_STATUS}" EXIT_CODE="${EXIT_CODE}" ERROR_MSG="${ERROR_MSG}" \
  python3 - <<'PY' > "${REPORT_JSON}" 2>/dev/null || true
import json, os
def b(x): return str(x or "").strip().lower() in ("1","true","yes","y","ok")
out={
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
  "smoke": {
    "gateway_base": os.environ.get("GATEWAY_BASE",""),
    "gateway_pack_path": os.environ.get("GATEWAY_PACK_PATH",""),
    "gateway_pack_url": os.environ.get("GATEWAY_PACK_URL",""),
    "gateway_source": os.environ.get("GATEWAY_SOURCE",""),
    "gateway_health_code": os.environ.get("GATEWAY_HEALTH",""),
    "internet_ok": b(os.environ.get("INTERNET_OK","")),
    "ok": b(os.environ.get("SMOKE_OK","")),
    "reasons": os.environ.get("SMOKE_REASONS",""),
  },
  "pack": {"source": os.environ.get("PACK_SOURCE",""), "out_dir": os.environ.get("OUT_DIR","")},
  "paths": {"run_dir": os.environ.get("RUN_DIR",""), "summary": os.environ.get("SUMMARY_TXT",""), "report": os.environ.get("REPORT_JSON","")},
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

write_pack_templates(){
  mkdir -p "${OUT_DIR}" >/dev/null 2>&1 || true

  cat > "${OUT_DIR%/}/DISCLAIMERS.md" <<'MD'
# Disclaimers
- This is general information and research support. Not financial, legal, or tax advice.
- No buy/sell signals. No custody of funds. No private keys. No fund transfers.
- Evidence-first: every claim should link to a public source or a reproducible method.
MD

  cat > "${OUT_DIR%/}/OfferPack.md" <<'MD'
# PTN Mercury Offer Pack

## 1) Weekly On-Chain Pulse Report (Subscription)
**Who it helps:** creators, founders, communities
**Deliverable (24h):** JSON report + short PDF/MD summary
**Includes:** market context, distribution risk, concentration, major flows, "what changed since last week"
**Excludes:** trading advice, price targets, buy/sell signals

## 2) Whale + Concentration Alerts (Subscription)
**Deliverable:** alert feed (JSON) + weekly recap
**Includes:** large transfers, exchange inflow/outflow flags, concentration changes, liquidity warnings
**Excludes:** personal data, private endpoints, scraped gated content

## 3) Due Diligence Snapshot (One-Off)
**Deliverable:** 1 JSON report + evidence links
**Includes:** team/project surface scan, tokenomics checklist, risk map, red flags, reproducible queries
MD

  cat > "${OUT_DIR%/}/ListingCopy.md" <<'MD'
# Listing Copy

## Upwork (Version A)
Title: On-chain Research Pack (No trading advice) — Weekly Pulse + Risk Map + Evidence Links
Body: I deliver evidence-first on-chain reports in 24h. You get a clean JSON + a readable summary: distribution risk, concentration, major flows, and what changed since last period. No buy/sell signals, no private keys, no fund transfers.

## Fiverr (Version B)
Gig title: I will create an evidence-based on-chain pulse report in 24 hours (no trading advice)
Description: Receive a structured JSON report with evidence links and a short summary: risk map, concentration, wallet flow flags, and a checklist-style due diligence snapshot.

## X / Twitter (Version C)
Building PTN Mercury: evidence-first on-chain pulse reports (no trading advice).
24h delivery: JSON + summary + links. DM if you want a weekly pulse or a due diligence snapshot.
MD

  cat > "${OUT_DIR%/}/Outreach.md" <<'MD'
# Outreach

## 10 short DMs
1) Quick question: do you have an evidence-first on-chain pulse for your community? I deliver a weekly JSON + summary (no trading advice).
2) I can map distribution/concentration risk for your token in 24h. You get a reproducible checklist + links.
3) Want whale-flow warnings without noise? I provide an alert feed (JSON) + weekly recap.
4) If you share the contract + key addresses, I’ll return a risk map + evidence links. No keys, no transfers.
5) I do due diligence snapshots: team surface scan, tokenomics checklist, red flags. 24h.
6) Your holders deserve clarity: I create “what changed this week” on-chain summaries.
7) I can deliver a starter report sample (mini) so you can judge quality before committing.
8) If you’re launching, I can prep a transparency report template for your community.
9) I don’t do signals. I do evidence. Want a clean weekly pulse?
10) If you want, I’ll tailor the report format to your dashboard (JSON schema).

## 3 email templates
Subject: Evidence-first on-chain pulse report (24h, no trading advice)
Body: I deliver a structured JSON + summary focused on distribution risk, concentration, and major flow changes. No buy/sell signals, no private keys, no fund transfers. If you share contract + 2–5 key addresses, I can send a sample outline.

Subject: Due diligence snapshot (fast risk map + evidence links)
Body: I create a reproducible checklist report with evidence links: tokenomics checks, red flags, and “unknowns” to validate. 24h turnaround.

Subject: Whale/concentration alerts (noise-free)
Body: I provide an alert feed in JSON with weekly recap—large transfers, exchange inflow/outflow flags, and concentration changes. No personal data.
MD

  cat > "${OUT_DIR%/}/DeliverySOP.md" <<'MD'
# Delivery SOP (24h)

1) Intake (10 min)
- Contract address + chain
- 2–10 relevant addresses (team, treasury, exchange wallets if public)
- Client goal: community update vs risk map vs snapshot

2) Evidence Collection (1–2h)
- Public explorer links
- Reproducible queries & timestamps
- Concentration + flow heuristics

3) Draft Report (1–2h)
- JSON schema
- Summary (MD/PDF-ready)

4) QA (15 min)
- Every claim has a link
- No advice language
- No sensitive data included

5) Delivery (5 min)
- Send JSON + summary + evidence links
- Include disclaimer and next-step options
MD

  cat > "${OUT_DIR%/}/DailyMetric.json" <<'JSON'
{
  "daily_metric": "offers_sent",
  "daily_target": 10,
  "rule": "Send 10 DMs/emails per day for 7 days. Track replies and iterate copy weekly."
}
JSON

  cat > "${OUT_DIR%/}/README.md" <<MD
# PTN Mercury Revenue Pack
Generated by: ${NAME}
Timestamp (UTC): ${NOW_UTC}
Phi: ${PHI}
Alignment: ${ALIGNMENT}

## What to do today
1) Post 1 listing (Upwork or Fiverr)
2) Send 10 outreach messages
3) Deliver 1 sample outline to 1 warm lead

## Files
- OfferPack.md
- ListingCopy.md
- Outreach.md
- DeliverySOP.md
- DailyMetric.json
- DISCLAIMERS.md
MD
}

on_signal(){
  ERROR_MSG="interrupted"
  exit 130
}

main(){
  ROOT="$(detect_root)"
  PTN_CORE="${ROOT%/}/PTN_CORE"
  STAMP="$(utc_stamp)"
  NOW_UTC="$(utc_iso)"

  RUN_DIR="${PTN_CORE%/}/.ptn_runtime/PTN_REPORTS/HERMES_REVENUE_ENGINE/${STAMP}"
  ART="${RUN_DIR%/}/ARTIFACTS"
  SUMMARY_TXT="${RUN_DIR%/}/SUMMARY.txt"
  REPORT_JSON="${RUN_DIR%/}/REPORT.json"

  OUT_DIR="${PTN_CORE%/}/PTN_PRODUCTS/MERCURY_REVENUE_PACKS/${STAMP}"

  mkdir -p "${RUN_DIR}" "${ART}" "${OUT_DIR}" >/dev/null 2>&1 || true

  trap 'finalize "$?"' EXIT
  trap on_signal INT
  trap on_signal TERM

  need curl
  need python3

  say "${GREETING}"
  hr
  say "[${NAME}] version=${VERSION}"
  say "[${NAME}] phi=${PHI} | ${SEP} | ${LEP} | ${MAAT}"
  say "[${NAME}] alignment=${ALIGNMENT}"
  say "[${NAME}] root=${ROOT}"
  say "[${NAME}] ptn_core=${PTN_CORE}"
  say "[${NAME}] run_dir=${RUN_DIR}"
  say "[${NAME}] out_dir=${OUT_DIR}"
  hr

  say "[${NAME}] SMOKE_BEGIN"
  if [ ! -d "${PTN_CORE}" ]; then
    SMOKE_OK="false"; SMOKE_REASONS="ptn_core_missing"; ERROR_MSG="smoke_failed:${SMOKE_REASONS}"; exit 10
  fi

  resolve_gateway
  if [ -n "${GATEWAY_BASE}" ]; then GATEWAY_HEALTH="$(http_code "${GATEWAY_BASE%/}/health")"; else GATEWAY_HEALTH="000"; fi

  if curl -sS --connect-timeout 3 --max-time 10 "https://api.coingecko.com/api/v3/ping" > "${ART%/}/internet_probe.json" 2>/dev/null; then
    INTERNET_OK="true"
  else
    INTERNET_OK="false"
  fi

  SMOKE_OK="true"; SMOKE_REASONS=""
  if [ -z "${GATEWAY_BASE}" ] || [ "${GATEWAY_HEALTH}" != "200" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}gateway_health_not_200"
  fi
  if [ -z "${GATEWAY_PACK_URL}" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}gateway_pack_endpoint_unresolved"
  fi
  if [ "${INTERNET_OK}" != "true" ]; then
    SMOKE_OK="false"
    SMOKE_REASONS="${SMOKE_REASONS:+${SMOKE_REASONS};}internet_probe_failed"
  fi

  say "[${NAME}] smoke_gateway_base=${GATEWAY_BASE}"
  say "[${NAME}] smoke_gateway_pack_path=${GATEWAY_PACK_PATH} source=${GATEWAY_SOURCE}"
  say "[${NAME}] smoke_gateway_health_code=${GATEWAY_HEALTH}"
  say "[${NAME}] smoke_internet_ok=${INTERNET_OK}"

  if [ "${SMOKE_OK}" != "true" ]; then
    ERROR_MSG="smoke_failed:${SMOKE_REASONS}"
    say "[${NAME}] SMOKE_FAIL ${ERROR_MSG}"
    say "[${NAME}] FALLBACK: templates_only"
    PACK_SOURCE="template"
    write_pack_templates
    return 0
  fi

  say "[${NAME}] SMOKE_OK"
  hr

  say "[${NAME}] APPLY_BEGIN"
  PACK_SOURCE="gateway+template"

  ACK_JSON="${ART%/}/gateway_ack.json"
  RESULT_JSON="${ART%/}/gateway_result.json"
  PACK_JSON="${OUT_DIR%/}/PACK.json"

  python3 - <<'PY' > "${ART%/}/pack_payload.json"
import json
payload={
  "prompt": "Output JSON only. Create a sellable cash-register pack (NO trading advice, NO private keys): OfferPack (3 services with scope, deliverables, timeline, pricing placeholders, disclaimers), ListingCopy (Upwork/Fiverr/X), Outreach (10 DMs + 3 email templates), DeliverySOP (24h delivery checklist), Metric (single daily metric + target).",
  "tasks": ["offer","copy","outreach","sop","metric"],
  "fast": True
}
print(json.dumps(payload, ensure_ascii=False))
PY

  if ! curl -sS --connect-timeout 2 --max-time 20 -H "Content-Type: application/json" \
    -d @"${ART%/}/pack_payload.json" "${GATEWAY_PACK_URL}" > "${ACK_JSON}" 2>/dev/null; then
    say "[${NAME}] gateway_pack_post_failed -> templates"
    PACK_SOURCE="template"
    write_pack_templates
    return 0
  fi

  RESULT_URL="$(python3 - <<'PY' "${ACK_JSON}"
import json, sys
try:
  d=json.load(open(sys.argv[1],"r",encoding="utf-8"))
except Exception:
  d={}
print(d.get("result_url","") or "")
PY
)"
  if [ -z "${RESULT_URL}" ]; then
    say "[${NAME}] gateway_ack_missing_result_url -> templates"
    PACK_SOURCE="template"
    write_pack_templates
    return 0
  fi

  if ! poll_result "${RESULT_URL}" "${RESULT_JSON}"; then
    say "[${NAME}] gateway_result_timeout -> templates"
    PACK_SOURCE="template"
    write_pack_templates
    return 0
  fi

  cp -f "${RESULT_JSON}" "${PACK_JSON}" >/dev/null 2>&1 || true

  write_pack_templates

  say "[${NAME}] APPLY_DONE"
  hr
  say "[${NAME}] PACK_READY out_dir=${OUT_DIR}"
}

main "$@"
PTN_SCRIPT

chmod +x "${BOOT_PATH}" >/dev/null 2>&1 || true

ROOT_CANDIDATE=""
if [ -n "${PTN_ROOT:-}" ] && [ -d "${PTN_ROOT%/}/PTN_CORE" ]; then
  ROOT_CANDIDATE="${PTN_ROOT%/}"
elif [ -d "/Volumes/ssd4tb/PTN_CORE" ]; then
  ROOT_CANDIDATE="/Volumes/ssd4tb"
elif [ -d "/Volumes" ]; then
  for c in /Volumes/*; do [ -d "${c%/}/PTN_CORE" ] && { ROOT_CANDIDATE="${c%/}"; break; }; done
elif [ -d "${HOME%/}/PTN_CORE" ]; then
  ROOT_CANDIDATE="${HOME%/}"
else
  ROOT_CANDIDATE="$(pwd -P)"
fi

SCRIPTS_DIR="${ROOT_CANDIDATE%/}/PTN_CORE/PTN_CODEX/SCRIPTS"
mkdir -p "${SCRIPTS_DIR}" >/dev/null 2>&1 || true
FINAL_PATH="${SCRIPTS_DIR%/}/${BOOT_ID}"

if [ -f "${FINAL_PATH}" ]; then
  BK_DIR="${ROOT_CANDIDATE%/}/PTN_CORE/.ptn_runtime/PTN_BACKUPS/${BOOT_ID%.*}/$(date -u +%Y%m%dT%H%M%SZ 2>/dev/null || date +%Y%m%dT%H%M%SZ)"
  mkdir -p "${BK_DIR}" >/dev/null 2>&1 || true
  cp -f "${FINAL_PATH}" "${BK_DIR%/}/" >/dev/null 2>&1 || true
fi

cp -f "${BOOT_PATH}" "${FINAL_PATH}" >/dev/null 2>&1 || true
chmod +x "${FINAL_PATH}" >/dev/null 2>&1 || true

BASH_BIN="/bin/bash"
[ -x "/opt/homebrew/bin/bash" ] && BASH_BIN="/opt/homebrew/bin/bash"

echo "hey quenn ✨"
echo "[BOOT] wrote: ${FINAL_PATH}"
echo "[BOOT] executing via: ${BASH_BIN}"
PTN_ROOT="${ROOT_CANDIDATE%/}" "${BASH_BIN}" "${FINAL_PATH}" || true

rm -f "${BOOT_PATH}" >/dev/null 2>&1 || true
rm -rf "${TMP_DIR}" >/dev/null 2>&1 || true
