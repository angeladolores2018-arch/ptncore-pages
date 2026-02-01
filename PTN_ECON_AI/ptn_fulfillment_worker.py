#!/usr/bin/env python3
"""
PTN Fulfillment Worker (stdlib-only).

Watches Stripe-derived orders (append-only orders.jsonl) and performs:
- intake validation
- paid -> delivery forge run
- email delivery (attachments)
- order state updates (append-only)

Defaults to DRY RUN unless config mode is "send".
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ptn_email import EmailAttachment, send_email_sendgrid, send_email_smtp


NAME = "Φ_PTN_FULFILLMENT_WORKER_V1"
VERSION = "0.1.0"

ONCHAIN_OFFER_SKU = "PTN-DD-SNAPSHOT-24H"
OPS_OFFER_SKU = "PTN-AUTO-BLUEPRINT-24H"


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def utc_stamp() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def utc_day() -> str:
    return time.strftime("%Y%m%d", time.gmtime())


def detect_ptn_core(ptn_core_arg: str) -> Path:
    if ptn_core_arg:
        return Path(ptn_core_arg).expanduser().resolve()
    env_root = str(os.environ.get("PTN_ROOT", "") or "").strip()
    if env_root:
        r = Path(env_root).expanduser().resolve()
        if (r / "PTN_CORE").is_dir():
            return (r / "PTN_CORE").resolve()
    return Path(__file__).resolve().parents[1]


def safe_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def append_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    safe_mkdir(path.parent)
    with open(path, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _read_jsonl(path: Path, limit: int = 20000) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    out: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except Exception:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _load_lead_list(ptn_core: Path) -> Dict[str, Dict[str, Any]]:
    lead_list_path = ptn_core / "PTN_LEADS" / "LeadList.json"
    if not lead_list_path.is_file():
        return {}
    try:
        obj = load_json(lead_list_path)
    except Exception:
        return {}
    leads = obj.get("leads") if isinstance(obj, dict) else None
    if not isinstance(leads, list):
        return {}
    by_id: Dict[str, Dict[str, Any]] = {}
    for l in leads:
        if isinstance(l, dict) and l.get("lead_id"):
            by_id[str(l.get("lead_id"))] = l
    return by_id


def _append_lead_won(ptn_core: Path, *, lead: Dict[str, Any], value_usd: float, notes: str) -> None:
    day = utc_day()
    path = ptn_core / "PTN_LEADS" / f"leads_{day}.jsonl"
    row = {
        "timestamp_utc": utc_iso(),
        "lead_id": str(lead.get("lead_id", "") or ""),
        "action": "mark_won",
        "status": "paid",
        "stage": "paid",
        "name": str(lead.get("name", "") or ""),
        "channel": str(lead.get("channel", "") or ""),
        "contact": str(lead.get("contact", "") or ""),
        "offer_sku": str(lead.get("offer_sku", "") or ONCHAIN_OFFER_SKU),
        "value_estimate_usd": float(round(max(0.0, value_usd), 2)),
        "pii": bool(lead.get("pii", False)),
        "consent": bool(lead.get("consent", False)),
        "tags": list(lead.get("tags", [])) if isinstance(lead.get("tags", []), list) else [],
        "notes": notes,
    }
    append_jsonl(path, [row])


def _send_email(cfg: Dict[str, Any], *, to_email: str, subject: str, body: str, headers: Dict[str, str], attachments: List[EmailAttachment]) -> Tuple[bool, str]:
    email_cfg = cfg.get("email", {}) or {}
    provider = str(email_cfg.get("provider", "sendgrid") or "sendgrid").strip().lower()
    from_email = str(email_cfg.get("from_email", "") or "").strip()
    from_name = str(email_cfg.get("from_name", "PTN Mercury") or "PTN Mercury").strip()
    reply_to = str(email_cfg.get("reply_to", "") or "").strip()

    if provider == "sendgrid":
        sg = email_cfg.get("sendgrid", {}) or {}
        env = str(sg.get("api_key_env", "SENDGRID_API_KEY") or "SENDGRID_API_KEY").strip()
        api_key = str(os.environ.get(env, "") or "").strip()
        return send_email_sendgrid(
            api_key=api_key,
            from_email=from_email,
            from_name=from_name,
            reply_to=reply_to,
            to_email=to_email,
            subject=subject,
            body_text=body,
            headers=headers,
            attachments=attachments,
        )

    if provider == "smtp":
        smtp_cfg = email_cfg.get("smtp", {}) or {}
        pw_env = str(smtp_cfg.get("password_env", "SMTP_PASSWORD") or "SMTP_PASSWORD").strip()
        password = str(os.environ.get(pw_env, "") or "")
        return send_email_smtp(
            host=str(smtp_cfg.get("host", "") or ""),
            port=int(smtp_cfg.get("port", 587) or 587),
            username=str(smtp_cfg.get("username", "") or ""),
            password=password,
            use_starttls=bool(smtp_cfg.get("use_starttls", True)),
            from_email=from_email,
            from_name=from_name,
            reply_to=reply_to,
            to_email=to_email,
            subject=subject,
            body_text=body,
            headers=headers,
            attachments=attachments,
        )

    return False, "invalid_provider"


def _latest_dir_with_prefix(parent: Path, prefix: str) -> Optional[Path]:
    if not parent.is_dir():
        return None
    matches = [p for p in parent.iterdir() if p.is_dir() and p.name.startswith(prefix)]
    if not matches:
        return None
    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0]


def _run_delivery_forge(
    ptn_core: Path,
    *,
    chain: str,
    contract: str,
    project: str,
    client: str,
    lead_id: str,
    deliverable_id: str,
    offer_sku: str = "",
    project_url: str = "",
) -> Tuple[bool, Dict[str, Any]]:
    script = ptn_core / "Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh"
    if not script.is_file():
        return False, {"error": "missing_delivery_forge_script", "script": str(script)}

    base_stamp = f"ORDER_{deliverable_id}"
    env = dict(os.environ)
    env["PTN_ROOT"] = str(ptn_core.parent)
    env["PTN_SPRINT_STAMP"] = base_stamp

    cmd = [
        "bash",
        str(script),
        "apply",
        "--chain",
        chain,
        "--contract",
        contract,
        "--project",
        project,
        "--client",
        client,
        "--lead_id",
        lead_id,
        "--deliverable_id",
        deliverable_id,
    ]
    if offer_sku:
        cmd.extend(["--offer_sku", offer_sku])
    if project_url:
        cmd.extend(["--project_url", project_url])
    proc = subprocess.run(cmd, cwd=str(ptn_core), env=env, capture_output=True, text=True)
    out = {"rc": proc.returncode, "stdout": proc.stdout[-4000:], "stderr": proc.stderr[-4000:]}
    if proc.returncode != 0:
        return False, out

    econ_reports = ptn_core / ".ptn_runtime" / "PTN_REPORTS" / "ECON_AI"
    run_dir = _latest_dir_with_prefix(econ_reports, base_stamp)
    if not run_dir:
        return False, {"error": "delivery_run_dir_not_found", "prefix": base_stamp, "econ_reports": str(econ_reports)}
    report_path = run_dir / "REPORT.json"
    if not report_path.is_file():
        return False, {"error": "delivery_report_json_missing", "run_dir": str(run_dir)}
    try:
        rep = load_json(report_path)
    except Exception:
        rep = {}
    return True, {"run_dir": str(run_dir), "report_json": str(report_path), "report": rep}


def run_worker(ptn_core: Path, cfg: Dict[str, Any], *, limit: int) -> Dict[str, Any]:
    mode = str(cfg.get("mode", "dry_run") or "dry_run").strip()
    paths = cfg.get("paths", {}) or {}
    orders_path = ptn_core / str(paths.get("orders_jsonl", "PTN_ORDERS/orders.jsonl"))
    safe_mkdir(orders_path.parent)

    orders = _read_jsonl(orders_path, 50000)
    last_by_id: Dict[str, Dict[str, Any]] = {}
    for o in orders:
        oid = str(o.get("order_id", "") or "").strip()
        if oid:
            last_by_id[oid] = o

    lead_by_id = _load_lead_list(ptn_core)
    intake_url = str((cfg.get("links", {}) or {}).get("intake_form_url", "") or "").strip()

    processed = 0
    delivered = 0
    needs_intake = 0
    emailed = 0
    failed = 0

    for oid, order in list(last_by_id.items())[: max(0, int(limit or 25))]:
        status = str(order.get("status", "") or "").strip().lower()
        if status not in ("paid", "pending"):
            continue
        if status != "paid":
            continue

        processed += 1

        customer_email = str(order.get("customer_email", "") or "").strip().lower()
        lead_id = str(order.get("lead_id", "") or "").strip()
        offer_sku = str(order.get("offer_sku", "") or ONCHAIN_OFFER_SKU).strip() or ONCHAIN_OFFER_SKU
        is_ops = offer_sku == OPS_OFFER_SKU

        intake = order.get("intake", {}) if isinstance(order.get("intake", {}), dict) else {}
        chain = str(intake.get("chain", "") or "").strip().lower()
        contract = str(intake.get("contract", "") or "").strip()
        project = str(intake.get("project", "") or "").strip() or "PTN Delivery"
        client = str(intake.get("client", "") or "").strip() or (lead_id or "Client")
        project_url = str(intake.get("project_url", "") or intake.get("url", "") or intake.get("website", "") or "").strip()

        if is_ops:
            chain = chain or "ops"
            contract = contract or "TBD"
            project = project or "Ops Blueprint"

        if is_ops and not project_url:
            needs_intake += 1
            update = {
                "timestamp_utc": utc_iso(),
                "source": "fulfillment_worker",
                "order_id": oid,
                "status": "needs_intake",
                "lead_id": lead_id,
                "offer_sku": offer_sku,
                "customer_email": customer_email,
                "note": "missing_project_url",
            }
            append_jsonl(orders_path, [update])
            if mode == "send" and customer_email:
                body = "Thanks — I’m ready to start. Please reply with your website URL + primary goal.\n"
                if intake_url:
                    body = f"Thanks — I’m ready to start. Please share your website URL + goal here:\n\n{intake_url}\n"
                ok, res = _send_email(
                    cfg,
                    to_email=customer_email,
                    subject=f"PTN Intake Needed [{oid}]",
                    body=body,
                    headers={"X-PTN-Order-ID": oid, "X-PTN-Lead-ID": lead_id} if lead_id else {"X-PTN-Order-ID": oid},
                    attachments=[],
                )
                emailed += 1 if ok else 0
                if not ok:
                    failed += 1
            continue

        if (not is_ops) and (not chain or not contract):
            needs_intake += 1
            update = {
                "timestamp_utc": utc_iso(),
                "source": "fulfillment_worker",
                "order_id": oid,
                "status": "needs_intake",
                "lead_id": lead_id,
                "offer_sku": offer_sku,
                "customer_email": customer_email,
                "note": "missing_chain_or_contract",
            }
            append_jsonl(orders_path, [update])
            if mode == "send" and customer_email and intake_url:
                ok, res = _send_email(
                    cfg,
                    to_email=customer_email,
                    subject=f"PTN Intake Needed [{oid}]",
                    body=f"Thanks — I’m ready to start. Please share chain + contract here:\n\n{intake_url}\n",
                    headers={"X-PTN-Order-ID": oid, "X-PTN-Lead-ID": lead_id} if lead_id else {"X-PTN-Order-ID": oid},
                    attachments=[],
                )
                emailed += 1 if ok else 0
                if not ok:
                    failed += 1
            continue

        if mode != "send":
            update = {
                "timestamp_utc": utc_iso(),
                "source": "fulfillment_worker",
                "order_id": oid,
                "status": "delivery_dry_run",
                "lead_id": lead_id,
                "offer_sku": offer_sku,
                "customer_email": customer_email,
                "intake": {"chain": chain, "contract": contract, "project": project, "client": client, "project_url": project_url},
            }
            append_jsonl(orders_path, [update])
            continue

        ok_run, run_info = _run_delivery_forge(
            ptn_core,
            chain=chain,
            contract=contract,
            project=project,
            client=client,
            lead_id=lead_id,
            deliverable_id=oid,
            offer_sku=offer_sku,
            project_url=project_url,
        )
        if not ok_run:
            failed += 1
            append_jsonl(
                orders_path,
                [
                    {
                        "timestamp_utc": utc_iso(),
                        "source": "fulfillment_worker",
                        "order_id": oid,
                        "status": "delivery_failed",
                        "lead_id": lead_id,
                        "offer_sku": offer_sku,
                        "customer_email": customer_email,
                        "error": run_info,
                    }
                ],
            )
            continue

        rep = run_info.get("report", {}) if isinstance(run_info.get("report", {}), dict) else {}
        outputs = ((rep.get("apply", {}) or {}).get("outputs", {}) or {}) if isinstance(rep.get("apply", {}), dict) else {}
        delivery_json = str(outputs.get("delivery_report_json", "") or "")
        delivery_md = str(outputs.get("delivery_report_md", "") or "")

        attachments: List[EmailAttachment] = []
        if delivery_json and Path(delivery_json).is_file():
            attachments.append(EmailAttachment(filename="DeliveryReport.json", content_bytes=Path(delivery_json).read_bytes(), mime_type="application/json"))
        if delivery_md and Path(delivery_md).is_file():
            attachments.append(EmailAttachment(filename="DeliveryReport.md", content_bytes=Path(delivery_md).read_bytes(), mime_type="text/markdown"))

        ok_mail = False
        res_mail = "no_customer_email"
        if customer_email:
            ok_mail, res_mail = _send_email(
                cfg,
                to_email=customer_email,
                subject=f"Your PTN Delivery [{oid}]",
                body="Attached are your delivery artifacts (JSON + MD). Thank you.\n",
                headers={"X-PTN-Order-ID": oid, "X-PTN-Lead-ID": lead_id} if lead_id else {"X-PTN-Order-ID": oid},
                attachments=attachments,
            )
            emailed += 1 if ok_mail else 0

        append_jsonl(
            orders_path,
            [
                {
                    "timestamp_utc": utc_iso(),
                    "source": "fulfillment_worker",
                    "order_id": oid,
                    "status": "delivered" if ok_mail else "delivered_unemailed",
                    "lead_id": lead_id,
                    "offer_sku": offer_sku,
                    "customer_email": customer_email,
                    "delivery": {
                        "run_dir": str(run_info.get("run_dir", "")),
                        "delivery_report_json": delivery_json,
                        "delivery_report_md": delivery_md,
                        "email_result": res_mail,
                    },
                }
            ],
        )

        delivered += 1

        if lead_id and lead_id in lead_by_id:
            value_usd = 0.0
            try:
                amt = float(order.get("amount_total", 0) or 0)
                value_usd = amt / 100.0
            except Exception:
                value_usd = 0.0
            _append_lead_won(ptn_core, lead=lead_by_id[lead_id], value_usd=value_usd, notes=f"stripe:{oid}")

    return {
        "timestamp_utc": utc_iso(),
        "mode": mode,
        "orders_path": str(orders_path),
        "processed_paid": processed,
        "delivered": delivered,
        "needs_intake": needs_intake,
        "emails_sent": emailed,
        "failed": failed,
    }


def main() -> int:
    ap = argparse.ArgumentParser(prog="ptn_fulfillment_worker.py")
    ap.add_argument("--ptn-core", default="", help="Path to PTN_CORE")
    ap.add_argument("--limit", type=int, default=10, help="Max paid orders per run")
    args = ap.parse_args()

    ptn_core = detect_ptn_core(args.ptn_core)
    cfg_path = ptn_core / ".ptn_runtime" / "PTN_CONFIG" / "autonomy_factory.json"
    if not cfg_path.is_file():
        print(f"[{NAME}] missing config: {cfg_path}")
        return 2
    cfg = load_json(cfg_path)

    report = run_worker(ptn_core, cfg, limit=args.limit)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
