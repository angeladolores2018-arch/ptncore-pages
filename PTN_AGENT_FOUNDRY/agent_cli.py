#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

from ptn_agent_foundry.paths import (  # noqa: E402
    ensure_report_dir,
    find_ptn_core,
    utc_stamp,
)
from ptn_agent_foundry.plan import generate_apply_plan_text  # noqa: E402
from ptn_agent_foundry.rights_scanner import scan_manifest_and_write_report  # noqa: E402
from ptn_agent_foundry.smoke import run_smoke  # noqa: E402


def cmd_smoke(args: argparse.Namespace) -> int:
    ptn_core = find_ptn_core()
    report_dir = ensure_report_dir(ptn_core, args.report_dir)

    smoke_report = run_smoke(ptn_core=ptn_core)
    (report_dir / "SMOKE_REPORT.json").write_text(
        json.dumps(smoke_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    summary_lines = [
        "ATHENA AGENT FOUNDRY — SMOKE",
        f"UTC: {utc_stamp()}",
        f"PTN_CORE: {ptn_core}",
        f"Report dir: {report_dir}",
        "",
        f"Python: {smoke_report.get('python', {}).get('version', 'unknown')}",
        f"FastAPI installed: {smoke_report.get('python', {}).get('fastapi_installed', False)}",
        f"Uvicorn installed: {smoke_report.get('python', {}).get('uvicorn_installed', False)}",
        "",
        "Manifest:",
        f"  path: {smoke_report.get('data_governance', {}).get('manifest_path', 'n/a')}",
        f"  entries: {smoke_report.get('data_governance', {}).get('manifest_entries', 'n/a')}",
        f"  parse_errors: {smoke_report.get('data_governance', {}).get('manifest_parse_errors', 'n/a')}",
        "",
    ]
    (report_dir / "SUMMARY.txt").write_text("\n".join(summary_lines), encoding="utf-8")

    print("\n".join(summary_lines))
    print(f"Wrote: {report_dir / 'SUMMARY.txt'}")
    print(f"Wrote: {report_dir / 'SMOKE_REPORT.json'}")
    return 0


def cmd_run_plan(args: argparse.Namespace) -> int:
    ptn_core = find_ptn_core()
    report_dir = ensure_report_dir(ptn_core, args.report_dir)

    smoke_report = run_smoke(ptn_core=ptn_core)
    rights_report = scan_manifest_and_write_report(
        ptn_core=ptn_core,
        manifest_path=None,
        out_path=report_dir / "DATA_GOVERNANCE" / "REPORT.json",
    )

    apply_plan_path = report_dir / "APPLY_PLAN.txt"
    apply_plan_text = generate_apply_plan_text(
        ptn_core=ptn_core,
        smoke_report=smoke_report,
        rights_report=rights_report,
    )
    apply_plan_path.write_text(apply_plan_text, encoding="utf-8")

    report_json = {
        "utc": utc_stamp(),
        "ptn_core": str(ptn_core),
        "report_dir": str(report_dir),
        "smoke_report_path": str(report_dir / "SMOKE_REPORT.json"),
        "rights_report_path": str(report_dir / "DATA_GOVERNANCE" / "REPORT.json"),
        "apply_plan_path": str(apply_plan_path),
        "smoke": smoke_report,
        "rights": rights_report,
    }
    (report_dir / "REPORT.json").write_text(
        json.dumps(report_json, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    (report_dir / "SMOKE_REPORT.json").write_text(
        json.dumps(smoke_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print("ATHENA AGENT FOUNDRY — APPLY (plan-only; NO destructive commands executed)")
    print(f"Report dir: {report_dir}")
    print(f"Wrote: {report_dir / 'REPORT.json'}")
    print(f"Wrote: {report_dir / 'DATA_GOVERNANCE' / 'REPORT.json'}")
    print(f"Wrote: {apply_plan_path}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    ptn_core = find_ptn_core()
    foundry_dir = ptn_core / "PTN_AGENT_FOUNDRY"
    audit_log = foundry_dir / "audit" / "audit.jsonl"
    token_set = bool(os.environ.get("PTN_TOOL_SERVER_TOKEN"))

    print("PTN Agent Foundry — status")
    print(f"PTN_CORE: {ptn_core}")
    print(f"Foundry: {foundry_dir}")
    print(f"Audit log: {audit_log} ({'exists' if audit_log.exists() else 'missing'})")
    print(f"PTN_TOOL_SERVER_TOKEN set: {token_set}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    token = os.environ.get("PTN_TOOL_SERVER_TOKEN")
    if not token:
        print("ERROR: PTN_TOOL_SERVER_TOKEN is required for bearer auth.")
        return 2

    try:
        import uvicorn  # type: ignore
    except Exception:
        print("ERROR: uvicorn is not installed. Install: python3 -m pip install -r PTN_AGENT_FOUNDRY/requirements.txt")
        return 2

    from ptn_agent_foundry.tool_server import create_app  # lazy import

    ptn_core = find_ptn_core()
    foundry_dir = ptn_core / "PTN_AGENT_FOUNDRY"
    allowlist_path = Path(args.allowlist) if args.allowlist else foundry_dir / "policies" / "allowlist.json"
    audit_log_path = Path(args.audit_log) if args.audit_log else foundry_dir / "audit" / "audit.jsonl"

    app = create_app(
        ptn_core=ptn_core,
        bearer_token=token,
        allowlist_path=allowlist_path,
        audit_log_path=audit_log_path,
    )

    print("PTN Tool Server (FastAPI)")
    print(f"Bind: http://{args.host}:{args.port}")
    print(f"Allowlist: {allowlist_path}")
    print(f"Audit log: {audit_log_path}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agent_cli.py", add_help=True)
    sub = p.add_subparsers(dest="cmd", required=True)

    s_smoke = sub.add_parser("smoke", help="Offline smoke checks + report")
    s_smoke.add_argument("--report-dir", default=None, help="Optional report dir path")
    s_smoke.set_defaults(func=cmd_smoke)

    s_serve = sub.add_parser("serve", help="Run local Tool Server (FastAPI)")
    s_serve.add_argument("--host", default="127.0.0.1")
    s_serve.add_argument("--port", type=int, default=8711)
    s_serve.add_argument("--allowlist", default=None)
    s_serve.add_argument("--audit-log", default=None)
    s_serve.set_defaults(func=cmd_serve)

    s_plan = sub.add_parser("run-plan", help="Generate APPLY plan + governance report (NO-DELETE)")
    s_plan.add_argument("--report-dir", default=None, help="Optional report dir path")
    s_plan.set_defaults(func=cmd_run_plan)

    s_status = sub.add_parser("status", help="Show Foundry status")
    s_status.set_defaults(func=cmd_status)

    return p


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

