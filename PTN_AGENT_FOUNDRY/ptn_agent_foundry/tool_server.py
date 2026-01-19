from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from .allowlist import load_allowlist
from .audit import AuditLogger, now_ms
from .rights_scanner import scan_manifest_and_write_report


def _list_packs(ptn_core: Path) -> dict[str, Any]:
    packs_dir = ptn_core / "PTN_AGENT_FOUNDRY" / "packs"
    out: list[str] = []
    if packs_dir.is_dir():
        for p in sorted(packs_dir.rglob("*")):
            if p.is_dir() and (p / "README.md").exists():
                out.append(str(p.relative_to(packs_dir)))
    return {"packs_root": str(packs_dir), "packs": out}


def _foundry_status(ptn_core: Path) -> dict[str, Any]:
    foundry = ptn_core / "PTN_AGENT_FOUNDRY"
    return {
        "ptn_core": str(ptn_core),
        "foundry": str(foundry),
        "manifest": str(foundry / "data" / "manifest" / "manifest.jsonl"),
        "allowlist": str(foundry / "policies" / "allowlist.json"),
        "audit_log": str(foundry / "audit" / "audit.jsonl"),
    }


def _build_tools(ptn_core: Path) -> dict[str, Callable[[dict[str, Any]], dict[str, Any]]]:
    def scan_rights(args: dict[str, Any]) -> dict[str, Any]:
        out_path = Path(args.get("out_path") or (ptn_core / "PTN_AGENT_FOUNDRY" / "audit" / "last_rights_report.json"))
        manifest = args.get("manifest_path")
        report = scan_manifest_and_write_report(
            ptn_core=ptn_core,
            manifest_path=Path(manifest) if manifest else None,
            out_path=out_path,
        )
        return {"ok": True, "report_path": str(out_path), "report": report}

    def list_packs(_args: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, **_list_packs(ptn_core)}

    def foundry_status(_args: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, **_foundry_status(ptn_core)}

    return {
        "scan_rights": scan_rights,
        "list_packs": list_packs,
        "foundry_status": foundry_status,
    }


def create_app(*, ptn_core: Path, bearer_token: str, allowlist_path: Path, audit_log_path: Path):
    # Lazy import: tests can run offline without FastAPI installed.
    try:
        from fastapi import FastAPI, HTTPException, Request  # type: ignore
        from fastapi.responses import JSONResponse  # type: ignore
    except Exception as e:
        raise RuntimeError(
            "FastAPI is not installed. Install: python3 -m pip install -r PTN_AGENT_FOUNDRY/requirements.txt"
        ) from e

    allow = load_allowlist(allowlist_path)
    allowed_tools = set(allow.get("tools", []))
    tools = _build_tools(ptn_core)
    audit = AuditLogger(audit_log_path)

    app = FastAPI(title="PTN Tool Server", version="0.1")

    def require_auth(req: Request) -> None:
        auth = req.headers.get("authorization") or ""
        if not auth.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="missing_bearer_token")
        token = auth.split(" ", 1)[1].strip()
        if token != bearer_token:
            raise HTTPException(status_code=403, detail="invalid_token")

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.get("/tools")
    async def list_tools(req: Request):
        require_auth(req)
        return {"tools": sorted(allowed_tools)}

    @app.post("/invoke")
    async def invoke(req: Request):
        t0 = now_ms()
        tool = None
        ok = False
        detail: str | None = None
        try:
            require_auth(req)
            payload = await req.json()
            if not isinstance(payload, dict):
                raise HTTPException(status_code=400, detail="payload_not_object")
            tool = payload.get("tool")
            args = payload.get("args") or {}
            if not isinstance(tool, str) or not tool:
                raise HTTPException(status_code=400, detail="missing_tool")
            if tool not in allowed_tools:
                raise HTTPException(status_code=403, detail="tool_not_allowed")
            if tool not in tools:
                raise HTTPException(status_code=404, detail="tool_not_found")
            if not isinstance(args, dict):
                raise HTTPException(status_code=400, detail="args_not_object")
            result = tools[tool](args)
            ok = True
            return result
        except HTTPException as e:
            detail = str(e.detail)
            return JSONResponse(status_code=e.status_code, content={"ok": False, "error": detail})
        except Exception as e:
            detail = str(e)
            return JSONResponse(status_code=500, content={"ok": False, "error": "internal_error"})
        finally:
            audit.log(
                {
                    "ms": now_ms(),
                    "duration_ms": max(0, now_ms() - t0),
                    "path": str(req.url.path),
                    "client": getattr(req.client, "host", None),
                    "tool": tool,
                    "ok": ok,
                    "detail": detail,
                }
            )

    @app.get("/allowlist")
    async def get_allowlist(req: Request):
        require_auth(req)
        return {"allowlist_path": str(allowlist_path), "allowlist": allow}

    return app

