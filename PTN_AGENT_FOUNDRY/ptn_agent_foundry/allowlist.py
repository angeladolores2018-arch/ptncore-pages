from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_ALLOWLIST: dict[str, Any] = {
    "tools": [
        "scan_rights",
        "list_packs",
        "foundry_status",
    ]
}


def load_allowlist(path: Path | None) -> dict[str, Any]:
    if not path:
        return DEFAULT_ALLOWLIST
    if not path.exists():
        return DEFAULT_ALLOWLIST
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return DEFAULT_ALLOWLIST
    tools = data.get("tools")
    if not isinstance(tools, list) or not all(isinstance(x, str) for x in tools):
        return DEFAULT_ALLOWLIST
    return {"tools": sorted(set(tools))}

