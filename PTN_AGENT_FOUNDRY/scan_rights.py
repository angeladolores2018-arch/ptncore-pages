#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

from ptn_agent_foundry.paths import ensure_report_dir, find_ptn_core  # noqa: E402
from ptn_agent_foundry.rights_scanner import scan_manifest_and_write_report  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="scan_rights.py", add_help=True)
    p.add_argument("--manifest", default=None, help="Path to manifest.jsonl (default: PTN_AGENT_FOUNDRY/data/manifest/manifest.jsonl)")
    p.add_argument("--out", default=None, help="Output REPORT.json path (default: report dir)")
    p.add_argument("--report-dir", default=None, help="Optional report dir (default: .ptn_runtime/PTN_REPORTS/ATHENA_AGENT_FOUNDRY/<UTCSTAMP>)")
    return p


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    ptn_core = find_ptn_core()
    report_dir = ensure_report_dir(ptn_core, args.report_dir)
    out_path = Path(args.out) if args.out else report_dir / "DATA_GOVERNANCE" / "REPORT.json"

    report = scan_manifest_and_write_report(
        ptn_core=ptn_core,
        manifest_path=Path(args.manifest) if args.manifest else None,
        out_path=out_path,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    print(f"Wrote: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

