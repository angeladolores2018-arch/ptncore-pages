from __future__ import annotations

import os
from pathlib import Path


def utc_stamp() -> str:
    # Format: 20260118T091700Z
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def find_ptn_core() -> Path:
    # Resolution order:
    # 1) PTN_ROOT env
    # 2) /Volumes/ssd4tb
    # 3) any /Volumes/* containing PTN_CORE
    # 4) HOME
    # 5) CWD
    ptn_root = os.environ.get("PTN_ROOT")
    if ptn_root:
        root = Path(ptn_root).expanduser().resolve()
        if (root / "PTN_CORE").is_dir():
            return (root / "PTN_CORE").resolve()
        if root.name == "PTN_CORE" and root.is_dir():
            return root

    ssd = Path("/Volumes/ssd4tb")
    if (ssd / "PTN_CORE").is_dir():
        return (ssd / "PTN_CORE").resolve()

    volumes = Path("/Volumes")
    if volumes.is_dir():
        for vol in sorted(volumes.iterdir()):
            if (vol / "PTN_CORE").is_dir():
                return (vol / "PTN_CORE").resolve()

    home = Path.home()
    if (home / "PTN_CORE").is_dir():
        return (home / "PTN_CORE").resolve()

    cwd = Path.cwd().resolve()
    if (cwd / "PTN_CORE").is_dir():
        return (cwd / "PTN_CORE").resolve()
    if "PTN_CORE" in cwd.parts:
        idx = cwd.parts.index("PTN_CORE")
        return Path(*cwd.parts[: idx + 1]).resolve()

    raise FileNotFoundError("Could not locate PTN_CORE (set PTN_ROOT or run from a machine containing PTN_CORE).")


def default_report_root(ptn_core: Path) -> Path:
    return ptn_core / ".ptn_runtime" / "PTN_REPORTS" / "ATHENA_AGENT_FOUNDRY"


def ensure_report_dir(ptn_core: Path, report_dir: str | None) -> Path:
    if report_dir:
        rd = Path(report_dir).expanduser().resolve()
    else:
        rd = default_report_root(ptn_core) / utc_stamp()
    rd.mkdir(parents=True, exist_ok=True)
    return rd

