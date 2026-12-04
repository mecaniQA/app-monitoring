# MecâniQA Automotive Tech — OAT 4 (API Django + Prometheus + Grafana)

Repositório base da **OAT 4 integrada** das disciplinas de **Computação em Nuvem** e **Modelos de Aprendizagem de Máquina**.

Este projeto fornece:
- Uma **API Django** já instrumentada com contadores do **Prometheus** (`/api/manutencoes/` e `/metrics`).
- **Dockerfiles** e `docker-compose.yml` para subir a **API Django**, o **Prometheus** e o **Grafana** (com o datasource Prometheus já conectado).
- Um **script gerador de tráfego** (`scripts/gerar_trafego.py`) e um **script de inicialização** (`run.sh`) que sobem o ambiente e disparam requisições contínuas gerando respostas aleatórias `2xx` (sucesso) e `4xx`/`5xx` (erro) com padrão sazonal diário.

> Os dashboards de sucesso e erro são provisionados automaticamente. O coletor grava uma janela horária observada pelo Prometheus em `data/serie_temporal_3dias.csv`; os modelos só podem ser executados quando houver 72 horas completas.

---

## Estrutura do Repositório

```text
app-monitoring/
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── manage.py
│   └── mecaniqa_api/
│       ├── settings.py
│       ├── urls.py
│       ├── views.py          # Endpoints /api/manutencoes/, /metrics e /health/
│       └── wsgi.py
├── prometheus/
│   ├── Dockerfile
│   └── prometheus.yml        # Scrape da API Django a cada 5s
├── grafana/
│   ├── Dockerfile
│   ├── dashboards/           # Dashboards provisionados de sucesso e erro
│   └── provisioning/
│       ├── dashboards/
│       └── datasources/
├── scripts/
│   ├── gerar_trafego.py      # Gera tráfego contínuo (2xx, 4xx, 5xx)
│   ├── coletar_telemetria.py # Coleta a janela horária do Prometheus
│   └── treinar_modelos.py    # Avalia baselines e Random Forest
├── docker-compose.yml        # Inclui o coletor contínuo de telemetria
├── requirements-ml.txt
├── tests/                    # Testes de API, coleta e predição
└── run.sh                    # Sobe a pilha e inicia o gerador de tráfego
```

---

## Pré-requisitos

- **Docker** e **Docker Compose** (`docker compose`)
- **Python 3** (para executar `scripts/gerar_trafego.py` — utiliza apenas biblioteca padrão, sem dependências extras)

---

## Como Executar

### Opção 1 — Script único (recomendado)
```bash
chmod +x run.sh
./run.sh
```

Esse comando:
1. Constrói e sobe a API, o Prometheus, o Grafana e o coletor contínuo de telemetria;
2. Aguarda a API responder em `http://localhost:8000/health/`;
3. Inicia o script `scripts/gerar_trafego.py` para enviar tráfego de teste com respostas `2xx`, `4xx` e `5xx`.

O gerador precisa permanecer ativo durante a coleta. O coletor e o Prometheus ficam em execução nos containers e persistem a telemetria em `data/serie_temporal_3dias.csv`. As amostras só são gravadas quando o alvo API está saudável e a hora tem pelo menos 80% das raspagens esperadas. A coleta consulta uma janela móvel, portanto, os primeiros resultados podem usar histórico já retido no Prometheus.

Os contadores são observações reais da API em execução, mas o script fornecido gera carga sintética com sazonalidade; não interprete essa amostra como tráfego histórico de clientes reais.

### Opção 2 — Passo a passo manual
```bash
# 1. Subir os serviços
docker compose up -d --build

# 2. Iniciar o gerador de tráfego (deixe rodando durante os 3 dias de coleta)
python3 scripts/gerar_trafego.py --url http://localhost:8000
```

O `docker compose up -d` também inicia `telemetry-collector`, que consulta as últimas 72 horas do Prometheus a cada 5 minutos. Para coletar manualmente fora do Compose:
```bash
python3 scripts/coletar_telemetria.py --prometheus-url http://localhost:9090
```

### Dashboards Grafana

Os dashboards **MecâniQA — Requisições com Sucesso** e **MecâniQA — Requisições com Erro** são provisionados automaticamente na pasta MecaniQA do Grafana. Eles exibem a taxa horária recente e o total da última hora. Abra `http://localhost:3000` (admin/admin).

### Modelos preditivos

Instale as dependências de ciência de dados no ambiente Python local e execute o backtest após o coletor reunir 72 pontos horários consecutivos:
```bash
python -m pip install -r requirements-ml.txt
python scripts/treinar_modelos.py --input data/serie_temporal_3dias.csv --output-dir data/resultados
```

O pipeline limita a entrada às últimas 72 horas completas, calcula os sete baselines e um Random Forest para sucesso e erro e salva métricas MAE/MSE para partições cumulativas de 18, 36, 54 e 72 horas. A avaliação é cronológica (70% de cada partição para treino e 30% para teste); as features de predição usam apenas observações anteriores. Lags e médias móveis que não tenham histórico suficiente são reportados sem métrica (`n_test=0`), em vez de serem preenchidos com valores artificiais. Os arquivos `metricas_modelos.csv` e `comparacao_sucesso.png`/`comparacao_erro.png` são gravados no diretório de resultados.

### Testes automatizados

Instale as dependências da API e do pipeline e execute:
```bash
python -m pip install -r api/requirements.txt -r requirements-ml.txt
python -m unittest discover -s tests -v
```

Para parar os containers posteriormente:
```bash
docker compose down
```
*(Para apagar também os dados persistidos nos volumes do Prometheus e Grafana, use `docker compose down -v`.)*

---

## Endpoints e Serviços

| Serviço | URL | Credenciais / Detalhes |
| :--- | :--- | :--- |
| Endpoint monitorado | `http://localhost:8000/api/manutencoes/` | Retorna aleatoriamente `2xx`, `4xx` ou `5xx` |
| Métricas Prometheus | `http://localhost:8000/metrics` | Exposto no formato OpenMetrics/Prometheus |
| Healthcheck | `http://localhost:8000/health/` | Retorna `200 OK` |
| Prometheus UI | `http://localhost:9090` | Retenção configurada para `15d` |
| Grafana UI | `http://localhost:3000` | Usuário: `admin` \| Senha: `admin` |

---

## Métricas Expostas no Prometheus

| Métrica | Tipo | Labels | Descrição |
| :--- | :--- | :--- | :--- |
| `mecaniqa_api_requests_success_total` | Counter | `endpoint`, `status_code` | Total acumulado de requisições com sucesso (`2xx`) |
| `mecaniqa_api_requests_error_total` | Counter | `endpoint`, `status_code`, `error_class` | Total acumulado de requisições com erro (`4xx` e `5xx`) |
| `mecaniqa_api_requests_total` | Counter | `endpoint`, `status_code`, `status_class` | Total acumulado geral por classe de status (`2xx`, `4xx`, `5xx`) |

### Exemplos de consultas PromQL para os Dashboards no Grafana
- **Requisições com sucesso por hora:**
  ```promql
  sum(increase(mecaniqa_api_requests_success_total[1h]))
  ```
- **Requisições com erro por hora:**
  ```promql
  sum(increase(mecaniqa_api_requests_error_total[1h]))
  ```
- **Taxa de sucesso por minuto (tempo real):**
  ```promql
  sum(rate(mecaniqa_api_requests_success_total[5m])) * 60
  ```
- **Taxa de erro por minuto (tempo real):**
  ```promql
  sum(rate(mecaniqa_api_requests_error_total[5m])) * 60
  ```
