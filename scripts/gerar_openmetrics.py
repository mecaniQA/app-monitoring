#!/usr/bin/env python3
"""
Converte a série horária SIMULADA (timestamp, sucesso, erro) em um arquivo OpenMetrics
para ser importado no Prometheus com `promtool tsdb create-blocks-from openmetrics`.

Objetivo: permitir que os dashboards do Grafana (que consultam o Prometheus) exibam
as mesmas 72 horas usadas nos modelos. Os dados continuam sendo SIMULADOS: todas as
séries recebem o rótulo origem="simulacao".

Cada hora do CSV é distribuída em incrementos por minuto, formando os contadores
mecaniqa_api_requests_success_total e mecaniqa_api_requests_error_total. Assim,
increase(...[1h]) reproduz o valor horário do CSV e rate(...[5m]) * 3600 mostra a taxa
horária, exatamente as consultas usadas nos dashboards.

Uso:
  python scripts/gerar_openmetrics.py \
      --input entrega_simulada/serie_temporal_3dias_SIMULADA.csv \
      --output data/simulado.om
"""

import argparse
import csv
from datetime import datetime
from pathlib import Path

STEP_SECONDS = 60
FAMILIES = (
    ("mecaniqa_api_requests_success", "sucesso",
     'endpoint="/api/manutencoes/",status_code="200"'),
    ("mecaniqa_api_requests_error", "erro",
     'endpoint="/api/manutencoes/",status_code="500",error_class="server_error"'),
)
COMMON = 'job="mecaniqa-django-api",instance="api:8000",origem="simulacao"'


def load(path):
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    rows.sort(key=lambda r: r["timestamp"])
    return rows


def main():
    parser = argparse.ArgumentParser(description="Gera OpenMetrics a partir da série simulada.")
    parser.add_argument("--input", default="entrega_simulada/serie_temporal_3dias_SIMULADA.csv")
    parser.add_argument("--output", default="data/simulado.om")
    args = parser.parse_args()

    rows = load(args.input)
    steps = 3600 // STEP_SECONDS
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for family, column, labels in FAMILIES:
            handle.write(f"# HELP {family} Serie SIMULADA importada para os dashboards (OAT 4).\n")
            handle.write(f"# TYPE {family} counter\n")
            total = 0.0
            first_end = datetime.fromisoformat(rows[0]["timestamp"]).timestamp()
            # ponto inicial em zero, uma hora antes do primeiro valor horário
            handle.write(f"{family}_total{{{labels},{COMMON}}} 0 {int(first_end - 3600)}\n")
            for row in rows:
                # o timestamp do CSV marca o FIM da janela de 1 hora (increase[1h])
                end = datetime.fromisoformat(row["timestamp"]).timestamp()
                value = float(row[column])
                for k in range(1, steps + 1):
                    total += value / steps
                    ts = int(end - 3600 + k * STEP_SECONDS)
                    handle.write(f"{family}_total{{{labels},{COMMON}}} {total:.3f} {ts}\n")
        handle.write("# EOF\n")
    start = datetime.fromisoformat(rows[0]["timestamp"])
    end = datetime.fromisoformat(rows[-1]["timestamp"])
    print(f"[OK] {out} gerado: {len(rows)} horas de {start.isoformat()} a {end.isoformat()} (UTC).")
    print(f"     Grafana: from={int(start.timestamp() * 1000) - 3600000}&to={int(end.timestamp() * 1000)}")


if __name__ == "__main__":
    main()
