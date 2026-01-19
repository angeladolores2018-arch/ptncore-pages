from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .paths import utc_stamp


KNOWN_LICENSES = {
    "proprietary",
    "mit",
    "apache-2.0",
    "bsd-3-clause",
    "cc0-1.0",
    "cc-by-4.0",
    "cc-by-sa-4.0",
    "gpl-3.0",
    "lgpl-3.0",
}


EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def _iter_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            for s in _iter_strings(v):
                yield s
    elif isinstance(value, list):
        for v in value:
            for s in _iter_strings(v):
                yield s


def _detect_pii_strings(entry: dict[str, Any]) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for s in _iter_strings(entry):
        if EMAIL_RE.search(s):
            hits.append({"type": "email", "sample": EMAIL_RE.search(s).group(0)})
        if SSN_RE.search(s):
            hits.append({"type": "ssn", "sample": SSN_RE.search(s).group(0)})
        if PHONE_RE.search(s):
            # Avoid treating years or short numeric strings as phones; keep as best-effort.
            sample = PHONE_RE.search(s).group(0)
            if len(re.sub(r"\D", "", sample)) >= 10:
                hits.append({"type": "phone", "sample": sample})
    return hits


@dataclass
class RightsScanResult:
    report: dict[str, Any]


def scan_manifest(manifest_path: Path) -> RightsScanResult:
    total = 0
    parse_errors = 0
    unknown_license = 0
    pii_hits = 0
    pii_declared_entries = 0
    findings: list[dict[str, Any]] = []

    for idx, raw in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        total += 1
        try:
            entry = json.loads(raw)
        except Exception as e:
            parse_errors += 1
            findings.append({"line": idx, "type": "parse_error", "message": str(e)})
            continue
        if not isinstance(entry, dict):
            parse_errors += 1
            findings.append({"line": idx, "type": "parse_error", "message": "entry_not_object"})
            continue

        lic = str(entry.get("license", "")).strip().lower()
        if not lic or lic not in KNOWN_LICENSES:
            unknown_license += 1
            findings.append({"line": idx, "type": "unknown_license", "license": entry.get("license")})

        pii = _detect_pii_strings(entry)
        if pii:
            pii_hits += len(pii)
            findings.append({"line": idx, "type": "pii_pattern", "hits": pii})

        pii_decl = entry.get("pii")
        if isinstance(pii_decl, dict) and pii_decl.get("contains_pii") is True:
            pii_declared_entries += 1
            findings.append({"line": idx, "type": "pii_declared", "pii": pii_decl})

    report = {
        "utc": utc_stamp(),
        "manifest_path": str(manifest_path),
        "counts": {
            "entries": total,
            "parse_errors": parse_errors,
            "unknown_license_entries": unknown_license,
            "pii_pattern_hits": pii_hits,
            "pii_declared_entries": pii_declared_entries,
        },
        "risk_flags": {
            "unknown_license_present": unknown_license > 0,
            "pii_detected": (pii_hits > 0) or (pii_declared_entries > 0),
            "parse_errors_present": parse_errors > 0,
        },
        "findings": findings[:2000],
    }
    return RightsScanResult(report=report)


def scan_manifest_and_write_report(*, ptn_core: Path, manifest_path: Path | None, out_path: Path) -> dict[str, Any]:
    foundry_dir = ptn_core / "PTN_AGENT_FOUNDRY"
    mp = manifest_path or (foundry_dir / "data" / "manifest" / "manifest.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = scan_manifest(mp)
    out_path.write_text(json.dumps(result.report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result.report
