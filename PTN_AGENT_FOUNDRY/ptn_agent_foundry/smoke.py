from __future__ import annotations

import json
import platform
import sys
from pathlib import Path
from typing import Any


def _try_import(name: str) -> bool:
    try:
        __import__(name)
        return True
    except Exception:
        return False


def _count_jsonl_entries(path: Path) -> tuple[int, int]:
    if not path.exists():
        return 0, 0
    entries = 0
    parse_errors = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        entries += 1
        try:
            json.loads(raw)
        except Exception:
            parse_errors += 1
    return entries, parse_errors


def run_smoke(*, ptn_core: Path) -> dict[str, Any]:
    foundry_dir = ptn_core / "PTN_AGENT_FOUNDRY"
    manifest_path = foundry_dir / "data" / "manifest" / "manifest.jsonl"
    entries, parse_errors = _count_jsonl_entries(manifest_path)

    report: dict[str, Any] = {
        "python": {
            "version": sys.version.split()[0],
            "platform": platform.platform(),
            "fastapi_installed": _try_import("fastapi"),
            "uvicorn_installed": _try_import("uvicorn"),
        },
        "foundry": {
            "foundry_dir": str(foundry_dir),
            "has_policies": (foundry_dir / "policies").is_dir(),
            "has_evals": (foundry_dir / "evals").is_dir(),
            "has_packs": (foundry_dir / "packs").is_dir(),
        },
        "data_governance": {
            "manifest_path": str(manifest_path),
            "manifest_entries": entries,
            "manifest_parse_errors": parse_errors,
        },
    }
    return report

