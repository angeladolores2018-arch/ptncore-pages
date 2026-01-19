#!/usr/bin/env python3
"""
PTN KPI updater (stdlib-only).

Reads an events JSONL log and writes a KPI snapshot JSON:
- offers_sent
- replies
- calls_booked
- paid_orders
- revenue_usd
"""

import argparse
import json
import time
from typing import Any, Dict, Iterable


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def utc_day() -> str:
    return time.strftime("%Y%m%d", time.gmtime())


def iter_jsonl(path: str) -> Iterable[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            if isinstance(obj, dict):
                yield obj


def _fnum(x: Any) -> float:
    try:
        v = float(str(x or "0").strip())
        return v if v >= 0 else 0.0
    except Exception:
        return 0.0


def compute_kpis(events: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    offers_sent = 0
    replies = 0
    calls_booked = 0
    paid_orders = 0
    revenue_usd = 0.0

    for e in events:
        action = str(e.get("action", "") or "")
        if action == "mark_sent":
            offers_sent += 1
        elif action == "mark_reply":
            replies += 1
        elif action == "mark_booked":
            calls_booked += 1
        elif action in ("mark_paid", "mark_won"):
            paid_orders += 1
            revenue_usd += _fnum(e.get("value_estimate_usd", e.get("value_usd", 0)))

    return {
        "offers_sent": offers_sent,
        "replies": replies,
        "calls_booked": calls_booked,
        "paid_orders": paid_orders,
        "revenue_usd": round(revenue_usd, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True, help="Path to events JSONL (e.g., PTN_LEADS/leads_YYYYMMDD.jsonl)")
    ap.add_argument("--out", required=True, help="Path to KPI.json output")
    ap.add_argument("--day", default="", help="UTC day YYYYMMDD (optional)")
    ap.add_argument("--timestamp-utc", default="", help="UTC timestamp (optional)")
    ap.add_argument("--notes", default="", help="Optional notes")
    args = ap.parse_args()

    day = (args.day or "").strip() or utc_day()
    ts = (args.timestamp_utc or "").strip() or utc_iso()

    kpis = compute_kpis(iter_jsonl(args.events))
    out = {
        "timestamp_utc": ts,
        "day": day,
        **kpis,
        "notes": args.notes,
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
