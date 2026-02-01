#!/usr/bin/env python3
"""
PTN Autonomy Webhooks (stdlib-only).

HTTP endpoints:
- GET  /health
- POST /webhooks/email/inbound          (SendGrid Inbound Parse or generic JSON)
- POST /webhooks/email/sendgrid_events  (SendGrid Event Webhook: bounces/unsubscribes)
- POST /webhooks/stripe                 (Stripe webhook; handled in next layer)
- POST /api/leads/import                (PTN lead intake API; appends to leads_intake.jsonl)

This module stores inbound data as JSONL to keep an audit trail.
"""

from __future__ import annotations

import argparse
import email
import email.message
import email.parser
import email.policy
import hashlib
import hmac
import imaplib
import io
import json
import os
import re
import ssl
import threading
import time
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


NAME = "Φ_PTN_AUTONOMY_WEBHOOKS_V1"
VERSION = "0.1.0"

LEAD_ID_RE = re.compile(r"(lead_[a-z0-9_]{6,})", re.IGNORECASE)
LEAD_ID_FULL_RE = re.compile(r"^lead_[a-z0-9_]{6,}$", re.IGNORECASE)
EMAIL_ADDR_RE = re.compile(r"([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})", re.IGNORECASE)


def utc_stamp() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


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


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def append_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    safe_mkdir(path.parent)
    with open(path, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def ensure_runtime_config(ptn_core: Path) -> Path:
    cfg_dir = ptn_core / ".ptn_runtime" / "PTN_CONFIG"
    safe_mkdir(cfg_dir)
    cfg_path = cfg_dir / "autonomy_factory.json"
    if cfg_path.is_file():
        return cfg_path
    template = ptn_core / "PTN_ECON_AI" / "autonomy_factory.template.json"
    if template.is_file():
        cfg_path.write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        write_json(cfg_path, {"mode": "dry_run"})
    return cfg_path


def _extract_email_addr(value: str) -> str:
    m = EMAIL_ADDR_RE.search(value or "")
    return (m.group(1) if m else (value or "")).strip()


def _guess_lead_id(*, subject: str, body: str) -> str:
    m = LEAD_ID_RE.search(subject or "")
    if m:
        return m.group(1)
    m = LEAD_ID_RE.search(body or "")
    if m:
        return m.group(1)
    return ""


def _read_body(handler: BaseHTTPRequestHandler) -> bytes:
    length = int(handler.headers.get("Content-Length", "0") or "0")
    return handler.rfile.read(length) if length > 0 else b""


def _parse_json(body: bytes) -> Optional[Any]:
    try:
        return json.loads(body.decode("utf-8", errors="ignore") or "")
    except Exception:
        return None


def _parse_form(body: bytes, content_type: str) -> Dict[str, str]:
    charset = "utf-8"
    if "charset=" in content_type:
        charset = content_type.split("charset=")[-1].split(";")[0].strip() or "utf-8"
    s = body.decode(charset, errors="ignore")
    data = urllib.parse.parse_qs(s, keep_blank_values=True)
    return {k: (v[0] if isinstance(v, list) and v else "") for k, v in data.items()}


def _truncate(text: str, limit: int = 50000) -> str:
    s = text or ""
    return s if len(s) <= limit else s[:limit] + "\n...[truncated]\n"

def _b(x: Any) -> bool:
    return str(x or "").strip().lower() in ("1", "true", "yes", "y", "ok")


def _parse_tags(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    out: List[str] = []
    for p in str(value).split(","):
        t = p.strip()
        if t:
            out.append(t)
    return out


def _auth_ok(headers: Dict[str, str], bearer_token: str) -> bool:
    if not bearer_token:
        return True
    h = headers.get("authorization", "") or headers.get("Authorization", "")
    if not h:
        return False
    parts = h.split(" ", 1)
    if len(parts) != 2:
        return False
    scheme, token = parts[0].strip().lower(), parts[1].strip()
    if scheme != "bearer":
        return False
    return hmac.compare_digest(token, bearer_token)


class WebhookState:
    def __init__(self, *, ptn_core: Path, cfg: Dict[str, Any]):
        self.ptn_core = ptn_core
        self.cfg = cfg
        self.lock = threading.Lock()

        paths = cfg.get("paths", {}) or {}
        self.inbound_messages = ptn_core / str(paths.get("inbound_messages_jsonl", "PTN_LEADS/inbound_messages.jsonl"))
        self.email_events = ptn_core / str(paths.get("email_events_jsonl", "PTN_LEADS/email_events.jsonl"))
        self.orders_jsonl = ptn_core / str(paths.get("orders_jsonl", "PTN_ORDERS/orders.jsonl"))
        self.stripe_events = ptn_core / str(paths.get("stripe_events_jsonl", "PTN_ORDERS/stripe_events.jsonl"))
        self.leads_intake = ptn_core / "PTN_LEADS" / "leads_intake.jsonl"

        safe_mkdir(self.inbound_messages.parent)
        safe_mkdir(self.email_events.parent)
        safe_mkdir(self.orders_jsonl.parent)
        safe_mkdir(self.leads_intake.parent)

        auth = cfg.get("auth", {}) or {}
        env = str(auth.get("bearer_token_env", "") or "").strip()
        self.bearer_token_env = env
        self.bearer_token = str(os.environ.get(env, "") or "").strip() if env else ""


class Handler(BaseHTTPRequestHandler):
    server_version = "PTNWebhook/0.1"

    def _json(self, status: int, obj: Any) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _text(self, status: int, text: str) -> None:
        data = (text or "").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt: str, *args) -> None:
        # Silence default access logs (noise in daemon mode).
        return

    @property
    def state(self) -> WebhookState:
        # type: ignore[attr-defined]
        return self.server.state  # pyright: ignore

    def _check_auth_or_401(self) -> bool:
        headers = {k.lower(): v for k, v in self.headers.items()}
        if _auth_ok(headers, self.state.bearer_token):
            return True
        self._json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"})
        return False

    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(HTTPStatus.OK, {"ok": True, "name": NAME, "version": VERSION, "timestamp_utc": utc_iso()})
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self) -> None:
        if not self._check_auth_or_401():
            return

        if self.path == "/api/leads/import":
            self._handle_leads_import()
            return
        if self.path == "/webhooks/email/inbound":
            self._handle_email_inbound()
            return
        if self.path == "/webhooks/email/sendgrid_events":
            self._handle_sendgrid_events()
            return
        if self.path == "/webhooks/stripe":
            self._handle_stripe_webhook()
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def _handle_leads_import(self) -> None:
        raw = _read_body(self)
        ct = str(self.headers.get("Content-Type", "") or "").lower()
        if "application/json" not in ct:
            self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "unsupported_content_type", "expected": "application/json"})
            return

        data = _parse_json(raw)
        if data is None:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
            return

        leads: List[Any] = []
        if isinstance(data, list):
            leads = data
        elif isinstance(data, dict) and isinstance(data.get("leads"), list):
            leads = data.get("leads")  # type: ignore[assignment]
        elif isinstance(data, dict):
            leads = [data]
        else:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "invalid_payload", "expected": "object|list|{leads:[...]}"})
            return

        if len(leads) > 200:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "too_many_leads", "max": 200, "received": len(leads)})
            return

        appended: List[Dict[str, Any]] = []
        skipped_duplicates = 0
        errors: List[Dict[str, Any]] = []

        with self.state.lock:
            existing_ids: set[str] = set()
            try:
                if self.state.leads_intake.is_file():
                    for line in self.state.leads_intake.read_text(encoding="utf-8").splitlines():
                        s = line.strip()
                        if not s:
                            continue
                        try:
                            obj = json.loads(s)
                        except Exception:
                            continue
                        if isinstance(obj, dict):
                            lid = str(obj.get("lead_id", "") or "").strip()
                            if lid:
                                existing_ids.add(lid)
            except Exception:
                existing_ids = set()

            new_ids: set[str] = set()
            for idx, item in enumerate(leads):
                if not isinstance(item, dict):
                    errors.append({"index": idx, "error": "lead_not_object"})
                    continue
                lead_id = str(item.get("lead_id", "") or "").strip()
                if not lead_id or not LEAD_ID_FULL_RE.match(lead_id):
                    errors.append({"index": idx, "error": "invalid_lead_id", "lead_id": lead_id, "hint": "Use lead_<6+ chars>, e.g. lead_demo_abcdef"})
                    continue
                if lead_id in existing_ids or lead_id in new_ids:
                    skipped_duplicates += 1
                    continue
                new_ids.add(lead_id)

                record: Dict[str, Any] = {
                    "lead_id": lead_id,
                    "name": str(item.get("name", "") or "").strip()[:200],
                    "channel": str(item.get("channel", "") or "unknown").strip()[:40] or "unknown",
                    "contact": str(item.get("contact", "") or "").strip()[:500],
                    "offer_sku": str(item.get("offer_sku", "") or "PTN-DD-SNAPSHOT-24H").strip()[:80] or "PTN-DD-SNAPSHOT-24H",
                    "value_estimate_usd": item.get("value_estimate_usd", item.get("value_usd", 0)) or 0,
                    "tags": _parse_tags(item.get("tags", [])),
                    "notes": str(item.get("notes", "") or "").strip()[:2000],
                    "pii": _b(item.get("pii", False)),
                    "consent": _b(item.get("consent", False)),
                    "added_utc": str(item.get("added_utc", "") or "").strip() or utc_iso(),
                    "source": str(item.get("source", "") or "api_import").strip()[:120] or "api_import",
                }
                if not record["name"]:
                    record["name"] = lead_id
                appended.append(record)

            if appended:
                append_jsonl(self.state.leads_intake, appended)

        self._json(
            HTTPStatus.OK,
            {
                "ok": True,
                "received": len(leads),
                "appended": len(appended),
                "skipped_duplicates": skipped_duplicates,
                "errors": errors,
                "path": str(self.state.leads_intake),
            },
        )

    def _handle_email_inbound(self) -> None:
        raw = _read_body(self)
        ct = str(self.headers.get("Content-Type", "") or "").lower()

        payload: Dict[str, Any] = {}
        if "application/json" in ct:
            obj = _parse_json(raw)
            if isinstance(obj, dict):
                payload = obj
        elif "application/x-www-form-urlencoded" in ct:
            payload = _parse_form(raw, ct)
        else:
            # Best-effort: try parse form, then json.
            payload = _parse_form(raw, ct)
            if not payload:
                obj = _parse_json(raw)
                if isinstance(obj, dict):
                    payload = obj

        from_raw = str(payload.get("from", "") or payload.get("sender", "") or "")
        to_raw = str(payload.get("to", "") or payload.get("recipient", "") or "")
        subject = str(payload.get("subject", "") or "")
        text = str(payload.get("text", "") or payload.get("body", "") or payload.get("plain", "") or "")
        if not text and isinstance(payload.get("email"), str):
            text = str(payload.get("email", "") or "")

        from_email = _extract_email_addr(from_raw)
        to_email = _extract_email_addr(to_raw)
        lead_id = _guess_lead_id(subject=subject, body=text)

        msg_id = sha256_hex("|".join([from_email, to_email, subject.strip(), (text or "")[:4000]]))[:24]

        row = {
            "timestamp_utc": utc_iso(),
            "message_id": msg_id,
            "source": "webhook:email_inbound",
            "lead_id_guess": lead_id,
            "from": from_email,
            "to": to_email,
            "subject": subject.strip()[:500],
            "text": _truncate(text, 50000),
            "raw_keys": sorted(list(payload.keys()))[:50],
        }

        with self.state.lock:
            append_jsonl(self.state.inbound_messages, [row])

        self._json(HTTPStatus.OK, {"ok": True, "message_id": msg_id, "lead_id_guess": lead_id})

    def _handle_sendgrid_events(self) -> None:
        raw = _read_body(self)
        obj = _parse_json(raw)
        events = obj if isinstance(obj, list) else []
        rows: List[Dict[str, Any]] = []

        for e in events:
            if not isinstance(e, dict):
                continue
            # SendGrid event webhook format: https://docs.sendgrid.com/for-developers/tracking-events/event
            ev = str(e.get("event", "") or "").strip().lower()
            email_addr = str(e.get("email", "") or "").strip().lower()
            ts = str(e.get("timestamp", "") or "")
            rows.append(
                {
                    "timestamp_utc": utc_iso(),
                    "source": "webhook:sendgrid_events",
                    "event": ev,
                    "email": email_addr,
                    "sg_timestamp": ts,
                    "meta": {k: e.get(k) for k in ("reason", "status", "smtp-id", "ip", "useragent") if k in e},
                }
            )

        if rows:
            with self.state.lock:
                append_jsonl(self.state.email_events, rows)

        self._json(HTTPStatus.OK, {"ok": True, "ingested": len(rows)})

    def _handle_stripe_webhook(self) -> None:
        raw = _read_body(self)
        sig = str(self.headers.get("Stripe-Signature", "") or "")

        stripe_cfg = (self.state.cfg.get("stripe", {}) or {}) if isinstance(self.state.cfg, dict) else {}
        enabled = bool(stripe_cfg.get("enabled", False))
        secret_env = str(stripe_cfg.get("webhook_secret_env", "STRIPE_WEBHOOK_SECRET") or "STRIPE_WEBHOOK_SECRET").strip()
        secret = str(os.environ.get(secret_env, "") or "").strip()

        if not enabled:
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "stripe_disabled"})
            return
        if not secret:
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"missing_webhook_secret_env:{secret_env}"})
            return
        if not _verify_stripe_signature(raw, sig, secret, tolerance_s=600):
            self._json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "invalid_signature"})
            return

        evt = _parse_json(raw)
        if not isinstance(evt, dict):
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "invalid_json"})
            return

        with self.state.lock:
            append_jsonl(self.state.stripe_events, [{"timestamp_utc": utc_iso(), "source": "webhook:stripe", "event": evt}])
            order_update = _order_update_from_stripe_event(evt)
            if order_update:
                append_jsonl(self.state.orders_jsonl, [order_update])

        self._json(HTTPStatus.OK, {"ok": True, "event_id": str(evt.get("id", "") or ""), "order_id": (order_update or {}).get("order_id", "")})


