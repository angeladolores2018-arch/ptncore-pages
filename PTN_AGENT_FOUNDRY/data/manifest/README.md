# Data Manifest

This folder defines a minimal dataset manifest used for governance checks.

- Schema: `schema.json`
- Data: `manifest.jsonl` (one JSON object per line)

Required fields (MVP):

- `id` (string)
- `source` (string)
- `license` (string, SPDX-ish; use `"proprietary"` for internal assets)
- `consent` (string; e.g. `"explicit"`, `"implicit"`, `"none"`)
- `pii` (object; include `contains_pii` boolean and optional `types`)
- `usage_scope` (array of strings; e.g. `"automation"`, `"training"`, `"distribution"`)

