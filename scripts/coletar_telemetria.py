#!/usr/bin/env python3
"""Coleta e mantém uma janela horária de telemetria observada no Prometheus."""

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


SUCCESS_QUERY = (
    "sum(increase(mecaniqa_api_requests_success_total[1h])) or vector(0)"
)
ERROR_QUERY = "sum(increase(mecaniqa_api_requests_error_total[1h])) or vector(0)"
UP_QUERY = 'min_over_time(up{job="mecaniqa-django-api"}[1h])'
SCRAPES_QUERY = 'count_over_time(up{job="mecaniqa-django-api"}[1h])'
CSV_FIELDS = ("timestamp", "sucesso", "erro")


def query_range(prometheus_url, query, start, end, step_seconds, timeout=30):
    params = urllib.parse.urlencode(
        {
            "query": query,
            "start": start,
            "end": end,
            "step": step_seconds,
        }
    )
    url = f"{prometheus_url.rstrip('/')}/api/v1/query_range?{params}"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Falha consultando Prometheus ({query}): {exc}") from exc

    if payload.get("status") != "success":
        raise RuntimeError(
            f"Prometheus rejeitou a consulta ({query}): "
            f"{payload.get('error', 'resposta sem detalhes')}"
        )

    result = payload.get("data", {}).get("result", [])
    values = {}
    for series in result:
        for timestamp, value in series.get("values", []):
            if value != "NaN":
                values[float(timestamp)] = float(value)
    return values


def fetch_window(
    prometheus_url,
    hours=72,
    scrape_interval_seconds=5,
    now=None,
):
    now = now or datetime.now(timezone.utc)
    end = int(now.replace(minute=0, second=0, microsecond=0).timestamp())
    start = end - hours * 3600
    step = 3600

    success = query_range(prometheus_url, SUCCESS_QUERY, start, end, step)
    errors = query_range(prometheus_url, ERROR_QUERY, start, end, step)
    up = query_range(prometheus_url, UP_QUERY, start, end, step)
    scrape_counts = query_range(prometheus_url, SCRAPES_QUERY, start, end, step)
    minimum_scrapes = int((3600 / scrape_interval_seconds) * 0.8)

    rows = []
    for timestamp in sorted(set(success) | set(errors)):
        if up.get(timestamp) != 1 or scrape_counts.get(timestamp, 0) < minimum_scrapes:
            continue
        rows.append(
            {
                "timestamp": datetime.fromtimestamp(timestamp, timezone.utc).isoformat(),
                "sucesso": success.get(timestamp, 0.0),
                "erro": errors.get(timestamp, 0.0),
            }
        )
    return rows


def save_window(path, rows, hours=72, now=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours)
    combined = {}

    if path.exists():
        with path.open(newline="", encoding="utf-8") as source:
            for row in csv.DictReader(source):
                timestamp = datetime.fromisoformat(row["timestamp"])
                if timestamp >= cutoff:
                    combined[timestamp.isoformat()] = {
                        "timestamp": timestamp.isoformat(),
                        "sucesso": float(row["sucesso"]),
                        "erro": float(row["erro"]),
                    }

    for row in rows:
        timestamp = datetime.fromisoformat(row["timestamp"])
        if timestamp >= cutoff:
            combined[timestamp.isoformat()] = {
                "timestamp": timestamp.isoformat(),
                "sucesso": float(row["sucesso"]),
                "erro": float(row["erro"]),
            }

    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(combined[key] for key in sorted(combined))
    os.replace(temporary_path, path)
    return len(combined)


def main():
    parser = argparse.ArgumentParser(
        description="Coleta métricas horárias do Prometheus para CSV."
    )
    parser.add_argument("--prometheus-url", default="http://localhost:9090")
    parser.add_argument("--output", default="data/serie_temporal_3dias.csv")
    parser.add_argument("--hours", type=int, default=72)
    parser.add_argument("--poll-seconds", type=int, default=300)
    parser.add_argument("--scrape-interval-seconds", type=int, default=5)
    parser.add_argument("--once", action="store_true", help="Executa apenas uma coleta.")
    args = parser.parse_args()
    if args.hours < 72 or args.poll_seconds < 1 or args.scrape_interval_seconds < 1:
        parser.error("--hours deve ser >= 72; intervalos devem ser positivos.")

    while True:
        try:
            rows = fetch_window(
                args.prometheus_url,
                args.hours,
                args.scrape_interval_seconds,
            )
            count = save_window(args.output, rows, args.hours)
            print(
                f"[INFO] {len(rows)} pontos válidos consultados; "
                f"{count} pontos na janela de {args.hours}h ({args.output}).",
                flush=True,
            )
        except RuntimeError as exc:
            print(f"[ERRO] {exc}", file=sys.stderr, flush=True)
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(args.poll_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
