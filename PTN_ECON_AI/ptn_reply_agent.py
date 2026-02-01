#!/usr/bin/env python3
"""
PTN Reply Agent (stdlib-only).

Reads inbound messages (JSONL) and produces / sends replies.
Defaults to DRY RUN.

Design goals:
- Low operator load (smart delegation)
- Clear audit trail (append-only JSONL logs)
- Basic compliance controls (suppression list, unsubscribe detection)

Supported channel in v1: email.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ptn_email import EmailAttachment, send_email_sendgrid, send_email_smtp


NAME = "Φ_PTN_REPLY_AGENT_V1"
VERSION = "0.1.0"

ONCHAIN_OFFER_SKU = "PTN-DD-SNAPSHOT-24H"
OPS_OFFER_SKU = "PTN-AUTO-BLUEPRINT-24H"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LEAD_ID_RE = re.compile(r"(lead_[a-z0-9_]{6,})", re.IGNORECASE)
ETH_ADDR_RE = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
URL_RE = re.compile(r"(https?://[^\s<>]+)", re.IGNORECASE)
DOMAIN_RE = re.compile(r"\b([a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,}\b", re.IGNORECASE)


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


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


def append_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    safe_mkdir(path.parent)
    with open(path, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def is_email(s: str) -> bool:
    return bool(EMAIL_RE.match((s or "").strip()))


def _read_jsonl(path: Path, limit: int = 2000) -> List[Dict[str, Any]]:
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


def _load_suppression_list(path: Path) -> List[str]:
    if not path.is_file():
        return []
    out: List[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s.lower())
    return out


def _append_suppression(path: Path, values: List[str]) -> None:
    safe_mkdir(path.parent)
    existing = set(_load_suppression_list(path))
    new = []
    for v in values:
        s = (v or "").strip().lower()
        if not s or s in existing:
            continue
        existing.add(s)
        new.append(s)
    if not new:
        return
    with open(path, "a", encoding="utf-8") as f:
        for s in new:
            f.write(s + "\n")


def _guess_lead_id(msg: Dict[str, Any]) -> str:
    lid = str(msg.get("lead_id_guess", "") or "").strip()
    if lid:
        return lid
    subj = str(msg.get("subject", "") or "")
    text = str(msg.get("text", "") or "")
    m = LEAD_ID_RE.search(subj)
    if m:
        return m.group(1)
    m = LEAD_ID_RE.search(text)
    if m:
        return m.group(1)
    return ""


def _unsub_requested(text: str) -> bool:
    t = (text or "").lower()
    keywords = [
        "unsubscribe",
        "opt out",
        "opt-out",
        "stop emailing",
        "stop email",
        "remove me",
        "do not contact",
        "spam",
        "kaldır",
        "iptal",
        "çık",
        "çıkmak istiyorum",
        "iletişim istemiyorum",
    ]
    return any(k in t for k in keywords)


def _intent(text: str) -> str:
    t = (text or "").lower()
    if _unsub_requested(t):
        return "unsubscribe"
    if any(k in t for k in ["price", "pricing", "cost", "rate", "fee", "fiyat", "ücret", "ne kadar"]):
        return "pricing"
    if any(k in t for k in ["call", "meeting", "calendar", "zoom", "meet", "toplantı", "görüş"]):
        return "meeting"
    if ETH_ADDR_RE.search(t):
        return "intake_contract"
    if any(k in t for k in ["yes", "interested", "sure", "sounds good", "ok", "evet", "olur", "ilgileniyorum"]):
        return "interested"
    return "other"


def _extract_chain(text: str) -> str:
    t = (text or "").lower()
    for chain in ["base", "ethereum", "eth", "polygon", "arbitrum", "optimism", "bnb", "avalanche"]:
        if chain in t:
            return "ethereum" if chain == "eth" else chain
    return ""


def _extract_project_url(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return ""
    m = URL_RE.search(t)
    if m:
        return m.group(1).strip().rstrip(").,;")[:300]
    m = DOMAIN_RE.search(t)
    if m:
        dom = (m.group(0) or "").strip().rstrip(").,;")
        if "@" in dom:
            return ""
        if not dom.lower().startswith(("http://", "https://")):
            dom = "https://" + dom
        return dom[:300]
    return ""


def _infer_offer_sku(text: str, lead: Optional[Dict[str, Any]]) -> str:
    if isinstance(lead, dict):
        sku = str(lead.get("offer_sku", "") or "").strip()
        if sku:
            return sku
        tags = lead.get("tags", []) if isinstance(lead.get("tags", []), list) else []
        tagset = {str(t or "").strip().lower() for t in tags if str(t or "").strip()}
        if tagset.intersection({"automation", "seo", "web", "website", "chatbot", "gpt", "ops"}):
            return OPS_OFFER_SKU
        if tagset.intersection({"onchain", "token", "protocol", "treasury"}):
            return ONCHAIN_OFFER_SKU

    t = (text or "").lower()
    onchain_hits = [
        "etherscan",
        "bscscan",
        "arbiscan",
        "basescan",
        "solidity",
        "tokenomics",
        "onchain",
        "on-chain",
        "defi",
        "liquidity",
        "treasury",
        "token",
        "contract",
        "dune",
        "nansen",
        "wallet",
    ]
    if ETH_ADDR_RE.search(t) or any(k in t for k in onchain_hits):
        return ONCHAIN_OFFER_SKU

    ops_hits = [
        "seo",
        "wordpress",
        "shopify",
        "zapier",
        "n8n",
        "make.com",
        "automation",
        "workflow",
        "webhook",
        "website",
        "landing",
        "crm",
        "chatbot",
        "gpt",
    ]
    if any(k in t for k in ops_hits):
        return OPS_OFFER_SKU

    return ONCHAIN_OFFER_SKU


def _stripe_link_for_offer(cfg: Dict[str, Any], offer_sku: str) -> str:
    links = (cfg.get("stripe", {}) or {}).get("payment_link_by_offer_sku", {}) or {}
    if not isinstance(links, dict):
        return ""
    s = str(links.get(offer_sku, "") or "").strip()
    if s:
        return s
    return str(links.get(ONCHAIN_OFFER_SKU, "") or "").strip()


def _proposal_md_for_offer(offer_sku: str) -> str:
    if offer_sku == OPS_OFFER_SKU:
        return (
            "# PTN Mercury — Proposal (Short)\n\n"
            "- Deliverable: Ops/Automation + SEO Blueprint (24h)\n"
            "- Output: Blueprint MD + JSON plan + prioritized backlog\n"
            "- Inputs: website URL, primary goal, stack (WP/Shopify/React), target region\n"
            "- Guardrails: no credentials, no access required\n"
        )
    return (
        "# PTN Mercury — Proposal (Short)\n\n"
        "- Deliverable: Evidence-first on-chain snapshot (24h)\n"
        "- Output: JSON + readable MD summary + public evidence links\n"
        "- Guardrails: no advice, no keys, no fund transfers\n"
    )


def _render_unsub_line(cfg: Dict[str, Any]) -> str:
    comp = cfg.get("compliance", {}) or {}
    if not bool(comp.get("include_unsubscribe", True)):
        return ""
    mailto = str(comp.get("unsubscribe_mailto", "") or "").strip()
    if not mailto:
        return ""
    return f"Unsubscribe: mailto:{mailto} (include your lead_id or email)."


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


def _openai_chat(cfg: Dict[str, Any], *, prompt: str) -> Optional[Dict[str, Any]]:
    llm = cfg.get("llm", {}) or {}
    if not bool(llm.get("enabled", False)):
        return None
    if str(llm.get("provider", "") or "").strip().lower() != "openai":
        return None

    openai_cfg = llm.get("openai", {}) or {}
    env = str(openai_cfg.get("api_key_env", "OPENAI_API_KEY") or "OPENAI_API_KEY")
    api_key = str(os.environ.get(env, "") or "").strip()
    if not api_key:
        return None
    base_url = str(openai_cfg.get("base_url", "https://api.openai.com/v1") or "https://api.openai.com/v1").rstrip("/")
    model = str(openai_cfg.get("model", "gpt-4o-mini") or "gpt-4o-mini")

    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You are an ops-focused sales assistant. Output JSON only. No trading advice. No private keys. No fund transfers. Be concise and professional.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 500,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=data,
        method="POST",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raw = e.read() if hasattr(e, "read") else b""
        return {"error": f"openai_http_error:{getattr(e,'code',0)}", "raw": raw[:200].decode("utf-8", errors="ignore")}
    except Exception as e:
        return {"error": f"openai_error:{type(e).__name__}:{e}"}

    try:
        obj = json.loads(raw.decode("utf-8", errors="ignore") or "{}")
    except Exception:
        return {"error": "openai_parse_error"}
    # Extract assistant content
    try:
        content = obj["choices"][0]["message"]["content"]
    except Exception:
        return {"error": "openai_bad_response"}
    try:
        return json.loads(str(content))
    except Exception:
        return {"error": "openai_non_json_content", "content": str(content)[:500]}


def _load_lead_list(ptn_core: Path) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
    lead_list_path = ptn_core / "PTN_LEADS" / "LeadList.json"
    by_id: Dict[str, Dict[str, Any]] = {}
    by_email: Dict[str, str] = {}
    if not lead_list_path.is_file():
        return by_id, by_email
    try:
        obj = load_json(lead_list_path)
    except Exception:
        return by_id, by_email
    leads = obj.get("leads") if isinstance(obj, dict) else None
    if not isinstance(leads, list):
        return by_id, by_email
    for l in leads:
        if not isinstance(l, dict):
            continue
        lid = str(l.get("lead_id", "") or "").strip()
        if not lid:
            continue
        by_id[lid] = l
        contact = str(l.get("contact", "") or "").strip().lower()
        if is_email(contact):
            by_email[contact] = lid
    return by_id, by_email


def _append_lead_event(ptn_core: Path, *, lead: Dict[str, Any], action: str, notes: str) -> None:
    day = utc_day()
    path = ptn_core / "PTN_LEADS" / f"leads_{day}.jsonl"
    row = {
        "timestamp_utc": utc_iso(),
        "lead_id": str(lead.get("lead_id", "") or ""),
        "action": action,
        "status": "replied" if action == "mark_reply" else "new",
        "stage": "reply_received" if action == "mark_reply" else "captured",
        "name": str(lead.get("name", "") or ""),
        "channel": str(lead.get("channel", "") or ""),
        "contact": str(lead.get("contact", "") or ""),
        "offer_sku": str(lead.get("offer_sku", "") or "PTN-DD-SNAPSHOT-24H"),
        "value_estimate_usd": float(lead.get("value_estimate_usd", 0) or 0),
        "pii": bool(lead.get("pii", False)),
        "consent": bool(lead.get("consent", False)),
        "tags": list(lead.get("tags", [])) if isinstance(lead.get("tags", []), list) else [],
        "notes": notes,
    }
    append_jsonl(path, [row])


def process_inbox(ptn_core: Path, cfg: Dict[str, Any], *, limit: int) -> Dict[str, Any]:
    paths = cfg.get("paths", {}) or {}
    inbound_path = ptn_core / str(paths.get("inbound_messages_jsonl", "PTN_LEADS/inbound_messages.jsonl"))
    actions_path = ptn_core / "PTN_LEADS" / "reply_actions.jsonl"
    suppression_path = ptn_core / str(paths.get("suppression_list", "PTN_LEADS/suppression_list.txt"))
    safe_mkdir(actions_path.parent)

    mode = str(cfg.get("mode", "dry_run") or "dry_run").strip()
    email_cfg = cfg.get("email", {}) or {}
    email_enabled = bool(email_cfg.get("enabled", False))

    processed_ids = {str(a.get("message_id", "") or "") for a in _read_jsonl(actions_path, 5000)}
    suppressed = _load_suppression_list(suppression_path)

    lead_by_id, lead_by_email = _load_lead_list(ptn_core)

    msgs = _read_jsonl(inbound_path, 5000)
    pending = [m for m in msgs if str(m.get("message_id", "") or "") and str(m.get("message_id", "") or "") not in processed_ids]
    pending = pending[: max(0, int(limit or 50))]

    sent = 0
    drafted = 0
    skipped = 0
    suppressed_added = 0
    errors = 0

    for msg in pending:
        msg_id = str(msg.get("message_id", "") or "").strip()
        from_email = str(msg.get("from", "") or "").strip().lower()
        subject = str(msg.get("subject", "") or "")
        text = str(msg.get("text", "") or "")

        lead_id = _guess_lead_id(msg)
        if not lead_id and is_email(from_email):
            lead_id = lead_by_email.get(from_email, "")

        lead = lead_by_id.get(lead_id) if lead_id else None

        if (from_email and from_email in suppressed) or (lead_id and lead_id.lower() in suppressed):
            append_jsonl(actions_path, [{"timestamp_utc": utc_iso(), "message_id": msg_id, "action": "skip_suppressed", "lead_id": lead_id, "from": from_email}])
            skipped += 1
            continue

        intent = _intent(text)
        offer_sku = _infer_offer_sku(text, lead)
        project_url = _extract_project_url(text) if offer_sku == OPS_OFFER_SKU else ""
        unsub_line = _render_unsub_line(cfg)

        if intent == "unsubscribe":
            _append_suppression(suppression_path, [from_email, lead_id] if lead_id else [from_email])
            suppressed_added += 1
            append_jsonl(
                actions_path,
                [{"timestamp_utc": utc_iso(), "message_id": msg_id, "action": "unsubscribe", "lead_id": lead_id, "from": from_email}],
            )
            continue

        calendar_url = str((cfg.get("links", {}) or {}).get("calendar_url", "") or "").strip()
        pricing_url = str((cfg.get("links", {}) or {}).get("pricing_url", "") or "").strip()
        sample_url = str((cfg.get("links", {}) or {}).get("sample_url", "") or "").strip()
        intake_url = str((cfg.get("links", {}) or {}).get("intake_form_url", "") or "").strip()
        stripe_link = _stripe_link_for_offer(cfg, offer_sku)

        chain = _extract_chain(text)
        contract = ETH_ADDR_RE.search(text)
        contract_addr = contract.group(0) if contract else ""

        base_reply = ""
        if intent == "pricing" and offer_sku == OPS_OFFER_SKU:
            base_reply = (
                "Thanks — happy to share pricing.\n\n"
                + (f"Pricing: {pricing_url}\n" if pricing_url else "")
                + (f"Pay link: {stripe_link}\n" if stripe_link else "")
                + (f"Sample: {sample_url}\n" if sample_url else "")
                + "\nIf you share your website URL + primary goal, I’ll confirm scope and start.\n"
            )
            if project_url:
                base_reply += f"\nNoted URL: {project_url}\n"
        elif intent == "pricing":
            base_reply = (
                "Thanks — happy to share pricing.\n\n"
                + (f"Pricing: {pricing_url}\n" if pricing_url else "")
                + (f"Pay link: {stripe_link}\n" if stripe_link else "")
                + (f"Sample: {sample_url}\n" if sample_url else "")
                + ("\nIf you send chain + contract, I can confirm scope and start immediately.\n")
            )
        elif intent == "meeting":
            base_reply = "Great — here’s my calendar link:\n\n" + (f"{calendar_url}\n" if calendar_url else "") + "\n"
        elif intent == "intake_contract" and offer_sku == OPS_OFFER_SKU:
            base_reply = "Thanks — quick check: is this on-chain due diligence (contract) or an ops/automation blueprint (website)?\n"
            base_reply += "\nIf ops: share your website URL + goal.\nIf on-chain: share the chain name.\n"
            if intake_url:
                base_reply += f"\nIntake form: {intake_url}\n"
            if calendar_url:
                base_reply += f"\nCalendar: {calendar_url}\n"
            if stripe_link:
                base_reply += f"\nPay link: {stripe_link}\n"
        elif intent == "intake_contract":
            base_reply = "Perfect — I have the contract. If you can confirm the chain + any known wallets (treasury/team), I’ll start.\n"
            if intake_url:
                base_reply += f"\nIntake form: {intake_url}\n"
            if stripe_link:
                base_reply += f"\nPay link: {stripe_link}\n"
        elif intent == "interested" and offer_sku == OPS_OFFER_SKU:
            base_reply = "Nice — quick next step: share your website URL + primary goal (and stack if relevant), or book a 15‑min scope call.\n"
            if project_url:
                base_reply += f"\nNoted URL: {project_url}\n"
            if intake_url:
                base_reply += f"\nIntake form: {intake_url}\n"
            if calendar_url:
                base_reply += f"\nCalendar: {calendar_url}\n"
        elif intent == "interested":
            base_reply = "Nice — quick next step: share chain + contract (and optionally 2–5 known wallets) or book a 15‑min scope call.\n"
            if intake_url:
                base_reply += f"\nIntake form: {intake_url}\n"
            if calendar_url:
                base_reply += f"\nCalendar: {calendar_url}\n"
        elif offer_sku == OPS_OFFER_SKU:
            base_reply = "Thanks for the reply — what’s your website URL + primary goal? If you want, tell me your stack (WP/Shopify/React) and target region.\n"
            if project_url:
                base_reply += f"\nNoted URL: {project_url}\n"
            if intake_url:
                base_reply += f"\nIntake form: {intake_url}\n"
            if calendar_url:
                base_reply += f"\nCalendar: {calendar_url}\n"
        else:
            base_reply = "Thanks for the reply — is this for on-chain due diligence or an ops/automation blueprint?\n"
            base_reply += "\n- On-chain: share chain + contract\n- Ops: share website URL + goal\n"
            if intake_url:
                base_reply += f"\nIntake form: {intake_url}\n"
            if calendar_url:
                base_reply += f"\nCalendar: {calendar_url}\n"

        base_reply = base_reply.strip() + ("\n\n" + unsub_line if unsub_line else "") + "\n"

        # Optional LLM polish
        llm_payload = _openai_chat(
            cfg,
            prompt=(
                "Draft a short email reply.\n\n"
                f"INBOUND_SUBJECT: {subject}\n"
                f"INBOUND_FROM: {from_email}\n"
                f"INBOUND_TEXT: {text}\n\n"
                f"DETECTED_INTENT: {intent}\n"
                f"OFFER_SKU: {offer_sku}\n"
                f"CHAIN: {chain}\nCONTRACT: {contract_addr}\n\n"
                f"PROJECT_URL: {project_url}\n\n"
                "OUTPUT_JSON_SCHEMA:\n"
                '{"subject":"...", "body":"..."}\n\n'
                "Constraints: plain text body, concise, include calendar/pricing/pay links if present in the draft below.\n\n"
                f"DRAFT_BODY:\n{base_reply}\n"
            ),
        )
        reply_subject = f"Re: {subject}".strip()[:200] if subject else "Re: PTN"
        reply_body = base_reply
        if isinstance(llm_payload, dict) and "body" in llm_payload:
            reply_body = str(llm_payload.get("body", "") or "").strip() + "\n"
            reply_subject = str(llm_payload.get("subject", reply_subject) or reply_subject)[:200]

        headers = {}
        if lead_id:
            headers["X-PTN-Lead-ID"] = lead_id

        attachments: List[EmailAttachment] = []
        # Attach a small proposal snippet for pricing intent (optional).
        if intent == "pricing":
            proposal_md = _proposal_md_for_offer(offer_sku)
            attachments.append(EmailAttachment(filename="Proposal.md", content_bytes=proposal_md.encode("utf-8")))

        drafted += 1

        if mode != "send":
            append_jsonl(
                actions_path,
                [
                    {
                        "timestamp_utc": utc_iso(),
                        "message_id": msg_id,
                        "action": "draft_reply",
                        "lead_id": lead_id,
                        "from": from_email,
                        "to": from_email,
                        "subject": reply_subject,
                        "intent": intent,
                        "dry_run": True,
                    }
                ],
            )
            continue

        if not email_enabled or not is_email(from_email):
            append_jsonl(
                actions_path,
                [{"timestamp_utc": utc_iso(), "message_id": msg_id, "action": "skip_no_email_sender", "lead_id": lead_id, "from": from_email}],
            )
            skipped += 1
            continue

        ok, result = _send_email(cfg, to_email=from_email, subject=reply_subject, body=reply_body, headers=headers, attachments=attachments)
        if ok:
            sent += 1
            append_jsonl(
                actions_path,
                [
                    {
                        "timestamp_utc": utc_iso(),
                        "message_id": msg_id,
                        "action": "send_reply",
                        "lead_id": lead_id,
                        "from": from_email,
                        "to": from_email,
                        "subject": reply_subject,
                        "intent": intent,
                        "result": result,
                    }
                ],
            )
            if lead_id and lead_id in lead_by_id:
                _append_lead_event(ptn_core, lead=lead_by_id[lead_id], action="mark_reply", notes="reply_agent:auto_reply")
        else:
            errors += 1
            append_jsonl(
                actions_path,
                [
                    {
                        "timestamp_utc": utc_iso(),
                        "message_id": msg_id,
                        "action": "send_reply_failed",
                        "lead_id": lead_id,
                        "from": from_email,
                        "to": from_email,
                        "intent": intent,
                        "result": result,
                    }
                ],
            )

    return {
        "timestamp_utc": utc_iso(),
        "mode": mode,
        "inbound_path": str(inbound_path),
        "actions_path": str(actions_path),
        "processed": len(pending),
        "drafted": drafted,
        "sent": sent,
        "skipped": skipped,
        "suppressed_added": suppressed_added,
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser(prog="ptn_reply_agent.py")
    ap.add_argument("--ptn-core", default="", help="Path to PTN_CORE")
    ap.add_argument("--limit", type=int, default=25, help="Max messages per run")
    args = ap.parse_args()

    ptn_core = detect_ptn_core(args.ptn_core)
    cfg_path = ptn_core / ".ptn_runtime" / "PTN_CONFIG" / "autonomy_factory.json"
    if not cfg_path.is_file():
        print(f"[{NAME}] missing config: {cfg_path}")
        print(f"[{NAME}] tip: run ptn_autonomy_webhooks.py once to create the template config")
        return 2
    cfg = load_json(cfg_path)

    report = process_inbox(ptn_core, cfg, limit=args.limit)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
