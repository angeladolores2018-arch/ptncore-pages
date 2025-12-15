PTN Core Workspace

Quick start:

- Install main requirements if needed.
- Run pipelines: `python ptn_fiverr_ptn_pipeline.py`

Tracing:
- Install tracing deps: `pip install -r requirements-tracing.txt`
- Optionally set `OTEL_EXPORTER_OTLP_ENDPOINT` in `.env` to export spans to a collector.
- Traces are always printed to console for local debugging.
