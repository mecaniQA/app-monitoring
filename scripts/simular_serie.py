#!/usr/bin/env python3
"""
Gera uma série horária SIMULADA de 72 horas (sucesso/erro) reproduzindo, requisição
por requisição, o mesmo processo do gerador oficial de tráfego (scripts/gerar_trafego.py)
e do endpoint /api/manutencoes/ da API Django.

ATENÇÃO: os dados produzidos são SIMULADOS. Eles NÃO são telemetria coletada pelo
Prometheus. O arquivo de saída traz a coluna `origem = simulacao` em todas as linhas
e deve ser apresentado como tal. Use-o para demonstrar o pipeline de modelagem
enquanto a coleta real de 72 horas não estiver concluída.

Como funciona:
  - Para cada instante, calcula a intensidade (req/s) e a taxa de erro com a mesma
    fórmula de `compute_hourly_profile` (sazonalidade diária, picos às ~10h e ~15h,
    ruído e surtos esporádicos de erro de 2%).
  - Sorteia o intervalo até a próxima requisição (exponencial, mínimo 0,08 s), igual ao gerador.
  - Cada requisição vira sucesso (2xx) ou erro (4xx/5xx) com a taxa de erro do instante,
    igual à view `manutencoes_view`.
  - Agrega por hora cheia, no mesmo formato do coletor (timestamp UTC, sucesso, erro).

Uso:
  python scripts/simular_serie.py --output data/serie_temporal_3dias_SIMULADA.csv --seed 2026
"""

import argparse
import csv
import math
import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def hourly_profile(local_dt, rng):
    """Mesma lógica de scripts/gerar_trafego.compute_hourly_profile, com gerador de números próprio."""
    hour_float = local_dt.hour + local_dt.minute / 60.0
    daily_wave = 0.5 * (1.0 + math.sin(2.0 * math.pi * (hour_float - 7.0) / 24.0))
    morning_peak = math.exp(-0.5 * ((hour_float - 10.0) / 2.0) ** 2)
    afternoon_peak = math.exp(-0.5 * ((hour_float - 15.0) / 2.2) ** 2)
    intensity_rps = 0.3 + 1.8 * daily_wave + 1.2 * morning_peak + 1.0 * afternoon_peak
    intensity_rps *= rng.uniform(0.75, 1.25)
    sleep_seconds = max(0.08, rng.expovariate(intensity_rps))
    error_rate = 0.10 + 0.18 * daily_wave + 0.08 * afternoon_peak + rng.uniform(-0.04, 0.04)
    if rng.random() < 0.02:
        error_rate = min(0.85, error_rate + 0.40)
    error_rate = max(0.05, min(0.90, error_rate))
    return sleep_seconds, error_rate


def simulate(end_utc, hours=72, tz="America/Bahia", seed=2026):
    rng = random.Random(seed)
    local_tz = ZoneInfo(tz)
    start = end_utc - timedelta(hours=hours)
    success, errors = Counter(), Counter()
    t = start
    while t < end_utc:
        sleep_s, error_rate = hourly_profile(t.astimezone(local_tz), rng)
        bucket = t.replace(minute=0, second=0, microsecond=0)
        if rng.random() < error_rate:
            errors[bucket] += 1
        else:
            success[bucket] += 1
        t += timedelta(seconds=sleep_s)
    rows = []
    for i in range(hours):
        bucket = start + timedelta(hours=i)
        rows.append({
            # O coletor rotula cada ponto pelo FIM da janela de 1h (increase[1h]); mantemos o mesmo padrão.
            "timestamp": (bucket + timedelta(hours=1)).isoformat(),
            "sucesso": float(success[bucket]),
            "erro": float(errors[bucket]),
            "origem": "simulacao",
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description="Gera série horária SIMULADA de 72h (sucesso/erro).")
    parser.add_argument("--output", default="data/serie_temporal_3dias_SIMULADA.csv")
    parser.add_argument("--hours", type=int, default=72)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--tz", default="America/Bahia", help="Fuso usado para a sazonalidade das oficinas.")
    args = parser.parse_args()

    end = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    rows = simulate(end, args.hours, args.tz, args.seed)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=("timestamp", "sucesso", "erro", "origem"))
        writer.writeheader()
        writer.writerows(rows)
    total_s = sum(r["sucesso"] for r in rows)
    total_e = sum(r["erro"] for r in rows)
    print(f"[SIMULAÇÃO] {len(rows)} horas | sucesso={total_s:.0f} | erro={total_e:.0f} "
          f"| taxa de erro={total_e / (total_s + total_e):.1%} | arquivo={out}")


if __name__ == "__main__":
    main()
