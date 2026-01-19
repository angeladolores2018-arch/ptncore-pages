from __future__ import annotations

from pathlib import Path
from typing import Any


def generate_apply_plan_text(*, ptn_core: Path, smoke_report: dict[str, Any], rights_report: dict[str, Any]) -> str:
    has_fastapi = bool(smoke_report.get("python", {}).get("fastapi_installed"))
    has_uvicorn = bool(smoke_report.get("python", {}).get("uvicorn_installed"))

    unknown_license = bool(rights_report.get("risk_flags", {}).get("unknown_license_present"))
    pii_detected = bool(rights_report.get("risk_flags", {}).get("pii_detected"))

    lines: list[str] = []
    lines.append("ATHENA AGENT FOUNDRY — APPLY PLAN (NO-DELETE)")
    lines.append(f"PTN_CORE: {ptn_core}")
    lines.append("")

    lines.append("1) Tool Server (FastAPI) — local, audited, allowlisted")
    if not (has_fastapi and has_uvicorn):
        lines.append("  - Install dependencies:")
        lines.append("      python3 -m pip install -r PTN_AGENT_FOUNDRY/requirements.txt")
    lines.append("  - Set token (bearer auth):")
    lines.append('      export PTN_TOOL_SERVER_TOKEN="change-me"')
    lines.append("  - Start server (binds to 127.0.0.1 only):")
    lines.append("      python3 PTN_AGENT_FOUNDRY/agent_cli.py serve --port 8711")
    lines.append("")

    lines.append("2) Data governance — rights + PII (manifest-driven)")
    lines.append("  - Maintain manifest entries in:")
    lines.append("      PTN_AGENT_FOUNDRY/data/manifest/manifest.jsonl")
    lines.append("  - Run scanner (writes REPORT.json):")
    lines.append("      python3 PTN_AGENT_FOUNDRY/scan_rights.py")
    if unknown_license:
        lines.append("  - RISK: Unknown license detected. Resolve before using data for training/distribution.")
    if pii_detected:
        lines.append("  - RISK: Potential PII patterns detected. Confirm consent + handling before use.")
    lines.append("")

    lines.append("3) Money wedge — deployable automation packs (n8n templates)")
    lines.append("  - Packs live in: PTN_AGENT_FOUNDRY/packs/n8n/")
    lines.append("  - Suggested bundle pricing (template):")
    lines.append("      Private Agent + Automation Pack + Data Governance = $1,500–$7,500 setup + $250–$2,000/mo")
    lines.append("")

    lines.append("4) Trust primitives — audit + policy")
    lines.append("  - Tool allowlist policy:")
    lines.append("      PTN_AGENT_FOUNDRY/policies/allowlist.json")
    lines.append("  - Audit log (JSONL):")
    lines.append("      PTN_AGENT_FOUNDRY/audit/audit.jsonl")
    lines.append("")

    lines.append("5) Next actions")
    lines.append("  - Add real tools behind the allowlist (no shell execution).")
    lines.append("  - Add CI-friendly offline tests for every new tool.")
    lines.append("  - Ship one paid wedge pack with a concrete SLA and onboarding checklist.")
    lines.append("")

    return "\n".join(lines) + "\n"

