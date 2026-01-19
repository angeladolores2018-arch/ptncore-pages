#!/usr/bin/env python3
import argparse
import json
import re
import sys
from typing import Any, Dict, List, Tuple


def _type_name(x: Any) -> str:
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "boolean"
    if isinstance(x, int) and not isinstance(x, bool):
        return "integer"
    if isinstance(x, float):
        return "number"
    if isinstance(x, str):
        return "string"
    if isinstance(x, list):
        return "array"
    if isinstance(x, dict):
        return "object"
    return type(x).__name__


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _err(errors: List[str], path: str, msg: str) -> None:
    errors.append(f"{path}: {msg}")


def validate(instance: Any, schema: Dict[str, Any], path: str, errors: List[str]) -> None:
    if not isinstance(schema, dict):
        _err(errors, path, "invalid schema (not an object)")
        return

    if "enum" in schema:
        allowed = schema.get("enum")
        if isinstance(allowed, list) and instance not in allowed:
            _err(errors, path, f"value not in enum: {instance!r}")
            return

    st = schema.get("type")
    if st is None:
        return

    if st == "object":
        if not isinstance(instance, dict):
            _err(errors, path, f"expected object, got {_type_name(instance)}")
            return
        req = schema.get("required", [])
        if isinstance(req, list):
            for k in req:
                if isinstance(k, str) and k not in instance:
                    _err(errors, path, f"missing required property: {k}")

        props = schema.get("properties", {})
        if not isinstance(props, dict):
            props = {}

        additional = schema.get("additionalProperties", True)
        if additional is False:
            allowed_keys = set(k for k in props.keys() if isinstance(k, str))
            for k in instance.keys():
                if k not in allowed_keys:
                    _err(errors, path, f"unexpected property: {k}")

        for k, v in instance.items():
            if k in props and isinstance(props.get(k), dict):
                validate(v, props[k], f"{path}.{k}" if path else k, errors)
        return

    if st == "array":
        if not isinstance(instance, list):
            _err(errors, path, f"expected array, got {_type_name(instance)}")
            return
        min_items = schema.get("minItems")
        if isinstance(min_items, int) and len(instance) < min_items:
            _err(errors, path, f"array has too few items: {len(instance)} < {min_items}")
        items = schema.get("items")
        if isinstance(items, dict):
            for i, v in enumerate(instance):
                validate(v, items, f"{path}[{i}]", errors)
        return

    if st == "string":
        if not isinstance(instance, str):
            _err(errors, path, f"expected string, got {_type_name(instance)}")
            return
        min_len = schema.get("minLength")
        if isinstance(min_len, int) and len(instance) < min_len:
            _err(errors, path, f"string shorter than minLength={min_len}")
        max_len = schema.get("maxLength")
        if isinstance(max_len, int) and len(instance) > max_len:
            _err(errors, path, f"string longer than maxLength={max_len}")
        pat = schema.get("pattern")
        if isinstance(pat, str):
            try:
                if re.match(pat, instance) is None:
                    _err(errors, path, f"string does not match pattern: {pat}")
            except re.error:
                _err(errors, path, "invalid regex pattern in schema")
        return

    if st == "boolean":
        if not isinstance(instance, bool):
            _err(errors, path, f"expected boolean, got {_type_name(instance)}")
        return

    if st == "integer":
        if not (isinstance(instance, int) and not isinstance(instance, bool)):
            _err(errors, path, f"expected integer, got {_type_name(instance)}")
            return
        minimum = schema.get("minimum")
        if isinstance(minimum, (int, float)) and instance < minimum:
            _err(errors, path, f"integer below minimum={minimum}")
        maximum = schema.get("maximum")
        if isinstance(maximum, (int, float)) and instance > maximum:
            _err(errors, path, f"integer above maximum={maximum}")
        return

    if st == "number":
        if not _is_number(instance):
            _err(errors, path, f"expected number, got {_type_name(instance)}")
            return
        minimum = schema.get("minimum")
        if isinstance(minimum, (int, float)) and instance < minimum:
            _err(errors, path, f"number below minimum={minimum}")
        maximum = schema.get("maximum")
        if isinstance(maximum, (int, float)) and instance > maximum:
            _err(errors, path, f"number above maximum={maximum}")
        return

    _err(errors, path, f"unsupported schema type: {st}")


def load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_one(schema: Dict[str, Any], instance: Any, origin: str, max_errors: int) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    validate(instance, schema, "", errors)
    if max_errors > 0 and len(errors) > max_errors:
        errors = errors[: max_errors] + [f"(truncated; {len(errors)} total errors)"]
    if errors:
        errors = [f"{origin} {e}" for e in errors]
    return (len(errors) == 0), errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Minimal JSON Schema validator (stdlib-only, limited features).")
    ap.add_argument("--schema", required=True, help="Path to JSON schema")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--json", dest="json_path", help="Path to JSON file")
    g.add_argument("--jsonl", dest="jsonl_path", help="Path to JSONL file (validate each line)")
    ap.add_argument("--max-errors", type=int, default=25, help="Maximum errors to print (0=all)")
    args = ap.parse_args()

    try:
        schema = load_json(args.schema)
    except Exception as e:
        print(f"[ERROR] failed to read schema: {args.schema}: {e}", file=sys.stderr)
        return 2

    all_errors: List[str] = []

    if args.json_path:
        try:
            instance = load_json(args.json_path)
        except Exception as e:
            print(f"[ERROR] failed to read json: {args.json_path}: {e}", file=sys.stderr)
            return 2
        ok, errs = validate_one(schema, instance, args.json_path, args.max_errors)
        all_errors.extend(errs)
        if ok:
            print(f"[OK] {args.json_path}")
            return 0

    if args.jsonl_path:
        try:
            with open(args.jsonl_path, "r", encoding="utf-8") as f:
                for i, line in enumerate(f, start=1):
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        instance = json.loads(s)
                    except Exception:
                        all_errors.append(f"{args.jsonl_path}:line:{i}: invalid_json")
                        continue
                    ok, errs = validate_one(schema, instance, f"{args.jsonl_path}:line:{i}", args.max_errors)
                    all_errors.extend(errs)
                    if not ok and args.max_errors > 0 and len(all_errors) >= args.max_errors:
                        break
        except Exception as e:
            print(f"[ERROR] failed to read jsonl: {args.jsonl_path}: {e}", file=sys.stderr)
            return 2
        if not all_errors:
            print(f"[OK] {args.jsonl_path}")
            return 0

    print("[INVALID]", file=sys.stderr)
    for e in all_errors[: args.max_errors if args.max_errors > 0 else None]:
        print(e, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