def _verify_stripe_signature(payload: bytes, sig_header: str, secret: str, *, tolerance_s: int = 300) -> bool:
    """
    Stripe signature scheme:
    Stripe-Signature: t=timestamp,v1=signature[,v1=signature2...]
    signature = HMAC_SHA256(secret, f"{t}.{payload}")
    """
    if not sig_header or not secret:
        return False
    parts = [p.strip() for p in sig_header.split(",") if p.strip()]
    ts = ""
    sigs: List[str] = []
    for p in parts:
        if p.startswith("t="):
            ts = p.split("=", 1)[-1].strip()
        elif p.startswith("v1="):
            sigs.append(p.split("=", 1)[-1].strip())
    if not ts or not sigs:
        return False
    try:
        ts_i = int(ts)
    except Exception:
        return False
    now = int(time.time())
    if abs(now - ts_i) > int(tolerance_s):
        return False
    signed = (ts + ".").encode("utf-8") + payload
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(digest, s) for s in sigs)


def _order_update_from_stripe_event(evt: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Append-only order record derived from Stripe events.
    Uses checkout.session.* events primarily.
    """
    ev_id = str(evt.get("id", "") or "").strip()
    ev_type = str(evt.get("type", "") or "").strip()
    data = evt.get("data", {}) if isinstance(evt.get("data", {}), dict) else {}
    obj = data.get("object", {}) if isinstance(data.get("object", {}), dict) else {}

    if ev_type not in ("checkout.session.completed", "checkout.session.async_payment_succeeded", "checkout.session.expired"):
        return None

    order_id = str(obj.get("id", "") or "").strip()
    if not order_id:
        return None

    payment_status = str(obj.get("payment_status", "") or "").strip().lower()
    status = "paid" if ev_type != "checkout.session.expired" and payment_status == "paid" else "expired" if ev_type == "checkout.session.expired" else "pending"

    metadata = obj.get("metadata", {}) if isinstance(obj.get("metadata", {}), dict) else {}
    lead_id = str(metadata.get("lead_id", "") or metadata.get("ptn_lead_id", "") or obj.get("client_reference_id", "") or "").strip()
    offer_sku = str(metadata.get("offer_sku", "") or "PTN-DD-SNAPSHOT-24H").strip()
    chain = str(metadata.get("chain", "") or "").strip()
    contract = str(metadata.get("contract", "") or "").strip()
    project = str(metadata.get("project", "") or "").strip()
    project_url = str(metadata.get("project_url", "") or metadata.get("url", "") or metadata.get("website", "") or "").strip()
    client_name = str(metadata.get("client", "") or metadata.get("client_name", "") or "").strip()

    customer_email = ""
    cd = obj.get("customer_details", {}) if isinstance(obj.get("customer_details", {}), dict) else {}
    customer_email = str(cd.get("email", "") or obj.get("customer_email", "") or "").strip().lower()

    intake: Dict[str, Any] = {"chain": chain, "contract": contract, "project": project, "client": client_name}
    if project_url:
        intake["project_url"] = project_url

    return {
        "timestamp_utc": utc_iso(),
        "source": "stripe",
        "stripe_event_id": ev_id,
        "stripe_event_type": ev_type,
        "order_id": order_id,
        "status": status,
        "payment_status": payment_status,
        "amount_total": obj.get("amount_total", 0),
        "currency": str(obj.get("currency", "") or "").lower(),
        "customer_email": customer_email,
        "lead_id": lead_id,
        "offer_sku": offer_sku,
        "intake": intake,
        "raw_checkout_session_id": order_id,
    }


def serve(*, ptn_core: Path, cfg: Dict[str, Any]) -> int:
    server_cfg = cfg.get("server", {}) or {}
    host = str(server_cfg.get("host", "127.0.0.1") or "127.0.0.1").strip()
    port = int(server_cfg.get("port", 5697) or 5697)

    httpd = HTTPServer((host, port), Handler)
    httpd.state = WebhookState(ptn_core=ptn_core, cfg=cfg)  # type: ignore[attr-defined]

    print(f"[{NAME}] listening on http://{host}:{port}")
    if httpd.state.bearer_token_env:
        print(f"[{NAME}] bearer_token_env={httpd.state.bearer_token_env} present={bool(httpd.state.bearer_token)}")
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    return 0


def _extract_text_from_email(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            ctype = str(part.get_content_type() or "").lower()
            disp = str(part.get("Content-Disposition", "") or "").lower()
            if "attachment" in disp:
                continue
            if ctype == "text/plain":
                try:
                    payload = part.get_payload(decode=True) or b""
                    return payload.decode(part.get_content_charset() or "utf-8", errors="ignore")
                except Exception:
                    continue
        return ""
    try:
        payload = msg.get_payload(decode=True) or b""
        return payload.decode(msg.get_content_charset() or "utf-8", errors="ignore")
    except Exception:
        return ""


def imap_pull(*, ptn_core: Path, cfg: Dict[str, Any]) -> int:
    inbound_cfg = cfg.get("inbound_imap", {}) or {}
    host = str(inbound_cfg.get("host", "") or "").strip()
    port = int(inbound_cfg.get("port", 993) or 993)
    username = str(inbound_cfg.get("username", "") or "").strip()
    pw_env = str(inbound_cfg.get("password_env", "") or "").strip()
    password = str(os.environ.get(pw_env, "") or "").strip() if pw_env else ""
    mailbox = str(inbound_cfg.get("mailbox", "INBOX") or "INBOX").strip()
    search = str(inbound_cfg.get("search", "UNSEEN") or "UNSEEN").strip()
    use_ssl = bool(inbound_cfg.get("use_ssl", True))

    if not host or not username or not password:
        print("[imap_pull] missing host/username/password (set inbound_imap in config)")
        return 2

    paths = cfg.get("paths", {}) or {}
    inbound_path = ptn_core / str(paths.get("inbound_messages_jsonl", "PTN_LEADS/inbound_messages.jsonl"))
    safe_mkdir(inbound_path.parent)

    ctx = ssl.create_default_context()
    if use_ssl:
        client: imaplib.IMAP4 = imaplib.IMAP4_SSL(host=host, port=port, ssl_context=ctx)
    else:
        client = imaplib.IMAP4(host=host, port=port)
    client.login(username, password)
    client.select(mailbox)
    typ, data = client.search(None, search)
    if typ != "OK":
        print("[imap_pull] search failed")
        return 3
    ids = (data[0] or b"").split()
    rows: List[Dict[str, Any]] = []

    for msg_id in ids[:200]:
        typ, msg_data = client.fetch(msg_id, "(RFC822)")
        if typ != "OK" or not msg_data:
            continue
        raw = msg_data[0][1] if isinstance(msg_data[0], tuple) else b""
        msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(raw)  # type: ignore[attr-defined]
        subject = str(msg.get("Subject", "") or "")
        from_email = _extract_email_addr(str(msg.get("From", "") or ""))
        to_email = _extract_email_addr(str(msg.get("To", "") or ""))
        text = _extract_text_from_email(msg)
        lead_id = _guess_lead_id(subject=subject, body=text)
        body_sig = (text or "")[:4000]
        mid = sha256_hex("|".join([from_email, to_email, subject.strip(), body_sig]))[:24]
        rows.append(
            {
                "timestamp_utc": utc_iso(),
                "message_id": mid,
                "source": "imap_pull",
                "lead_id_guess": lead_id,
                "from": from_email,
                "to": to_email,
                "subject": subject.strip()[:500],
                "text": _truncate(text, 50000),
            }
        )
        # Mark seen
        client.store(msg_id, "+FLAGS", "\\Seen")

    client.logout()

    if rows:
        append_jsonl(inbound_path, rows)
    print(f"[imap_pull] ingested={len(rows)} -> {inbound_path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="ptn_autonomy_webhooks.py")
    ap.add_argument("--ptn-core", default="", help="Path to PTN_CORE (optional)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("serve", help="Run HTTP server for inbound webhooks.")
    sub.add_parser("imap_pull", help="Pull unread emails via IMAP and write inbound_messages.jsonl.")
    args = ap.parse_args()

    ptn_core = detect_ptn_core(args.ptn_core)
    cfg_path = ensure_runtime_config(ptn_core)
    cfg = load_json(cfg_path) if cfg_path.is_file() else {"mode": "dry_run"}

    if args.cmd == "serve":
        return serve(ptn_core=ptn_core, cfg=cfg)
    if args.cmd == "imap_pull":
        return imap_pull(ptn_core=ptn_core, cfg=cfg)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
