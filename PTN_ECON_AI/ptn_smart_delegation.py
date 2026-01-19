#!/usr/bin/env python3
"""
PTN Smart Delegation Engine (stdlib-only).

Goal: reduce operator load while keeping a clear audit trail.
- Ingest leads from configured sources (optional; API-based only)
- Score + route: auto-send (high), approval (mid), skip (low)
- Write artifacts + weekly digest (optional)

This module intentionally avoids ToS-violating scraping and defaults to DRY RUN.
"""

from __future__ import annotations

import argparse
import csv
import email.message
import hashlib
import json
import os
import re
import smtplib
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


NAME = "Φ_PTN_SMART_DELEGATION_V1"
VERSION = "0.1.0"
GREETING = "hey quenn ✨"
PHI = "1.61803398875"
SEP = "S.E.P"
LEP = "L.E.P"
MAAT = "MA'AT"
ALIGNMENT = "MA'AT + L.E.P"
IDENTITY = (
    "Smart Delegation: lead ingestion + scoring + auto-send (high score) + approval queue (mid score). "
    "Always emits SUMMARY.txt + REPORT.json."
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def utc_stamp() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def utc_day() -> str:
    return time.strftime("%Y%m%d", time.gmtime())


def iso_week() -> str:
    # Year + ISO week, e.g. 2026-W03
    return time.strftime("%G-W%V", time.gmtime())


def detect_ptn_core(ptn_core_arg: str) -> Path:
    if ptn_core_arg:
        return Path(ptn_core_arg).expanduser().resolve()
    env_root = str(os.environ.get("PTN_ROOT", "") or "").strip()
    if env_root:
        r = Path(env_root).expanduser().resolve()
        if (r / "PTN_CORE").is_dir():
            return (r / "PTN_CORE").resolve()
    # Script lives in PTN_CORE/PTN_ECON_AI/...
    return Path(__file__).resolve().parents[1]


def safe_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def choose_stamp(base: str, root: Path) -> str:
    stamp = base
    i = 0
    while (root / stamp).exists():
        i += 1
        stamp = f"{base}_{i}"
    return stamp


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def append_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    safe_mkdir(path.parent)
    with open(path, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def secret_fingerprint(value: str) -> str:
    # Never log the raw secret.
    if not value:
        return ""
    return sha256_hex(value)[:12]


def is_email(s: str) -> bool:
    return bool(EMAIL_RE.match((s or "").strip()))


def b(x: Any) -> bool:
    return str(x or "").strip().lower() in ("1", "true", "yes", "y", "ok")


def fnum(x: Any) -> float:
    try:
        v = float(str(x or "0").strip())
        return v if v >= 0 else 0.0
    except Exception:
        return 0.0


def parse_tags(value: Any) -> List[str]:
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


def http_get(url: str, *, headers: Optional[Dict[str, str]] = None, timeout_s: float = 10.0) -> bytes:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return resp.read()


def http_post_json(url: str, *, headers: Dict[str, str], payload: Dict[str, Any], timeout_s: float = 15.0) -> Tuple[int, bytes]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return int(resp.status), resp.read()
    except urllib.error.HTTPError as e:
        return int(getattr(e, "code", 0) or 0), e.read() if hasattr(e, "read") else b""


@dataclass
class Lead:
    lead_id: str
    name: str
    channel: str
    contact: str
    offer_sku: str
    value_estimate_usd: float
    tags: List[str]
    notes: str
    pii: bool
    consent: bool
    source: str = ""


def load_lead_intake(ptn_core: Path) -> List[Dict[str, Any]]:
    leads_dir = ptn_core / "PTN_LEADS"
    jsonl_path = leads_dir / "leads_intake.jsonl"
    if not jsonl_path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("lead_id"):
            rows.append(obj)
    return rows


def rewrite_lead_intake_with_retention(ptn_core: Path, *, rows: List[Dict[str, Any]], retention_days: int) -> int:
    """
    Keeps manual rows; prunes only rows that have `added_utc` AND are older than retention_days.
    Returns: number of rows removed.
    """
    leads_dir = ptn_core / "PTN_LEADS"
    jsonl_path = leads_dir / "leads_intake.jsonl"
    if not jsonl_path.is_file():
        return 0
    if retention_days <= 0:
        return 0

    cutoff = time.time() - (retention_days * 86400)

    kept: List[Dict[str, Any]] = []
    removed = 0
    for obj in rows:
        added_utc = str(obj.get("added_utc", "") or "").strip()
        if not added_utc:
            kept.append(obj)
            continue
        try:
            # Parse "YYYY-MM-DDTHH:MM:SSZ"
            t = time.strptime(added_utc, "%Y-%m-%dT%H:%M:%SZ")
            ts = calendar_timegm(t)
        except Exception:
            kept.append(obj)
            continue
        if ts < cutoff:
            removed += 1
            continue
        kept.append(obj)

    if removed <= 0:
        return 0

    tmp = jsonl_path.with_suffix(".jsonl.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for obj in kept:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    tmp.replace(jsonl_path)
    return removed


def calendar_timegm(t: time.struct_time) -> int:
    # timegm is not always available; implement via mktime with UTC adjustment.
    # NOTE: We rely on the fact that t is in UTC.
    return int(time.mktime(t) - time.timezone)


def build_lead_list(ptn_core: Path) -> Tuple[Path, List[Lead]]:
    leads_dir = ptn_core / "PTN_LEADS"
    safe_mkdir(leads_dir)

    csv_path = leads_dir / "leads_intake.csv"
    jsonl_path = leads_dir / "leads_intake.jsonl"
    out_path = leads_dir / "LeadList.json"

    by_id: Dict[str, Lead] = {}

    def normalize_row(d: Dict[str, Any], source: str) -> Optional[Lead]:
        lead_id = str(d.get("lead_id", "") or "").strip()
        if not lead_id:
            return None
        name = str(d.get("name", "") or "").strip()
        channel = str(d.get("channel", "") or "unknown").strip() or "unknown"
        contact = str(d.get("contact", "") or "").strip()
        offer_sku = str(d.get("offer_sku", "") or "PTN-DD-SNAPSHOT-24H").strip() or "PTN-DD-SNAPSHOT-24H"
        value = fnum(d.get("value_estimate_usd", d.get("value_usd", 0)))
        tags = parse_tags(d.get("tags", []))
        notes = str(d.get("notes", "") or "").strip()
        consent = b(d.get("consent", False))
        pii = b(d.get("pii", False)) or is_email(contact)
        return Lead(
            lead_id=lead_id,
            name=name,
            channel=channel,
            contact=contact,
            offer_sku=offer_sku,
            value_estimate_usd=value,
            tags=tags,
            notes=notes,
            pii=pii,
            consent=consent,
            source=source,
        )

    if csv_path.is_file():
        try:
            with open(csv_path, "r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    lead = normalize_row(row, "csv")
                    if lead:
                        by_id[lead.lead_id] = lead
        except Exception:
            pass

    if jsonl_path.is_file():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                row = json.loads(s)
            except Exception:
                continue
            if not isinstance(row, dict):
                continue
            lead = normalize_row(row, "jsonl")
            if lead:
                by_id[lead.lead_id] = lead

    now = utc_iso()
    out = {
        "meta": {
            "greeting": GREETING,
            "name": NAME,
            "version": VERSION,
            "phi": PHI,
            "protocols": {"SEP": SEP, "LEP": LEP, "MAAT": MAAT},
            "alignment": ALIGNMENT,
            "identity": IDENTITY,
            "timestamp_utc": now,
        },
        "leads": [
            {
                "lead_id": l.lead_id,
                "name": l.name,
                "channel": l.channel,
                "contact": l.contact,
                "offer_sku": l.offer_sku,
                "value_estimate_usd": float(round(l.value_estimate_usd, 2)),
                "tags": l.tags,
                "notes": l.notes,
                "pii": bool(l.pii),
                "consent": bool(l.consent),
                "source": l.source,
            }
            for l in by_id.values()
        ],
        "generated_from": {"csv": str(csv_path), "jsonl": str(jsonl_path)},
    }
    write_json(out_path, out)
    return out_path, list(by_id.values())


def load_lead_events(ptn_core: Path, *, retention_days: int) -> Dict[str, Dict[str, Any]]:
    """
    Returns per-lead history summary: last_status, last_stage, last_sent_utc, sent_count, replied, booked, won.
    Reads PTN_LEADS/leads_*.jsonl for the last retention_days (best-effort).
    """
    leads_dir = ptn_core / "PTN_LEADS"
    if not leads_dir.is_dir():
        return {}

    cutoff = time.time() - max(1, retention_days) * 86400
    history: Dict[str, Dict[str, Any]] = {}

    files = sorted(leads_dir.glob("leads_*.jsonl"))
    for path in files:
        try:
            # If filename contains YYYYMMDD, filter by cutoff
            m = re.search(r"leads_(\d{8})\.jsonl$", path.name)
            if m:
                day = m.group(1)
                try:
                    t = time.strptime(day, "%Y%m%d")
                    ts = calendar_timegm(t)
                    if ts < cutoff:
                        continue
                except Exception:
                    pass
        except Exception:
            pass

        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue

        for line in lines:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            lead_id = str(obj.get("lead_id", "") or "").strip()
            if not lead_id:
                continue

            h = history.setdefault(
                lead_id,
                {
                    "sent_count": 0,
                    "replied": False,
                    "booked": False,
                    "won": False,
                    "last_status": "",
                    "last_stage": "",
                    "last_timestamp_utc": "",
                    "last_sent_utc": "",
                },
            )

            action = str(obj.get("action", "") or "").strip().lower()
            ts = str(obj.get("timestamp_utc", "") or "").strip()
            status = str(obj.get("status", "") or "").strip()
            stage = str(obj.get("stage", "") or "").strip()

            if ts and ts >= str(h.get("last_timestamp_utc", "")):
                h["last_timestamp_utc"] = ts
                h["last_status"] = status
                h["last_stage"] = stage

            if action == "mark_sent":
                h["sent_count"] = int(h.get("sent_count", 0) or 0) + 1
                if ts and ts >= str(h.get("last_sent_utc", "")):
                    h["last_sent_utc"] = ts
            elif action == "mark_reply":
                h["replied"] = True
            elif action == "mark_booked":
                h["booked"] = True
            elif action in ("mark_won", "mark_paid"):
                h["won"] = True

    return history


def load_suppression_list(ptn_core: Path, path_str: str) -> List[str]:
    if not path_str:
        return []
    p = (ptn_core / path_str).resolve() if not Path(path_str).is_absolute() else Path(path_str)
    if not p.is_file():
        return []
    out: List[str] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s.lower())
    return out


def is_suppressed(suppressed: List[str], *, contact: str, lead_id: str) -> bool:
    c = (contact or "").strip().lower()
    lid = (lead_id or "").strip().lower()
    return (c and c in suppressed) or (lid and lid in suppressed)


def score_lead(lead: Lead) -> Tuple[int, List[str]]:
    reasons: List[str] = []
    score = 0

    # Value signal (0..30)
    v = lead.value_estimate_usd
    score += int(min(30.0, v / 20.0))  # 600 -> 30
    if v <= 0:
        reasons.append("value_unknown")

    # Channel quality
    ch = (lead.channel or "").strip().lower()
    if ch == "email":
        score += 20
    elif ch in ("upwork", "fiverr"):
        score += 10
    elif ch in ("website", "web", "contact_form"):
        score += 5
    else:
        reasons.append("channel_unknown")

    # Contact quality
    if is_email(lead.contact):
        score += 15
    elif lead.contact.startswith("http"):
        score += 5
    elif lead.contact:
        score += 2
    else:
        score -= 10
        reasons.append("missing_contact")

    # Tags fit (lightweight)
    tags = {t.strip().lower() for t in (lead.tags or []) if t.strip()}
    fit_tags = {"founder", "community", "onchain", "token", "protocol", "dao", "treasury"}
    score += min(15, 5 * len(tags & fit_tags))
    if not (tags & fit_tags):
        reasons.append("weak_fit_tags")

    # Consent / PII risk
    if lead.consent:
        score += 15
    else:
        reasons.append("consent_false")
        score -= 10
    if lead.pii and not lead.consent:
        score -= 20
        reasons.append("pii_without_consent")

    return max(0, min(100, score)), reasons


def render_template(template: str, *, lead: Lead, from_name: str, unsubscribe_line: str) -> str:
    return (
        (template or "")
        .replace("{lead_name}", lead.name or lead.lead_id)
        .replace("{offer_sku}", lead.offer_sku)
        .replace("{lead_id}", lead.lead_id)
        .replace("{from_name}", from_name)
        .replace("{unsubscribe_line}", unsubscribe_line)
    )


def send_email_sendgrid(
    *,
    api_key: str,
    from_email: str,
    from_name: str,
    reply_to: str,
    to_email: str,
    subject: str,
    body: str,
    list_unsubscribe: str,
) -> Tuple[bool, str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: Dict[str, Any] = {
        "personalizations": [{"to": [{"email": to_email}]}],
        "from": {"email": from_email, "name": from_name},
        "subject": subject,
        "content": [{"type": "text/plain", "value": body}],
    }
    if reply_to:
        payload["reply_to"] = {"email": reply_to}
    if list_unsubscribe:
        payload["headers"] = {"List-Unsubscribe": list_unsubscribe}

    status, resp_body = http_post_json("https://api.sendgrid.com/v3/mail/send", headers=headers, payload=payload, timeout_s=20.0)
    if status in (200, 202):
        return True, f"sendgrid:{status}"
    return False, f"sendgrid_error:{status}:{resp_body[:200].decode('utf-8', errors='ignore')}"


def send_email_smtp(
    *,
    host: str,
    port: int,
    username: str,
    password: str,
    use_tls: bool,
    from_email: str,
    from_name: str,
    reply_to: str,
    to_email: str,
    subject: str,
    body: str,
    list_unsubscribe: str,
) -> Tuple[bool, str]:
    msg = email.message.EmailMessage()
    msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    if list_unsubscribe:
        msg["List-Unsubscribe"] = list_unsubscribe
    msg.set_content(body)

    context = ssl.create_default_context()
    try:
        if use_tls:
            with smtplib.SMTP(host=host, port=port, timeout=20) as s:
                s.starttls(context=context)
                if username:
                    s.login(username, password)
                s.send_message(msg)
        else:
            with smtplib.SMTP_SSL(host=host, port=port, timeout=20, context=context) as s:
                if username:
                    s.login(username, password)
                s.send_message(msg)
        return True, "smtp:sent"
    except Exception as e:
        return False, f"smtp_error:{type(e).__name__}:{e}"


def acquire_upwork_rss(feed_url: str, *, offer_sku: str) -> List[Dict[str, Any]]:
    """
    Upwork RSS ingestion (manual-safe): collects public job posts.
    Note: does NOT auto-message on Upwork; it only adds leads for review/queueing.
    """
    out: List[Dict[str, Any]] = []
    if not feed_url:
        return out
    raw = http_get(feed_url, headers={"User-Agent": "PTN/SmartDelegation"}, timeout_s=15.0)
    root = ET.fromstring(raw)
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not link:
            continue
        lead_id = f"lead_upwork_{sha256_hex(link)[:12]}"
        out.append(
            {
                "lead_id": lead_id,
                "name": title[:120],
                "channel": "upwork",
                "contact": link,
                "offer_sku": offer_sku,
                "value_estimate_usd": 0,
                "tags": ["upwork", "job_post"],
                "notes": "source=upwork_rss (manual messaging only; no auto-send on Upwork)",
                "consent": False,
                "pii": False,
                "added_utc": utc_iso(),
                "source": "auto:upwork_rss",
            }
        )
    return out


def acquire_google_places(
    *,
    api_key: str,
    query: str,
    max_results: int,
    offer_sku: str,
    tags: List[str],
) -> List[Dict[str, Any]]:
    """
    Google Places Text Search (API): creates website/contact candidates.
    Note: Places API returns no email. This is lead discovery only.
    """
    if not api_key or not query:
        return []
    qs = urllib.parse.urlencode({"query": query, "key": api_key})
    url = f"https://maps.googleapis.com/maps/api/place/textsearch/json?{qs}"
    raw = http_get(url, headers={"User-Agent": "PTN/SmartDelegation"}, timeout_s=20.0)
    data = json.loads(raw.decode("utf-8", errors="ignore") or "{}")
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list):
        return []
    out: List[Dict[str, Any]] = []
    for r in results[: max(1, int(max_results or 10))]:
        if not isinstance(r, dict):
            continue
        name = str(r.get("name", "") or "").strip()
        place_id = str(r.get("place_id", "") or "").strip()
        if not place_id:
            continue
        maps_url = f"https://www.google.com/maps/place/?q=place_id:{place_id}"
        lead_id = f"lead_places_{sha256_hex(place_id)[:12]}"
        out.append(
            {
                "lead_id": lead_id,
                "name": name[:120],
                "channel": "website",
                "contact": maps_url,
                "offer_sku": offer_sku,
                "value_estimate_usd": 0,
                "tags": list(dict.fromkeys(["google_places"] + (tags or []))),
                "notes": f"source=google_places query={query}",
                "consent": False,
                "pii": False,
                "added_utc": utc_iso(),
                "source": "auto:google_places",
            }
        )
    return out


def ingest_leads(ptn_core: Path, config: Dict[str, Any], *, artifacts_dir: Path) -> Dict[str, Any]:
    leads_dir = ptn_core / "PTN_LEADS"
    safe_mkdir(leads_dir)
    intake_path = leads_dir / "leads_intake.jsonl"

    existing = load_lead_intake(ptn_core)
    existing_ids = {str(r.get("lead_id", "") or "").strip() for r in existing}

    retention_days = int((config.get("compliance", {}) or {}).get("retention_days", 30) or 30)
    removed = 0
    try:
        removed = rewrite_lead_intake_with_retention(ptn_core, rows=existing, retention_days=retention_days)
        if removed:
            existing = load_lead_intake(ptn_core)
            existing_ids = {str(r.get("lead_id", "") or "").strip() for r in existing}
    except Exception:
        removed = 0

    added_rows: List[Dict[str, Any]] = []

    lead_sources = config.get("lead_sources", {}) or {}

    # Upwork RSS
    for feed_url in lead_sources.get("upwork_rss", []) or []:
        try:
            rows = acquire_upwork_rss(str(feed_url), offer_sku="PTN-DD-SNAPSHOT-24H")
        except Exception as e:
            (artifacts_dir / "acquire_upwork_errors.txt").write_text(f"{feed_url}: {e}\n", encoding="utf-8")
            rows = []
        for r in rows:
            lid = str(r.get("lead_id", "") or "").strip()
            if not lid or lid in existing_ids:
                continue
            existing_ids.add(lid)
            added_rows.append(r)

    # Google Places
    gp = lead_sources.get("google_places", {}) or {}
    gp_key_env = str(gp.get("api_key_env", "GOOGLE_PLACES_API_KEY") or "GOOGLE_PLACES_API_KEY").strip()
    gp_key = str(os.environ.get(gp_key_env, "") or "").strip()
    gp_rotation_mode = ""
    gp_packs_configured = 0
    gp_packs_selected: List[str] = []
    gp_selected_queries: List[Tuple[Dict[str, Any], str]] = []

    packs = gp.get("packs", []) or []
    if isinstance(packs, list) and packs:
        gp_packs_configured = len(packs)
        rotation = gp.get("pack_rotation", {}) or {}
        gp_rotation_mode = str(rotation.get("mode", "daily") or "daily").strip().lower()
        packs_per_run = int(rotation.get("packs_per_run", 1) or 1)

        selected_packs: List[Any] = []
        if gp_rotation_mode == "daily":
            start = int(sha256_hex(utc_day())[:8], 16) % len(packs)
            n = max(1, min(len(packs), packs_per_run))
            selected_packs = [packs[(start + i) % len(packs)] for i in range(n)]
        elif gp_rotation_mode == "fixed":
            wanted = {
                str(x).strip()
                for x in (rotation.get("selected_packs", []) or [])
                if str(x).strip()
            }
            selected_packs = [p for p in packs if isinstance(p, dict) and str(p.get("name", "") or "").strip() in wanted] if wanted else []
            if not selected_packs:
                n = max(1, min(len(packs), packs_per_run))
                selected_packs = packs[:n]
        elif gp_rotation_mode == "all":
            selected_packs = packs
        else:
            n = max(1, min(len(packs), packs_per_run))
            selected_packs = packs[:n]

        for pack in selected_packs:
            if not isinstance(pack, dict):
                continue
            pack_name = str(pack.get("name", "") or "").strip()
            if pack_name:
                gp_packs_selected.append(pack_name)
            pack_max = int(pack.get("max_results", 10) or 10)
            pack_offer_sku = str(pack.get("offer_sku", "PTN-DD-SNAPSHOT-24H") or "PTN-DD-SNAPSHOT-24H").strip()
            pack_tags = parse_tags(pack.get("tags", []))
            qs = pack.get("queries", []) or []
            if not isinstance(qs, list):
                continue
            for q in qs:
                if not isinstance(q, dict):
                    continue
                q2 = dict(q)
                q2.setdefault("max_results", pack_max)
                q2.setdefault("offer_sku", pack_offer_sku)
                tags = parse_tags(q2.get("tags", []))
                if pack_name:
                    tags.append(f"geo_pack:{pack_name}")
                tags = list(dict.fromkeys([t for t in (tags + pack_tags) if t]))
                q2["tags"] = tags
                gp_selected_queries.append((q2, pack_name))
    else:
        queries = gp.get("queries", []) or []
        if isinstance(queries, list):
            for q in queries:
                if isinstance(q, dict):
                    gp_selected_queries.append((q, ""))

    if gp_key:
        for q, _pack_name in gp_selected_queries:
            query = str(q.get("query", "") or "").strip()
            max_results = int(q.get("max_results", 10) or 10)
            offer_sku = str(q.get("offer_sku", "PTN-DD-SNAPSHOT-24H") or "PTN-DD-SNAPSHOT-24H").strip()
            tags = parse_tags(q.get("tags", []))
            try:
                rows = acquire_google_places(
                    api_key=gp_key,
                    query=query,
                    max_results=max_results,
                    offer_sku=offer_sku,
                    tags=tags,
                )
            except Exception as e:
                (artifacts_dir / "acquire_google_places_errors.txt").write_text(f"{query}: {e}\n", encoding="utf-8")
                rows = []
            for r in rows:
                lid = str(r.get("lead_id", "") or "").strip()
                if not lid or lid in existing_ids:
                    continue
                existing_ids.add(lid)
                added_rows.append(r)

    # Import JSONL
    for import_path in lead_sources.get("import_jsonl", []) or []:
        p = Path(str(import_path)).expanduser()
        if not p.is_absolute():
            p = (ptn_core / p).resolve()
        if not p.is_file():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            lid = str(obj.get("lead_id", "") or "").strip()
            if not lid or lid in existing_ids:
                continue
            obj = dict(obj)
            obj.setdefault("added_utc", utc_iso())
            obj.setdefault("source", "import_jsonl")
            existing_ids.add(lid)
            added_rows.append(obj)

    if added_rows:
        append_jsonl(intake_path, added_rows)

    return {
        "intake_path": str(intake_path),
        "added_count": len(added_rows),
        "retention_removed": int(removed),
        "sources": {
            "upwork_rss": len(lead_sources.get("upwork_rss", []) or []),
            "google_places_queries": len(gp_selected_queries),
            "google_places_packs_configured": int(gp_packs_configured),
            "google_places_packs_selected": list(dict.fromkeys([p for p in gp_packs_selected if p])),
            "google_places_pack_rotation_mode": gp_rotation_mode,
            "import_jsonl": len(lead_sources.get("import_jsonl", []) or []),
        },
        "google_places_key_env": gp_key_env,
        "google_places_key_present": bool(gp_key),
    }


def write_summary(path: Path, *, ctx: Dict[str, Any]) -> None:
    lines: List[str] = []
    lines.append("PTN_SUMMARY")
    lines.append(f"greeting={GREETING}")
    lines.append(f"name={NAME}")
    lines.append(f"version={VERSION}")
    lines.append(f"phi={PHI} | {SEP} | {LEP} | {MAAT}")
    lines.append(f"alignment={ALIGNMENT}")
    lines.append(f"identity={IDENTITY}")
    lines.append(f"timestamp_utc={ctx.get('now_utc','')}")
    lines.append(f"ptn_core={ctx.get('ptn_core','')}")
    lines.append("")
    lines.append(f"mode={ctx.get('mode','')}")
    lines.append(f"smoke_ok={ctx.get('smoke_ok')}")
    lines.append(f"smoke_reasons={';'.join(ctx.get('smoke_reasons', []) or [])}")
    lines.append(f"apply_ok={ctx.get('apply_ok')}")
    lines.append(f"apply_reasons={';'.join(ctx.get('apply_reasons', []) or [])}")
    lines.append("")
    for k, v in (ctx.get("summary_kv", {}) or {}).items():
        lines.append(f"{k}={v}")
    lines.append("")
    lines.append(f"final_status={ctx.get('final_status','')}")
    lines.append(f"exit_code={ctx.get('exit_code',1)}")
    lines.append(f"error={ctx.get('error','')}")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def sanitize_config_for_report(cfg: Dict[str, Any]) -> Dict[str, Any]:
    out = json.loads(json.dumps(cfg))  # deep-ish copy
    email_cfg = out.get("email", {}) if isinstance(out.get("email", {}), dict) else {}
    if isinstance(email_cfg, dict):
        sg = email_cfg.get("sendgrid", {}) if isinstance(email_cfg.get("sendgrid", {}), dict) else {}
        if isinstance(sg, dict):
            env = str(sg.get("api_key_env", "") or "")
            key = str(os.environ.get(env, "") or "")
            sg["api_key_fingerprint"] = secret_fingerprint(key)
            sg.pop("api_key_env", None)
            email_cfg["sendgrid"] = sg
        smtp_cfg = email_cfg.get("smtp", {}) if isinstance(email_cfg.get("smtp", {}), dict) else {}
        if isinstance(smtp_cfg, dict):
            pw_env = str(smtp_cfg.get("password_env", "") or "")
            pw = str(os.environ.get(pw_env, "") or "")
            smtp_cfg["password_fingerprint"] = secret_fingerprint(pw)
            smtp_cfg.pop("password_env", None)
            email_cfg["smtp"] = smtp_cfg
        out["email"] = email_cfg
    return out


def ensure_runtime_config(ptn_core: Path) -> Path:
    cfg_dir = ptn_core / ".ptn_runtime" / "PTN_CONFIG"
    safe_mkdir(cfg_dir)
    cfg_path = cfg_dir / "smart_delegation.json"
    if cfg_path.is_file():
        return cfg_path
    template = ptn_core / "PTN_ECON_AI" / "smart_delegation.template.json"
    if template.is_file():
        cfg_path.write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        write_json(cfg_path, {"mode": "dry_run"})
    return cfg_path


def smoke_checks(ptn_core: Path, cfg: Dict[str, Any]) -> Tuple[bool, List[str]]:
    reasons: List[str] = []
    if not ptn_core.is_dir():
        reasons.append("ptn_core_missing")
    leads_dir = ptn_core / "PTN_LEADS"
    try:
        safe_mkdir(leads_dir)
        test_path = leads_dir / ".write_test"
        test_path.write_text("ok\n", encoding="utf-8")
        test_path.unlink(missing_ok=True)  # py3.8+: ok
    except Exception:
        reasons.append("leads_dir_not_writable")

    mode = str(cfg.get("mode", "dry_run") or "dry_run").strip()
    if mode not in ("dry_run", "send"):
        reasons.append("invalid_mode")

    email_cfg = cfg.get("email", {}) or {}
    if b(email_cfg.get("enabled", False)) and mode == "send":
        provider = str(email_cfg.get("provider", "") or "").strip().lower()
        if provider not in ("sendgrid", "smtp"):
            reasons.append("invalid_email_provider")
        from_email = str(email_cfg.get("from_email", "") or "").strip()
        if not is_email(from_email):
            reasons.append("invalid_from_email")
        if provider == "sendgrid":
            sg = email_cfg.get("sendgrid", {}) or {}
            env = str(sg.get("api_key_env", "SENDGRID_API_KEY") or "SENDGRID_API_KEY")
            if not str(os.environ.get(env, "") or "").strip():
                reasons.append("missing_sendgrid_api_key")
        if provider == "smtp":
            smtp_cfg = email_cfg.get("smtp", {}) or {}
            host = str(smtp_cfg.get("host", "") or "").strip()
            if not host:
                reasons.append("missing_smtp_host")
            pw_env = str(smtp_cfg.get("password_env", "") or "").strip()
            if pw_env and not str(os.environ.get(pw_env, "") or "").strip():
                reasons.append("missing_smtp_password")

    return (len(reasons) == 0), reasons


def apply_loop(ptn_core: Path, cfg: Dict[str, Any], *, run_dir: Path) -> Tuple[bool, List[str], Dict[str, Any]]:
    reasons: List[str] = []
    artifacts_dir = run_dir / "ARTIFACTS"
    safe_mkdir(artifacts_dir)

    ingest = ingest_leads(ptn_core, cfg, artifacts_dir=artifacts_dir)

    lead_list_path, leads = build_lead_list(ptn_core)

    compliance = cfg.get("compliance", {}) or {}
    require_consent = b(compliance.get("require_consent_for_autosend", True))
    allowed_channels = [str(x) for x in (compliance.get("allowed_channels_for_autosend", []) or [])]
    suppressions = load_suppression_list(ptn_core, str(compliance.get("suppression_list_path", "PTN_LEADS/suppression_list.txt")))
    retention_days = int(compliance.get("retention_days", 30) or 30)

    scoring_cfg = cfg.get("scoring", {}) or {}
    auto_min = int(scoring_cfg.get("auto_send_min_score", 80) or 80)
    appr_min = int(scoring_cfg.get("approval_min_score", 50) or 50)
    max_per_day = int(scoring_cfg.get("max_per_day", 20) or 20)

    mode = str(cfg.get("mode", "dry_run") or "dry_run").strip()
    locks_dir = ptn_core / ".ptn_runtime" / "PTN_LOCKS"
    killswitch_path = locks_dir / "SMART_DELEGATION_KILLSWITCH.lock"
    killswitch_active = killswitch_path.is_file()
    if killswitch_active and mode == "send":
        mode = "dry_run"
        reasons.append("killswitch_active")

    history = load_lead_events(ptn_core, retention_days=retention_days)

    # Build candidates
    candidates: List[Dict[str, Any]] = []
    approval_items: List[Dict[str, Any]] = []
    send_attempts: List[Dict[str, Any]] = []

    email_cfg = cfg.get("email", {}) or {}
    email_enabled = b(email_cfg.get("enabled", False))
    email_provider = str(email_cfg.get("provider", "sendgrid") or "sendgrid").strip().lower()
    from_email = str(email_cfg.get("from_email", "") or "").strip()
    from_name = str(email_cfg.get("from_name", "PTN Mercury") or "PTN Mercury").strip()
    reply_to = str(email_cfg.get("reply_to", "") or "").strip()

    templates = cfg.get("templates", {}) or {}
    subj_tmpl = str(templates.get("subject", "") or "")
    body_tmpl = str(templates.get("body", "") or "")

    include_unsub = b(compliance.get("include_unsubscribe", True))
    unsub_mailto = str(compliance.get("unsubscribe_mailto", "") or "").strip()
    list_unsub_header = f"<mailto:{unsub_mailto}>" if (include_unsub and unsub_mailto and is_email(unsub_mailto)) else ""
    unsub_line = ""
    if include_unsub and unsub_mailto:
        unsub_line = f"Unsubscribe: mailto:{unsub_mailto} (include lead_id in the message)."

    auto_sent = 0

    for lead in leads:
        score, score_reasons = score_lead(lead)
        h = history.get(lead.lead_id, {})

        if is_suppressed(suppressions, contact=lead.contact, lead_id=lead.lead_id):
            decision = "skip"
            decision_reasons = ["suppressed"]
        elif bool(h.get("won", False)) or str(h.get("last_status", "") or "").lower() in ("won", "paid"):
            decision = "skip"
            decision_reasons = ["already_won"]
        elif bool(h.get("replied", False)) or str(h.get("last_status", "") or "").lower() in ("replied", "booked"):
            decision = "skip"
            decision_reasons = ["in_conversation"]
        else:
            decision = "skip"
            decision_reasons = []

        sendable = False
        if decision == "skip" and not decision_reasons:
            ch = (lead.channel or "").strip().lower()
            if ch in [c.lower() for c in allowed_channels]:
                if ch == "email" and is_email(lead.contact):
                    sendable = True
                else:
                    decision_reasons.append("unsupported_channel_for_autosend")
            else:
                decision_reasons.append("channel_not_allowed")

            if require_consent and not lead.consent:
                sendable = False
                decision_reasons.append("consent_required")

            # Route
            if score >= auto_min and sendable:
                decision = "auto_send"
            elif score >= appr_min:
                decision = "approval"
            else:
                decision = "skip"

        subject = render_template(subj_tmpl, lead=lead, from_name=from_name, unsubscribe_line=unsub_line)
        body = render_template(body_tmpl, lead=lead, from_name=from_name, unsubscribe_line=unsub_line)

        candidates.append(
            {
                "timestamp_utc": utc_iso(),
                "lead_id": lead.lead_id,
                "score": score,
                "decision": decision,
                "channel": lead.channel,
                "contact_redacted": lead.contact if not is_email(lead.contact) else f"{lead.contact.split('@')[0][:2]}***@{lead.contact.split('@')[-1]}",
                "reasons": list(dict.fromkeys(decision_reasons + score_reasons)),
            }
        )

        if decision == "approval":
            approval_items.append(
                {
                    "timestamp_utc": utc_iso(),
                    "item_id": f"appr_{sha256_hex(lead.lead_id + utc_stamp())[:12]}",
                    "lead_id": lead.lead_id,
                    "score": score,
                    "channel": lead.channel,
                    "subject": subject,
                    "body": body,
                    "reasons": list(dict.fromkeys(decision_reasons + score_reasons)),
                }
            )
            continue

        if decision != "auto_send":
            continue

        # Auto-send is only implemented for email channel.
        if (lead.channel or "").strip().lower() != "email" or not is_email(lead.contact):
            reasons.append(f"unexpected_autosend_non_email:{lead.lead_id}")
            continue

        if mode != "send":
            send_attempts.append(
                {
                    "timestamp_utc": utc_iso(),
                    "lead_id": lead.lead_id,
                    "status": "dry_run",
                    "provider": email_provider,
                    "to_redacted": candidates[-1]["contact_redacted"],
                    "result": "dry_run",
                }
            )
            auto_sent += 1
            continue

        if not email_enabled:
            reasons.append("email_disabled")
            break

        if auto_sent >= max_per_day:
            reasons.append("daily_send_cap_reached")
            break

        ok = False
        result = "not_sent"
        if email_provider == "sendgrid":
            sg = email_cfg.get("sendgrid", {}) or {}
            env = str(sg.get("api_key_env", "SENDGRID_API_KEY") or "SENDGRID_API_KEY")
            api_key = str(os.environ.get(env, "") or "").strip()
            ok, result = send_email_sendgrid(
                api_key=api_key,
                from_email=from_email,
                from_name=from_name,
                reply_to=reply_to,
                to_email=lead.contact,
                subject=subject,
                body=body,
                list_unsubscribe=list_unsub_header,
            )
        elif email_provider == "smtp":
            smtp_cfg = email_cfg.get("smtp", {}) or {}
            pw_env = str(smtp_cfg.get("password_env", "SMTP_PASSWORD") or "SMTP_PASSWORD")
            ok, result = send_email_smtp(
                host=str(smtp_cfg.get("host", "") or ""),
                port=int(smtp_cfg.get("port", 587) or 587),
                username=str(smtp_cfg.get("username", "") or ""),
                password=str(os.environ.get(pw_env, "") or ""),
                use_tls=b(smtp_cfg.get("use_tls", True)),
                from_email=from_email,
                from_name=from_name,
                reply_to=reply_to,
                to_email=lead.contact,
                subject=subject,
                body=body,
                list_unsubscribe=list_unsub_header,
            )
        else:
            ok, result = False, "invalid_provider"

        send_attempts.append(
            {
                "timestamp_utc": utc_iso(),
                "lead_id": lead.lead_id,
                "status": "sent" if ok else "failed",
                "provider": email_provider,
                "to_redacted": candidates[-1]["contact_redacted"],
                "result": result,
            }
        )
        auto_sent += 1

        if not ok:
            reasons.append(f"send_failed:{lead.lead_id}")
            continue

        # Append audit event using PTN lead log format (no shelling out).
        day = utc_day()
        leads_jsonl = (ptn_core / "PTN_LEADS" / f"leads_{day}.jsonl").resolve()
        append_jsonl(
            leads_jsonl,
            [
                {
                    "timestamp_utc": utc_iso(),
                    "lead_id": lead.lead_id,
                    "action": "mark_sent",
                    "status": "sent",
                    "stage": "outreach_sent",
                    "name": lead.name,
                    "channel": lead.channel,
                    "contact": lead.contact,
                    "offer_sku": lead.offer_sku,
                    "value_estimate_usd": float(round(lead.value_estimate_usd, 2)),
                    "pii": bool(lead.pii),
                    "consent": bool(lead.consent),
                    "tags": lead.tags,
                    "notes": "sd:auto_send",
                }
            ],
        )

    # Write artifacts
    candidates_path = artifacts_dir / "candidates.jsonl"
    approval_path = artifacts_dir / "approval_queue.jsonl"
    sends_path = artifacts_dir / "send_log.jsonl"

    candidates_path.write_text("", encoding="utf-8")
    approval_path.write_text("", encoding="utf-8")
    sends_path.write_text("", encoding="utf-8")
    append_jsonl(candidates_path, candidates)
    append_jsonl(approval_path, approval_items)
    append_jsonl(sends_path, send_attempts)

    # Persist approval queue to PTN_LEADS (operator can review anytime)
    day = utc_day()
    persistent_approval = (ptn_core / "PTN_LEADS" / f"approval_queue_{day}.jsonl").resolve()
    if approval_items:
        append_jsonl(persistent_approval, approval_items)

    report = {
        "meta": {
            "greeting": GREETING,
            "name": NAME,
            "version": VERSION,
            "phi": PHI,
            "protocols": {"SEP": SEP, "LEP": LEP, "MAAT": MAAT},
            "alignment": ALIGNMENT,
            "identity": IDENTITY,
            "timestamp_utc": utc_iso(),
            "ptn_core": str(ptn_core),
            "run_dir": str(run_dir),
            "mode": mode,
        },
        "ingest": ingest,
        "lead_list": {"path": str(lead_list_path), "count": len(leads)},
        "decisions": {
            "candidates": str(candidates_path),
            "approval_queue": str(approval_path),
            "send_log": str(sends_path),
            "persistent_approval_queue": str(persistent_approval) if approval_items else "",
            "counts": {
                "auto_send": sum(1 for c in candidates if c.get("decision") == "auto_send"),
                "approval": sum(1 for c in candidates if c.get("decision") == "approval"),
                "skip": sum(1 for c in candidates if c.get("decision") == "skip"),
                "auto_sent_attempts": len(send_attempts),
            },
        },
        "compliance": {
            "require_consent_for_autosend": require_consent,
            "allowed_channels_for_autosend": allowed_channels,
            "suppression_list_loaded": len(suppressions),
            "suppression_list_path": str(compliance.get("suppression_list_path", "")),
            "killswitch_path": str(killswitch_path),
            "killswitch_active": killswitch_active,
        },
    }

    ok_apply = len([r for r in reasons if r.startswith("send_failed")]) == 0
    if reasons:
        # Some reasons are informational; treat email_disabled/daily cap as non-fatal.
        pass
    return ok_apply, reasons, report


def write_report(path: Path, report: Dict[str, Any]) -> None:
    write_json(path, report)


def cmd_apply(ptn_core: Path, *, stamp: str, out_dir: Optional[str]) -> int:
    now = utc_iso()
    cfg_path = ensure_runtime_config(ptn_core)
    cfg = load_json(cfg_path) if cfg_path.is_file() else {"mode": "dry_run"}

    reports_root = ptn_core / ".ptn_runtime" / "PTN_REPORTS" / "SMART_DELEGATION"
    safe_mkdir(reports_root)
    base_stamp = stamp or utc_stamp()
    final_stamp = choose_stamp(base_stamp, reports_root)
    run_dir = Path(out_dir).expanduser().resolve() if out_dir else (reports_root / final_stamp)
    safe_mkdir(run_dir / "ARTIFACTS")

    # Smoke first
    smoke_ok, smoke_reasons = smoke_checks(ptn_core, cfg)

    ctx: Dict[str, Any] = {
        "now_utc": now,
        "ptn_core": str(ptn_core),
        "mode": str(cfg.get("mode", "dry_run") or "dry_run"),
        "smoke_ok": bool(smoke_ok),
        "smoke_reasons": smoke_reasons,
        "apply_ok": False,
        "apply_reasons": [],
        "final_status": "ERROR",
        "exit_code": 1,
        "error": "",
        "summary_kv": {
            "config_path": str(cfg_path),
            "run_dir": str(run_dir),
        },
    }

    summary_path = run_dir / "SUMMARY.txt"
    report_path = run_dir / "REPORT.json"

    # Save config snapshot (sanitized)
    write_json(run_dir / "ARTIFACTS" / "config_used.json", sanitize_config_for_report(cfg))

    if not smoke_ok:
        ctx["apply_ok"] = False
        ctx["apply_reasons"] = ["smoke_failed"] + smoke_reasons
        ctx["final_status"] = "ERROR"
        ctx["exit_code"] = 10
        ctx["error"] = "smoke_failed"
        write_summary(summary_path, ctx=ctx)
        write_report(report_path, {"meta": ctx, "smoke": {"ok": False, "reasons": smoke_reasons}})
        print(summary_path)
        print(report_path)
        return 10

    ok_apply, apply_reasons, report = apply_loop(ptn_core, cfg, run_dir=run_dir)

    ctx["apply_ok"] = bool(ok_apply)
    ctx["apply_reasons"] = apply_reasons
    ctx["final_status"] = "OK" if ok_apply else "ERROR"
    ctx["exit_code"] = 0 if ok_apply else 12

    # Add a few highlights
    try:
        counts = ((report.get("decisions", {}) or {}).get("counts", {}) or {})
        ctx["summary_kv"].update(
            {
                "leads_total": int((report.get("lead_list", {}) or {}).get("count", 0) or 0),
                "auto_send_candidates": int(counts.get("auto_send", 0) or 0),
                "approval_candidates": int(counts.get("approval", 0) or 0),
                "skip_candidates": int(counts.get("skip", 0) or 0),
                "send_attempts": int(counts.get("auto_sent_attempts", 0) or 0),
                "ingest_added": int((report.get("ingest", {}) or {}).get("added_count", 0) or 0),
            }
        )
    except Exception:
        pass

    write_summary(summary_path, ctx=ctx)
    write_report(report_path, report)
    print(summary_path)
    print(report_path)
    return 0 if ok_apply else 12


def cmd_smoke(ptn_core: Path) -> int:
    cfg_path = ensure_runtime_config(ptn_core)
    cfg = load_json(cfg_path) if cfg_path.is_file() else {"mode": "dry_run"}
    ok, reasons = smoke_checks(ptn_core, cfg)
    print("ok" if ok else "fail")
    for r in reasons:
        print(r)
    return 0 if ok else 2


def generate_weekly_digest(ptn_core: Path, *, week: str) -> Path:
    leads_dir = ptn_core / "PTN_LEADS"
    safe_mkdir(leads_dir)
    out_path = leads_dir / f"weekly_summary_{week}.md"

    # Aggregate from lead events
    events = load_lead_events(ptn_core, retention_days=60)
    # This is a lightweight digest; detailed time-window filtering is left to run reports.
    total_known_leads = len(events)
    sent = sum(1 for e in events.values() if int(e.get("sent_count", 0) or 0) > 0)
    replied = sum(1 for e in events.values() if bool(e.get("replied", False)))
    booked = sum(1 for e in events.values() if bool(e.get("booked", False)))
    won = sum(1 for e in events.values() if bool(e.get("won", False)))

    lines: List[str] = []
    lines.append("# PTN Smart Delegation — Weekly Summary")
    lines.append("")
    lines.append(f"Week (UTC): `{week}`")
    lines.append(f"Generated (UTC): `{utc_iso()}`")
    lines.append("")
    lines.append("## Funnel (lifetime snapshot)")
    lines.append(f"- leads_touched: {total_known_leads}")
    lines.append(f"- leads_sent: {sent}")
    lines.append(f"- leads_replied: {replied}")
    lines.append(f"- leads_booked: {booked}")
    lines.append(f"- leads_won: {won}")
    lines.append("")
    lines.append("## Notes")
    lines.append("- For a time-windowed funnel, use run reports under `.ptn_runtime/PTN_REPORTS/SMART_DELEGATION/`.")
    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return out_path


def cmd_digest(ptn_core: Path, *, week: str) -> int:
    w = week.strip() if week else iso_week()
    path = generate_weekly_digest(ptn_core, week=w)
    print(path)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="ptn_smart_delegation.py")
    ap.add_argument("--ptn-core", default="", help="Path to PTN_CORE (optional)")

    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("smoke", help="Validate config + environment (no send).")

    p_apply = sub.add_parser("apply", help="Run Smart Delegation loop (SMOKE then APPLY).")
    p_apply.add_argument("--stamp", default="", help="Override run stamp (optional)")
    p_apply.add_argument("--out-dir", default="", help="Override run dir (optional)")

    p_digest = sub.add_parser("digest", help="Generate weekly summary markdown.")
    p_digest.add_argument("--week", default="", help="ISO week like 2026-W03 (default: current UTC week)")

    args = ap.parse_args()
    ptn_core = detect_ptn_core(args.ptn_core)

    if args.cmd == "smoke":
        return cmd_smoke(ptn_core)
    if args.cmd == "apply":
        return cmd_apply(ptn_core, stamp=str(args.stamp or ""), out_dir=str(args.out_dir or "") or None)
    if args.cmd == "digest":
        return cmd_digest(ptn_core, week=str(args.week or ""))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
