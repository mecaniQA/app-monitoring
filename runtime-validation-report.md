# Runtime Validation Report

**Generated**: 2026-12-02T11:05:46-03:00  
**Target**: `app-monitoring` (Windows, Python 3.10.4)

## Summary

| Step | Status | Exit Code | Details |
|---|---|---:|---|
| Django API startup | PASS | 0 | `python api/manage.py runserver 127.0.0.1:8000 --noreload`; `/health/` returned 200. Startup duration was not measured. |
| Django system check | PASS | 0 | `python api/manage.py check`; no issues. |
| Automated tests | PASS | 0 | `python -m unittest discover -s tests -v`; 4 tests passed. |
| Compose/Grafana runtime | UNVERIFIED | n/a | Docker CLI is not installed; Compose services and provisioned dashboards could not be started. |
| 72-hour collection/model evaluation | UNVERIFIED | 1 | Collector attempted `http://localhost:9090`; connection refused because Prometheus is unavailable. No real 72-hour dataset or real-telemetry model metrics were produced. |

**Overall**: NEEDS_SIGNOFF — code and local API tests pass, but Docker-backed observability and 72 hours of live Prometheus data remain to be verified.

## Environment and capability verdict

```text
environment:
  docker: UNAVAILABLE — Get-Command docker returned no executable.
  node: AVAILABLE — v22.20.0
  playwright: NOT REQUIRED — this is an API-only project with no rendered HTML/browser UI.
  infra-tier: FALLBACK(embedded/in-memory) — local Django tests ran without Docker; Prometheus/Grafana infrastructure itself remains unverified.
  browser-tier: SKIPPED — no browser UI; API paths were exercised using Django's test client and local HTTP requests.
startup: PASS — python api/manage.py runserver 127.0.0.1:8000 --noreload; /health/ returned 200; elapsed time not measured.
integration: PASS — exit_code: 0, passed: 4, failed: 0, skipped: 0; API flow, collector persistence/health filtering, 72-hour model pipeline, insufficient-history rejection. Collector/model fixtures are synthetic and do not represent collected OAT results.
e2e: PARTIAL — exit_code: 0 for manual local HTTP smoke; health (200), success (200), error (502), and /metrics counter exposure verified. No automated E2E suite; no Docker-backed Prometheus/Grafana flow.
overall: NEEDS_SIGNOFF — successful local checks do not verify the Docker stack or the required real 72-hour observation window.
```

## HTTP smoke evidence

- `GET /health/` → 200.
- `GET /api/manutencoes/?error_rate=0` → 200.
- `GET /api/manutencoes/?error_rate=1` → 502 (expected generated server-error response).
- `GET /metrics` → both success and error counters exposed.
- Collector attempt: `python scripts/coletar_telemetria.py --once` exited 1 because `localhost:9090` refused the connection.

## Known gaps

- Docker was unavailable, so the API/Prometheus/Grafana/collector Compose stack, scrape target, Grafana provisioning, and dashboards were not runtime-verified.
- The 72-hour CSV must be collected while Prometheus has healthy API scrapes. Only then should `scripts/treinar_modelos.py` be run to produce metrics and comparison plots from observed data.
- For the 18-hour partition, 24-hour lag and moving-average baselines have no valid predictions; their metrics are intentionally blank (`n_test=0`) rather than fabricated.
- Generated API load is synthetic. Report it as telemetry observed under a synthetic workload, not real customer traffic.
