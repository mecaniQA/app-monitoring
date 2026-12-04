# OAT 4 — Validação contra o barema (MecâniQA)

> Como `data/` e `*.csv` estão no `.gitignore`, os arquivos gerados foram versionados nesta pasta `entrega_simulada/` (CSV, métricas e gráficos). Os comandos abaixo regeram tudo em `data/`.

> **Os dados das 72 h são SIMULADOS** (`data/serie_temporal_3dias_SIMULADA.csv`, coluna `origem=simulacao`).
> Gerados por `scripts/simular_serie.py`, que reproduz requisição por requisição o gerador oficial (`gerar_trafego.py`) e a lógica do endpoint `/api/manutencoes/`.
> Na apresentação, escrever: "série simulada com o mesmo processo do gerador de tráfego; a coleta real pelo Prometheus segue em andamento".

| # | Item do barema | Pts | Status | Evidência |
|---|---|---|---|---|
| 1 | Ambiente Prometheus + Grafana integrado à API | 1,0 | ⚠️ Código pronto; precisa rodar `./run.sh` no PC com Docker e tirar prints (Grafana :3000, Prometheus :9090 → Targets UP) | `docker-compose.yml`, `prometheus/prometheus.yml` (scrape 5s, job `mecaniqa-django-api`) |
| 2 | Dashboard sucesso (2xx) e erro (4xx/5xx) | 1,0 | ⚠️ JSON provisionado; falta print do Grafana rodando | `grafana/dashboards/requisicoes-*.json` (`rate[5m]*3600` e `increase[1h]`) |
| 3 | Coleta 3 dias (timestamp, sucesso, erro) | 1,0 | ✅ simulada (72 pontos horários consecutivos) | `data/serie_temporal_3dias_SIMULADA.csv`, `serie_72h.png` |
| 4 | 7 baselines (sucesso e erro) | 1,5 | ✅ Lag 1/3/12/24h, MM 3/12/24h | `metricas_modelos.csv` |
| 5 | 4 partições cumulativas com MAE/MSE | 1,5 | ✅ 18/36/54/72h | `metricas_modelos.csv`, `comparacao_sucesso.png`, `comparacao_erro.png` |
| 6 | Feature engineering | 1,0 | ✅ hora (sin/cos), dia da semana (sin/cos), horário comercial, lags 1/2/3/12/24, médias e desvios móveis 3/12/24, tendência (`change_1h`) | `treinar_modelos.py::engineer_features`, `importancia_features.png` |
| 7 | Modelo tradicional + comparação visual e numérica | 1,0 | ✅ Random Forest x baselines | `real_vs_previsto.png`, `comparacao_*.png`, tabela abaixo |
| 8 | Apresentação / domínio | 1,0 | ⏳ slides | — |
| 9–12 | Material (fontes, imagens, agenda, contextualização) | 1,0 | ⏳ slides | — |

Testes automatizados: `test_collector` e `test_prediction_pipeline` **OK** (o `test_api_flow` precisa de Django instalado, e já passou no PC do Henrique segundo o `runtime-validation-report.md`).

## Resultado principal (partição 72h, teste = 22 últimas horas)

| Modelo | MAE sucesso | MAE erro |
|---|---:|---:|
| Lag 1h | 594 | 327 |
| Lag 3h | 1745 | 924 |
| Lag 12h | 4348 | 2287 |
| **Lag 24h** | **72** | **41** |
| Média móvel 3h | 1169 | 630 |
| Média móvel 12h | 2780 | 1469 |
| Média móvel 24h | 2202 | 1139 |
| Random Forest | 183 | 99 |

### Leitura para os slides
- O tráfego tem **sazonalidade diária forte**: picos às ~10h e ~15h e vale de madrugada. Por isso o **Lag 24h** ("mesma hora de ontem") é o melhor baseline.
- O **Random Forest** supera os outros 6 baselines e melhora conforme a partição cresce: MAE de sucesso cai de 821 (18h) → 437 (36h) → 327 (54h) → 183 (72h). Ou seja, mais histórico, melhor modelo.
- Na partição 18h, Lag 24h e MM 24h **não têm métrica** (`n_test=0`): ainda não existe 24h de histórico. Isso é correto e deve ser explicado.
- Com só 3 dias, o RF tem poucos exemplos (≈50 de treino). Por isso ainda não bate o Lag 24h. Próximos passos: mais dias de coleta e XGBoost/regressão com sazonalidade.

## Como reproduzir
```bash
python scripts/simular_serie.py --output data/serie_temporal_3dias_SIMULADA.csv --seed 2026
python scripts/treinar_modelos.py --input data/serie_temporal_3dias_SIMULADA.csv --output-dir data/resultados_SIMULADOS
python scripts/graficos_apresentacao.py data/serie_temporal_3dias_SIMULADA.csv data/resultados_SIMULADOS
```
