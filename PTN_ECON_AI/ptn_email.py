#!/usr/bin/env python3
"""
PTN Email Utilities (stdlib-only).

Supports:
- SendGrid v3 mail/send
- SMTP (STARTTLS or SMTP_SSL)

No secrets are ever printed; only short fingerprints may be logged by callers.
"""

from __future__ import annotations

import base64
import email.message
import mimetypes
import smtplib
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class EmailAttachment:
    filename: str
    content_bytes: bytes
    mime_type: str = ""


def http_post_json(url: str, *, headers: Dict[str, str], payload: Dict[str, Any], timeout_s: float = 20.0) -> Tuple[int, bytes]:
    import json

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return int(resp.status), resp.read()
    except urllib.error.HTTPError as e:
        return int(getattr(e, "code", 0) or 0), e.read() if hasattr(e, "read") else b""


def _guess_mime_type(filename: str, fallback: str = "application/octet-stream") -> str:
    mt, _ = mimetypes.guess_type(filename)
    return mt or fallback


def send_email_sendgrid(
    *,
    api_key: str,
    from_email: str,
    from_name: str,
    reply_to: str,
    to_email: str,
    subject: str,
    body_text: str,
    headers: Optional[Dict[str, str]] = None,
    attachments: Optional[List[EmailAttachment]] = None,
) -> Tuple[bool, str]:
    if not api_key:
        return False, "sendgrid_error:missing_api_key"

    payload: Dict[str, Any] = {
        "personalizations": [{"to": [{"email": to_email}]}],
        "from": {"email": from_email, "name": from_name} if from_name else {"email": from_email},
        "subject": subject,
        "content": [{"type": "text/plain", "value": body_text}],
    }
    if reply_to:
        payload["reply_to"] = {"email": reply_to}
    if headers:
        payload["headers"] = dict(headers)
    if attachments:
        sg_attachments = []
        for att in attachments:
            mime_type = att.mime_type or _guess_mime_type(att.filename)
            sg_attachments.append(
                {
                    "content": base64.b64encode(att.content_bytes).decode("ascii"),
                    "type": mime_type,
                    "filename": att.filename,
                    "disposition": "attachment",
                }
            )
        payload["attachments"] = sg_attachments

    status, resp_body = http_post_json(
        "https://api.sendgrid.com/v3/mail/send",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        payload=payload,
        timeout_s=20.0,
    )
    if status in (200, 202):
        return True, f"sendgrid:{status}"
    return False, f"sendgrid_error:{status}:{resp_body[:300].decode('utf-8', errors='ignore')}"


def send_email_smtp(
    *,
    host: str,
    port: int,
    username: str,
    password: str,
    use_starttls: bool,
    from_email: str,
    from_name: str,
    reply_to: str,
    to_email: str,
    subject: str,
    body_text: str,
    headers: Optional[Dict[str, str]] = None,
    attachments: Optional[List[EmailAttachment]] = None,
) -> Tuple[bool, str]:
    msg = email.message.EmailMessage()
    msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    if headers:
        for k, v in headers.items():
            if v:
                msg[k] = v
    msg.set_content(body_text)

    for att in attachments or []:
        mime_type = att.mime_type or _guess_mime_type(att.filename)
        maintype, subtype = (mime_type.split("/", 1) + ["octet-stream"])[:2]
        msg.add_attachment(att.content_bytes, maintype=maintype, subtype=subtype, filename=att.filename)

    context = ssl.create_default_context()
    try:
        if use_starttls:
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

