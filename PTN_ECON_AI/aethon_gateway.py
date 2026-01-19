#!/usr/bin/env python3
"""
PTN AETHON Gateway discovery + config (stdlib-only).

Goal:
- Discover a local gateway base (127.0.0.1:5680-5689).
- Discover a preferred POST endpoint for "pack" generation using:
  1) /openapi.json (preferred)
  2) Probing candidate paths (read-only GET to detect 404 vs 405/etc.)
- Persist a config at:
  PTN_CORE/.ptn_runtime/PTN_CONFIG/aethon_gateway.json

Config keys (required by consumers):
- base
- preferred_pack_path
- post_paths
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_PORTS = list(range(5680, 5690))
DEFAULT_CANDIDATE_POST_PATHS = [
    "/pack",
    "/ptn",
    "/v1/pack",
    "/v1/ptn",
    "/api/pack",
    "/api/ptn",
    "/generate",
    "/generate_pack",
]


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _http_status(url: str, *, timeout_s: float = 1.5, method: str = "GET") -> int:
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310 - local loopback only
            return int(getattr(resp, "status", 200) or 200)
    except urllib.error.HTTPError as e:
        return int(e.code or 0)
    except Exception:
        return 0


def _fetch_json(url: str, *, timeout_s: float = 2.0) -> Optional[Dict[str, Any]]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310 - local loopback only
            raw = resp.read()
        obj = json.loads(raw.decode("utf-8", errors="replace"))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _score_post_path(path: str) -> Tuple[int, int]:
    p = (path or "").strip().lower()
    score = 0
    if "pack" in p:
        score += 100
    if "ptn" in p:
        score += 40
    if "generate" in p:
        score += 10
    if p.endswith("/pack"):
        score += 5
    if "health" in p:
        score -= 200
    return (score, -len(p))


def extract_post_paths_from_openapi(spec: Dict[str, Any]) -> List[str]:
    paths = spec.get("paths")
    if not isinstance(paths, dict):
        return []
    out: List[str] = []
    for path, methods in paths.items():
        if not isinstance(path, str) or not path.startswith("/"):
            continue
        if not isinstance(methods, dict):
            continue
        if "post" in {str(k).lower() for k in methods.keys()}:
            out.append(path)
    out = sorted(set(out), key=lambda p: _score_post_path(p), reverse=True)
    return out


def _probe_post_paths(base: str, candidates: List[str], *, timeout_s: float = 1.5) -> List[str]:
    found: List[str] = []
    for path in candidates:
        if not isinstance(path, str) or not path.startswith("/"):
            continue
        code = _http_status(f"{base.rstrip('/')}{path}", timeout_s=timeout_s, method="GET")
        # 404 is a strong "not found". Anything else suggests the route exists (even if method differs).
        if code and code != 404:
            found.append(path)
    return sorted(set(found), key=lambda p: _score_post_path(p), reverse=True)


def discover_gateway(*, ports: List[int] | None = None) -> Dict[str, Any]:
    ports = ports or DEFAULT_PORTS
    for port in ports:
        base = f"http://127.0.0.1:{int(port)}"

        # Fast connectivity check: if /openapi.json can't connect at all, skip.
        openapi_status = _http_status(f"{base}/openapi.json", timeout_s=1.0, method="GET")
        if openapi_status == 0:
            continue

        spec = _fetch_json(f"{base}/openapi.json", timeout_s=2.0) if openapi_status == 200 else None
        if spec:
            post_paths = extract_post_paths_from_openapi(spec)
            preferred = post_paths[0] if post_paths else ""
            if preferred:
                return {
                    "base": base,
                    "preferred_pack_path": preferred,
                    "post_paths": post_paths,
                    "discovered_at_utc": utc_iso(),
                    "source": "openapi",
                    "openapi_url": f"{base}/openapi.json",
                }

        post_paths = _probe_post_paths(base, DEFAULT_CANDIDATE_POST_PATHS, timeout_s=1.0)
        preferred = post_paths[0] if post_paths else ""
        if preferred:
            return {
                "base": base,
                "preferred_pack_path": preferred,
                "post_paths": post_paths,
                "discovered_at_utc": utc_iso(),
                "source": "probe",
                "openapi_url": f"{base}/openapi.json",
            }

    return {
        "base": "",
        "preferred_pack_path": "",
        "post_paths": [],
        "discovered_at_utc": utc_iso(),
        "source": "none",
        "openapi_url": "",
    }


def default_ptn_core() -> Path:
    # File is PTN_CORE/PTN_ECON_AI/aethon_gateway.py
    return Path(__file__).resolve().parents[1]


def default_config_path(ptn_core: Path) -> Path:
    return ptn_core / ".ptn_runtime" / "PTN_CONFIG" / "aethon_gateway.json"


def load_config(path: Path) -> Dict[str, Any]:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def validate_config(obj: Dict[str, Any]) -> List[str]:
    issues: List[str] = []
    base = str(obj.get("base", "") or "").strip()
    preferred = str(obj.get("preferred_pack_path", "") or "").strip()
    post_paths = obj.get("post_paths")

    if not base:
        issues.append("missing_base")
    elif not (base.startswith("http://") or base.startswith("https://")):
        issues.append("invalid_base_scheme")

    if not preferred:
        issues.append("missing_preferred_pack_path")
    elif not preferred.startswith("/"):
        issues.append("preferred_pack_path_must_start_with_slash")

    if not isinstance(post_paths, list):
        issues.append("post_paths_not_list")
    else:
        bad = [p for p in post_paths if not isinstance(p, str) or not p.strip() or not p.startswith("/")]
        if bad:
            issues.append("post_paths_invalid_entries")

    return issues


def write_config(obj: Dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_config(*, ptn_core: Path, config_path: Path, allow_discover: bool) -> Dict[str, Any]:
    if config_path.is_file():
        obj = load_config(config_path)
        return obj
    if not allow_discover:
        return {}
    obj = discover_gateway()
    # Only persist when we discovered a usable endpoint.
    if str(obj.get("base", "") or "").strip() and str(obj.get("preferred_pack_path", "") or "").strip():
        write_config(obj, config_path)
    return obj


def _print_result(obj: Dict[str, Any], *, fmt: str) -> None:
    base = str(obj.get("base", "") or "")
    preferred = str(obj.get("preferred_pack_path", "") or "")
    source = str(obj.get("source", "") or "")
    pack_url = f"{base.rstrip('/')}{preferred}" if (base and preferred) else ""
    if fmt == "tsv":
        print(f"{base}\t{preferred}\t{source}\t{pack_url}")
    else:
        out = dict(obj)
        out["pack_url"] = pack_url
        print(json.dumps(out, ensure_ascii=False, indent=2))


def main() -> int:
    ap = argparse.ArgumentParser(prog="aethon_gateway.py")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_discover = sub.add_parser("discover", help="Discover gateway and persist config (if found).")
    p_discover.add_argument("--ptn-core", default="", help="Path to PTN_CORE (optional).")
    p_discover.add_argument("--config", default="", help="Config path override (optional).")
    p_discover.add_argument("--format", default="json", choices=["json", "tsv"], help="Output format.")

    p_resolve = sub.add_parser("resolve", help="Load config; discover if missing; print resolved info.")
    p_resolve.add_argument("--ptn-core", default="", help="Path to PTN_CORE (optional).")
    p_resolve.add_argument("--config", default="", help="Config path override (optional).")
    p_resolve.add_argument("--no-discover", action="store_true", help="Do not discover; only load config.")
    p_resolve.add_argument("--format", default="json", choices=["json", "tsv"], help="Output format.")

    p_smoke = sub.add_parser("smoke", help="Validate config (fails if preferred_pack_path is empty).")
    p_smoke.add_argument("--ptn-core", default="", help="Path to PTN_CORE (optional).")
    p_smoke.add_argument("--config", default="", help="Config path override (optional).")

    args = ap.parse_args()

    ptn_core = Path(args.ptn_core).expanduser().resolve() if getattr(args, "ptn_core", "") else default_ptn_core()
    config_path = Path(args.config).expanduser().resolve() if getattr(args, "config", "") else default_config_path(ptn_core)

    if args.cmd == "discover":
        obj = discover_gateway()
        if str(obj.get("base", "") or "").strip() and str(obj.get("preferred_pack_path", "") or "").strip():
            write_config(obj, config_path)
            _print_result(obj, fmt=args.format)
            return 0
        _print_result(obj, fmt=args.format)
        return 3

    if args.cmd == "resolve":
        obj = resolve_config(ptn_core=ptn_core, config_path=config_path, allow_discover=not args.no_discover)
        _print_result(obj, fmt=args.format)
        return 0

    if args.cmd == "smoke":
        if not config_path.is_file():
            print("ERROR: aethon_gateway config missing", file=os.sys.stderr)
            print(f"config_path={config_path}", file=os.sys.stderr)
            return 2
        obj = load_config(config_path)
        issues = validate_config(obj)
        if issues:
            print("ERROR: aethon_gateway config invalid", file=os.sys.stderr)
            print(f"config_path={config_path}", file=os.sys.stderr)
            print("issues=" + ";".join(issues), file=os.sys.stderr)
            return 3
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())

