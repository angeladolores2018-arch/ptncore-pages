#!/usr/bin/env python3
"""
PTN Economic AI — Money Loop (stdlib-only).

Human-in-the-loop operational loop:
- Generate a daily outbound queue (JSONL, 10 items by default)
- Append events to an event ledger (JSONL)
- Compute daily KPI snapshot (JSON)
- Generate a daily dashboard (Markdown)

No auto-send. No secrets. No trading advice. No fund transfers. No private keys.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


NAME = "Φ_PTN_MERCURY_MONEY_LOOP_V1"
VERSION = "0.1.0"
GREETING = "hey quenn ✨"
PHI = "1.61803398875"
SEP = "S.E.P"
LEP = "L.E.P"
MAAT = "MA'AT"
ALIGNMENT = "MA'AT + L.E.P"
IDENTITY = (
    "Mercury Money Loop: human-in-the-loop outbound queue + event ledger + KPI + dashboard. "
    "Runs SMOKE then APPLY. Always emits SUMMARY.txt + REPORT.json."
)


def utc_stamp() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def utc_day() -> str:
    return time.strftime("%Y%m%d", time.gmtime())


def _fnum(x: Any) -> float:
    try:
        v = float(str(x or "0").strip())
        return v if v >= 0 else 0.0
    except Exception:
        return 0.0


def detect_ptn_core(ptn_core_arg: str) -> Path:
    if ptn_core_arg:
        p = Path(ptn_core_arg).expanduser().resolve()
        return p
    env_root = str(os.environ.get("PTN_ROOT", "") or "").strip()
    if env_root:
        r = Path(env_root).expanduser().resolve()
        if (r / "PTN_CORE").is_dir():
            return (r / "PTN_CORE").resolve()
    # Script lives in PTN_CORE/PTN_ECON_AI/...
    return Path(__file__).resolve().parents[1]


def choose_stamp(base: str, root: Path) -> str:
    stamp = base
    i = 0
    while (root / stamp).exists():
        i += 1
        stamp = f"{base}_{i}"
    return stamp


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def safe_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def scan_sensitive_files(dir_path: Path) -> Dict[str, Any]:
    patterns = [
        ".env",
        "id_rsa",
        "id_ed25519",
    ]
    suffixes = [
        ".pem",
        ".key",
        ".p12",
        ".pfx",
    ]
    hits: List[str] = []
    try:
        for p in dir_path.glob("*"):
            name = p.name.lower()
            if any(name == pat for pat in patterns):
                hits.append(str(p))
                continue
            if any(name.endswith(suf) for suf in suffixes):
                hits.append(str(p))
    except Exception:
        hits = []
    return {
        "scanned_dir": str(dir_path),
        "suspicious_files": hits[:200],
        "risk_flags": {
            "suspicious_files_present": bool(hits),
        },
    }


def load_validator(ptn_core: Path):
    import importlib.util

    validator_path = ptn_core / "PTN_ECON_AI" / "validate_json.py"
    spec = importlib.util.spec_from_file_location("_ptn_validate_json", str(validator_path))
    if spec is None or spec.loader is None:
        raise RuntimeError("failed_to_load_validator")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return mod


def validate_json_file(validator_mod, *, schema_path: Path, json_path: Path) -> Tuple[bool, List[str]]:
    schema = validator_mod.load_json(str(schema_path))
    instance = validator_mod.load_json(str(json_path))
    return validator_mod.validate_one(schema, instance, str(json_path), 50)


def validate_jsonl_file(validator_mod, *, schema_path: Path, jsonl_path: Path) -> Tuple[bool, List[str]]:
    schema = validator_mod.load_json(str(schema_path))
    errors: List[str] = []
    ok_all = True
    try:
        for i, line in enumerate(jsonl_path.read_text(encoding="utf-8").splitlines(), start=1):
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                ok_all = False
                errors.append(f"{jsonl_path}:line:{i}: invalid_json")
                continue
            ok, errs = validator_mod.validate_one(schema, obj, f"{jsonl_path}:line:{i}", 50)
            if not ok:
                ok_all = False
                errors.extend(errs)
                if len(errors) > 50:
                    break
    except Exception as e:
        return False, [f"{jsonl_path}: read_error: {e}"]
    return ok_all, errors[:50]


def load_leads_for_queue(leads_dir: Path) -> List[Dict[str, Any]]:
    lead_list_path = leads_dir / "LeadList.json"
    if not lead_list_path.is_file():
        return []
    try:
        obj = load_json(lead_list_path)
    except Exception:
        return []
    leads = obj.get("leads") if isinstance(obj, dict) else None
    return [x for x in leads if isinstance(x, dict)] if isinstance(leads, list) else []


def choose_template_id(offer_sku: str) -> str:
    sku = (offer_sku or "").strip().upper()
    if sku == "PTN-DD-SNAPSHOT-24H":
        return "dm_01"
    if sku == "PTN-PULSE-WEEKLY":
        return "dm_03"
    if sku == "PTN-WHALE-ALERTS":
        return "dm_04"
    if sku == "PTN-AUTO-BLUEPRINT-24H":
        return "ops_dm_01"
    return "dm_02"


def generate_outbound_queue(*, leads_dir: Path, day: str, now_utc: str, count: int) -> Path:
    out_path = leads_dir / f"outbound_queue_{day}.jsonl"
    leads = load_leads_for_queue(leads_dir)

    items: List[Dict[str, Any]] = []
    for i, lead in enumerate(leads[:count], start=1):
        lead_id = str(lead.get("lead_id", "") or "").strip() or f"lead_placeholder_{i:02d}"
        channel = str(lead.get("channel", "") or "manual").strip() or "manual"
        offer_sku = str(lead.get("offer_sku", "") or "PTN-DD-SNAPSHOT-24H").strip() or "PTN-DD-SNAPSHOT-24H"
        items.append(
            {
                "timestamp_utc": now_utc,
                "id": f"oq_{i:02d}",
                "lead_id": lead_id,
                "channel": channel,
                "template_id": choose_template_id(offer_sku),
                "personalization_fields": {
                    "lead_name": str(lead.get("name", "") or ""),
                    "offer_sku": offer_sku,
                },
                "status": "todo",
                "timestamps": {"created_utc": now_utc},
                "notes": "",
            }
        )

    while len(items) < count:
        i = len(items) + 1
        items.append(
            {
                "timestamp_utc": now_utc,
                "id": f"oq_{i:02d}",
                "lead_id": f"lead_placeholder_{i:02d}",
                "channel": "manual",
                "template_id": "dm_01",
                "personalization_fields": {"lead_name": "", "offer_sku": "PTN-DD-SNAPSHOT-24H"},
                "status": "todo",
                "timestamps": {"created_utc": now_utc},
                "notes": "placeholder (replace with a real lead)",
            }
        )

    safe_mkdir(leads_dir)
    with open(out_path, "w", encoding="utf-8") as f:
        for obj in items:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    return out_path


def append_event(
    *,
    leads_dir: Path,
    day: str,
    now_utc: str,
    lead_id: str,
    event: str,
    channel: str,
    offer_sku: str,
    value_usd: float,
    notes: str,
) -> Path:
    out_path = leads_dir / f"event_ledger_{day}.jsonl"
    safe_mkdir(leads_dir)

    event_id = f"ev_{day}_{int(time.time())}_{os.getpid()}"
    obj = {
        "timestamp_utc": now_utc,
        "event_id": event_id,
        "lead_id": lead_id,
        "event": event,
        "channel": channel,
        "offer_sku": offer_sku,
        "value_usd": round(max(0.0, value_usd), 2),
        "notes": notes,
    }
    with open(out_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    return out_path


def compute_kpi_from_ledger(*, leads_dir: Path, day: str, now_utc: str) -> Tuple[Path, Dict[str, Any]]:
    ledger_path = leads_dir / f"event_ledger_{day}.jsonl"
    out_path = leads_dir / f"money_kpi_{day}.json"

    offers_sent = 0
    replies = 0
    calls_booked = 0
    paid_orders = 0
    revenue_usd = 0.0

    if ledger_path.is_file():
        for line in ledger_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            ev = str(obj.get("event", "") or "").strip().lower()
            if ev == "sent":
                offers_sent += 1
            elif ev == "replied":
                replies += 1
            elif ev == "call_booked":
                calls_booked += 1
            elif ev == "paid":
                paid_orders += 1
                revenue_usd += _fnum(obj.get("value_usd", 0))

    out = {
        "timestamp_utc": now_utc,
        "day": day,
        "offers_sent": offers_sent,
        "replies": replies,
        "calls_booked": calls_booked,
        "paid_orders": paid_orders,
        "revenue_usd": round(revenue_usd, 2),
        "notes": "computed from event_ledger (manual-only; no auto-send)",
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return out_path, out


def write_dashboard(
    *,
    leads_dir: Path,
    day: str,
    now_utc: str,
    queue_path: Path,
    ledger_path: Path,
    kpi: Dict[str, Any],
) -> Path:
    out_path = leads_dir / f"money_dashboard_{day}.md"

    offers_sent = int(kpi.get("offers_sent", 0) or 0)
    replies = int(kpi.get("replies", 0) or 0)
    calls_booked = int(kpi.get("calls_booked", 0) or 0)
    paid_orders = int(kpi.get("paid_orders", 0) or 0)
    revenue_usd = _fnum(kpi.get("revenue_usd", 0))

    lines: List[str] = []
    lines.append("# PTN Money Loop — Daily Dashboard (Manual, No Auto-Send)")
    lines.append("")
    lines.append(f"Day (UTC): {day}")
    lines.append(f"Timestamp (UTC): {now_utc}")
    lines.append("")
    lines.append("## KPI (Today)")
    lines.append(f"- offers_sent: {offers_sent} (target 10)")
    lines.append(f"- replies: {replies}")
    lines.append(f"- calls_booked: {calls_booked}")
    lines.append(f"- paid_orders: {paid_orders}")
    lines.append(f"- revenue_usd: {revenue_usd:.2f}")
    lines.append("")
    lines.append("## Files")
    lines.append(f"- outbound_queue: {queue_path}")
    lines.append(f"- event_ledger: {ledger_path}")
    lines.append(f"- kpi: {leads_dir / f'money_kpi_{day}.json'}")
    lines.append("")
    lines.append("## 20-Minute Execution (Today)")
    lines.append("1) Open outbound_queue and pick 10 items.")
    lines.append("2) Send manually (platform-native). No bulk automation.")
    lines.append("3) After each send, log the event: sent.")
    lines.append("4) Log replies/calls/paid as they happen.")
    lines.append("")
    lines.append("## Guardrails")
    lines.append("- No trading advice. No buy/sell signals. No price targets.")
    lines.append("- No private keys. No signing. No fund transfers.")
    lines.append("- No scraping gated/paid content or violating terms.")
    lines.append("- Evidence-first deliverables only.")
    lines.append("")
    lines.append("## Recovery")
    lines.append("- If you see braceparam>/quote>, press Ctrl-C and paste the full block again.")
    lines.append("")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    return out_path


@dataclass
class RunContext:
    ptn_core: Path
    now_utc: str
    stamp: str
    run_dir: Path
    summary_path: Path
    report_path: Path
    mode: str
    smoke_ok: bool = False
    smoke_reasons: List[str] = None  # type: ignore[assignment]
    apply_ok: bool = False
    apply_reasons: List[str] = None  # type: ignore[assignment]
    outputs: Dict[str, str] = None  # type: ignore[assignment]
    kpi: Dict[str, Any] = None  # type: ignore[assignment]
    rights_scan: Dict[str, Any] = None  # type: ignore[assignment]
    error: str = ""


def write_summary(ctx: RunContext, rc: int) -> None:
    lines = []
    lines.append("PTN_SUMMARY")
    lines.append(f"greeting={GREETING}")
    lines.append(f"name={NAME}")
    lines.append(f"version={VERSION}")
    lines.append(f"phi={PHI} | {SEP} | {LEP} | {MAAT}")
    lines.append(f"alignment={ALIGNMENT}")
    lines.append(f"identity={IDENTITY}")
    lines.append(f"timestamp_utc={ctx.now_utc}")
    lines.append(f"ptn_core={ctx.ptn_core}")
    lines.append("")
    lines.append(f"mode={ctx.mode}")
    lines.append(f"smoke_ok={str(bool(ctx.smoke_ok)).lower()}")
    lines.append(f"smoke_reasons={';'.join(ctx.smoke_reasons or [])}")
    lines.append(f"apply_ok={str(bool(ctx.apply_ok)).lower()}")
    lines.append(f"apply_reasons={';'.join(ctx.apply_reasons or [])}")
    lines.append("")
    lines.append("paths:")
    lines.append(f"run_dir={ctx.run_dir}")
    lines.append(f"summary={ctx.summary_path}")
    lines.append(f"report={ctx.report_path}")
    lines.append("")
    lines.append(f"exit_code={rc}")
    lines.append(f"error={ctx.error}")
    ctx.summary_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_report(ctx: RunContext, rc: int) -> None:
    out = {
        "meta": {
            "greeting": GREETING,
            "name": NAME,
            "version": VERSION,
            "phi": PHI,
            "protocols": {"SEP": SEP, "LEP": LEP, "MAAT": MAAT},
            "alignment": ALIGNMENT,
            "identity": IDENTITY,
            "timestamp_utc": ctx.now_utc,
            "root": str(ctx.ptn_core.parent) if ctx.ptn_core.name == "PTN_CORE" else str(ctx.ptn_core),
            "run_dir": str(ctx.run_dir),
            "mode": ctx.mode,
        },
        "smoke": {"ok": bool(ctx.smoke_ok), "reasons": ctx.smoke_reasons or []},
        "apply": {"ok": bool(ctx.apply_ok), "reasons": ctx.apply_reasons or [], "outputs": ctx.outputs or {}},
        "kpi": ctx.kpi or {},
        "rights_scan": ctx.rights_scan or {},
        "final_status": "OK" if rc == 0 else "ERROR",
        "exit_code": int(rc),
        "error": ctx.error,
    }
    ctx.report_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_smoke(ctx: RunContext) -> bool:
    reasons: List[str] = []

    if not ctx.ptn_core.is_dir():
        reasons.append("ptn_core_missing")

    leads_dir = ctx.ptn_core / "PTN_LEADS"
    try:
        safe_mkdir(leads_dir)
        test_path = leads_dir / ".ptn_write_probe"
        test_path.write_text("ok\n", encoding="utf-8")
        test_path.unlink(missing_ok=True)  # type: ignore[arg-type]
    except Exception:
        reasons.append("ptn_leads_not_writable")

    schemas_dir = ctx.ptn_core / "PTN_ECON_AI" / "SCHEMAS"
    schema_queue = schemas_dir / "outreach_queue_item.schema.json"
    schema_ledger = schemas_dir / "event_ledger_item.schema.json"
    schema_kpi = schemas_dir / "kpi.schema.json"
    validator_py = ctx.ptn_core / "PTN_ECON_AI" / "validate_json.py"

    for p, key in [
        (schema_queue, "schema_missing_outbound_queue"),
        (schema_ledger, "schema_missing_event_ledger"),
        (schema_kpi, "schema_missing_kpi"),
        (validator_py, "validator_missing"),
    ]:
        if not p.is_file():
            reasons.append(key)

    ctx.smoke_reasons = reasons
    ctx.smoke_ok = not reasons
    return ctx.smoke_ok


def run_apply(ctx: RunContext, *, day: str, count: int) -> bool:
    reasons: List[str] = []
    outputs: Dict[str, str] = {}
    kpi_out: Dict[str, Any] = {}

    leads_dir = ctx.ptn_core / "PTN_LEADS"
    schemas_dir = ctx.ptn_core / "PTN_ECON_AI" / "SCHEMAS"
    schema_queue = schemas_dir / "outreach_queue_item.schema.json"
    schema_ledger = schemas_dir / "event_ledger_item.schema.json"
    schema_kpi = schemas_dir / "kpi.schema.json"

    validator_mod = load_validator(ctx.ptn_core)

    queue_path = generate_outbound_queue(leads_dir=leads_dir, day=day, now_utc=ctx.now_utc, count=count)
    outputs["outbound_queue_jsonl"] = str(queue_path)

    ledger_path = leads_dir / f"event_ledger_{day}.jsonl"
    if not ledger_path.exists():
        ledger_path.write_text("", encoding="utf-8")
    outputs["event_ledger_jsonl"] = str(ledger_path)

    kpi_path, kpi = compute_kpi_from_ledger(leads_dir=leads_dir, day=day, now_utc=ctx.now_utc)
    outputs["kpi_json"] = str(kpi_path)
    kpi_out = kpi

    dashboard_path = write_dashboard(
        leads_dir=leads_dir,
        day=day,
        now_utc=ctx.now_utc,
        queue_path=queue_path,
        ledger_path=ledger_path,
        kpi=kpi,
    )
    outputs["dashboard_md"] = str(dashboard_path)

    ok_q, err_q = validate_jsonl_file(validator_mod, schema_path=schema_queue, jsonl_path=queue_path)
    if not ok_q:
        reasons.append("outbound_queue_schema_fail")
        (ctx.run_dir / "ARTIFACTS" / "outbound_queue_schema_errors.txt").write_text(
            "\n".join(err_q) + "\n", encoding="utf-8"
        )

    ok_l, err_l = validate_jsonl_file(validator_mod, schema_path=schema_ledger, jsonl_path=ledger_path)
    if not ok_l:
        reasons.append("event_ledger_schema_fail")
        (ctx.run_dir / "ARTIFACTS" / "event_ledger_schema_errors.txt").write_text("\n".join(err_l) + "\n", encoding="utf-8")

    ok_k, err_k = validate_json_file(validator_mod, schema_path=schema_kpi, json_path=kpi_path)
    if not ok_k:
        reasons.append("kpi_schema_fail")
        (ctx.run_dir / "ARTIFACTS" / "kpi_schema_errors.txt").write_text("\n".join(err_k) + "\n", encoding="utf-8")

    ctx.apply_reasons = reasons
    ctx.apply_ok = not reasons
    ctx.outputs = outputs
    ctx.kpi = kpi_out
    ctx.rights_scan = scan_sensitive_files(leads_dir)
    return ctx.apply_ok


def cmd_queue(ptn_core: Path, *, day: str, count: int) -> int:
    now_utc = utc_iso()
    leads_dir = ptn_core / "PTN_LEADS"
    queue_path = generate_outbound_queue(leads_dir=leads_dir, day=day, now_utc=now_utc, count=count)
    print(queue_path)
    return 0


def cmd_event(ptn_core: Path, *, day: str, lead_id: str, event: str, channel: str, offer_sku: str, value_usd: float, notes: str) -> int:
    now_utc = utc_iso()
    leads_dir = ptn_core / "PTN_LEADS"
    ledger_path = append_event(
        leads_dir=leads_dir,
        day=day,
        now_utc=now_utc,
        lead_id=lead_id,
        event=event,
        channel=channel,
        offer_sku=offer_sku,
        value_usd=value_usd,
        notes=notes,
    )
    print(ledger_path)
    return 0


def cmd_kpi(ptn_core: Path, *, day: str) -> int:
    now_utc = utc_iso()
    leads_dir = ptn_core / "PTN_LEADS"
    kpi_path, _ = compute_kpi_from_ledger(leads_dir=leads_dir, day=day, now_utc=now_utc)
    print(kpi_path)
    return 0


def cmd_dashboard(ptn_core: Path, *, day: str) -> int:
    now_utc = utc_iso()
    leads_dir = ptn_core / "PTN_LEADS"
    queue_path = leads_dir / f"outbound_queue_{day}.jsonl"
    ledger_path = leads_dir / f"event_ledger_{day}.jsonl"
    kpi_path = leads_dir / f"money_kpi_{day}.json"
    kpi: Dict[str, Any] = {}
    if kpi_path.is_file():
        try:
            kpi = load_json(kpi_path)
        except Exception:
            kpi = {}
    out_path = write_dashboard(
        leads_dir=leads_dir,
        day=day,
        now_utc=now_utc,
        queue_path=queue_path,
        ledger_path=ledger_path,
        kpi=kpi,
    )
    print(out_path)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="ptn_money_loop.py")
    ap.add_argument("--ptn-core", default="", help="Path to PTN_CORE (optional)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_smoke = sub.add_parser("smoke", help="SMOKE phase (read-only checks). Writes SUMMARY.txt + REPORT.json.")
    p_smoke.add_argument("--stamp", default="", help="Override run stamp (optional)")

    p_apply = sub.add_parser("apply", help="APPLY phase (no-delete). Writes dashboard + report artifacts.")
    p_apply.add_argument("--stamp", default="", help="Override run stamp (optional)")
    p_apply.add_argument("--day", default="", help="UTC day YYYYMMDD (default: today)")
    p_apply.add_argument("--count", type=int, default=10, help="Queue size (default: 10)")

    p_queue = sub.add_parser("queue", help="Generate outbound queue JSONL (no run dir).")
    p_queue.add_argument("--day", default="", help="UTC day YYYYMMDD (default: today)")
    p_queue.add_argument("--count", type=int, default=10, help="Queue size (default: 10)")

    p_event = sub.add_parser("event", help="Append event to ledger JSONL (no run dir).")
    p_event.add_argument("--day", default="", help="UTC day YYYYMMDD (default: today)")
    p_event.add_argument("--lead-id", required=True, help="Lead ID")
    p_event.add_argument("--event", required=True, choices=["sent", "replied", "call_booked", "paid"], help="Event type")
    p_event.add_argument("--channel", default="manual", help="Channel (e.g., upwork, fiverr, x, email)")
    p_event.add_argument("--offer-sku", default="PTN-DD-SNAPSHOT-24H", help="Offer SKU")
    p_event.add_argument("--value-usd", default="0", help="Revenue for paid events (USD)")
    p_event.add_argument("--notes", default="", help="Optional notes")

    p_kpi = sub.add_parser("kpi", help="Compute KPI JSON from event ledger (no run dir).")
    p_kpi.add_argument("--day", default="", help="UTC day YYYYMMDD (default: today)")

    p_dash = sub.add_parser("dashboard", help="Generate dashboard markdown (no run dir).")
    p_dash.add_argument("--day", default="", help="UTC day YYYYMMDD (default: today)")

    args = ap.parse_args()
    ptn_core = detect_ptn_core(args.ptn_core)

    # Default: always print the greeting line exactly once for SMOKE/APPLY (standard UX).
    if args.cmd in ("smoke", "apply"):
        print(GREETING)

    if args.cmd == "queue":
        return cmd_queue(ptn_core, day=(args.day or "").strip() or utc_day(), count=max(1, int(args.count)))

    if args.cmd == "event":
        return cmd_event(
            ptn_core,
            day=(args.day or "").strip() or utc_day(),
            lead_id=str(args.lead_id or "").strip(),
            event=str(args.event or "").strip(),
            channel=str(args.channel or "").strip() or "manual",
            offer_sku=str(args.offer_sku or "").strip() or "PTN-DD-SNAPSHOT-24H",
            value_usd=_fnum(args.value_usd),
            notes=str(args.notes or ""),
        )

    if args.cmd == "kpi":
        return cmd_kpi(ptn_core, day=(args.day or "").strip() or utc_day())

    if args.cmd == "dashboard":
        return cmd_dashboard(ptn_core, day=(args.day or "").strip() or utc_day())

    now_utc = utc_iso()
    reports_root = ptn_core / ".ptn_runtime" / "PTN_REPORTS" / "ECON_MONEY_LOOP"
    safe_mkdir(reports_root)

    base_stamp = (args.stamp or "").strip() or utc_stamp()
    stamp = choose_stamp(base_stamp, reports_root)
    run_dir = reports_root / stamp
    artifacts_dir = run_dir / "ARTIFACTS"
    safe_mkdir(artifacts_dir)

    ctx = RunContext(
        ptn_core=ptn_core,
        now_utc=now_utc,
        stamp=stamp,
        run_dir=run_dir,
        summary_path=run_dir / "SUMMARY.txt",
        report_path=run_dir / "REPORT.json",
        mode=args.cmd,
        smoke_reasons=[],
        apply_reasons=[],
        outputs={},
        kpi={},
        rights_scan={},
    )

    rc = 1
    try:
        if args.cmd == "smoke":
            ok = run_smoke(ctx)
            rc = 0 if ok else 10
            return rc

        if args.cmd == "apply":
            if not run_smoke(ctx):
                ctx.error = "smoke_failed:" + ";".join(ctx.smoke_reasons or [])
                rc = 10
                return rc
            day = (args.day or "").strip() or utc_day()
            count = max(1, int(args.count))
            ok = run_apply(ctx, day=day, count=count)
            rc = 0 if ok else 12
            return rc

        ctx.error = "unknown_command"
        return 2
    except Exception as e:
        ctx.error = f"exception:{type(e).__name__}"
        rc = 20
        return rc
    finally:
        # Always emit SUMMARY.txt + REPORT.json for smoke/apply.
        if args.cmd in ("smoke", "apply"):
            try:
                write_summary(ctx, rc)
            except Exception:
                pass
            try:
                write_report(ctx, rc)
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
