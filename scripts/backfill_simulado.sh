#!/usr/bin/env bash
# Importa a série SIMULADA de 72 h no Prometheus para que os dashboards do Grafana
# exibam a mesma janela usada nos modelos (OAT 4). Requer Docker com "docker compose".
# Os dados importados são SIMULADOS e levam o rótulo origem="simulacao".
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."

INPUT="${1:-entrega_simulada/serie_temporal_3dias_SIMULADA.csv}"
PY="$(command -v python3 || command -v python)"

echo "[1/5] Subindo API, Prometheus e Grafana (sem o gerador de tráfego)..."
docker compose up -d --build api prometheus grafana

echo "[2/5] Gerando arquivo OpenMetrics a partir de $INPUT ..."
OUT="$("$PY" scripts/gerar_openmetrics.py --input "$INPUT" --output data/simulado.om)"
echo "$OUT"
RANGE="$(echo "$OUT" | sed -n 's/.*Grafana: //p')"

echo "[3/5] Copiando para o container do Prometheus..."
docker cp data/simulado.om mecaniqa-prometheus:/tmp/simulado.om

echo "[4/5] Criando blocos TSDB com promtool..."
docker exec mecaniqa-prometheus promtool tsdb create-blocks-from openmetrics /tmp/simulado.om /prometheus

echo "[5/5] Reiniciando o Prometheus para carregar os blocos..."
docker compose restart prometheus
sleep 8

echo ""
echo "Pronto. Abra (admin/admin) e tire as capturas:"
echo "  Sucesso: http://localhost:3000/d/mecaniqa-sucesso?orgId=1&${RANGE}"
echo "  Erro:    http://localhost:3000/d/mecaniqa-erros?orgId=1&${RANGE}"
echo "Confira no Prometheus: http://localhost:9090/graph?g0.expr=sum(increase(mecaniqa_api_requests_success_total%5B1h%5D))"
