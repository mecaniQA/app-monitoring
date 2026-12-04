#!/usr/bin/env python3
"""Gráficos extras para a apresentação: série 72h, real x previsto (partição 72h) e importância das features."""
import sys
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import treinar_modelos as tm
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

src = sys.argv[1] if len(sys.argv) > 1 else "data/serie_temporal_3dias_SIMULADA.csv"
out = Path(sys.argv[2] if len(sys.argv) > 2 else "data/resultados_SIMULADOS"); out.mkdir(parents=True, exist_ok=True)
frame = tm.load_series(src)
local = frame["timestamp"].dt.tz_convert("America/Bahia")
tag = " (dados SIMULADOS)" if "SIMUL" in src.upper() else ""

fig, ax = plt.subplots(figsize=(13, 4.5))
ax.plot(local, frame["sucesso"], label="Sucesso (2xx)", color="#2a9d8f")
ax.plot(local, frame["erro"], label="Erro (4xx/5xx)", color="#e76f51")
for h in (18, 36, 54):
    ax.axvline(local.iloc[h - 1], color="gray", ls="--", lw=0.8); ax.text(local.iloc[h - 1], ax.get_ylim()[1]*0.95, f" {h}h", color="gray")
ax.set_title("Requisições por hora — 72 horas" + tag); ax.set_ylabel("requisições/hora"); ax.grid(alpha=.3); ax.legend()
fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(out / "serie_72h.png", dpi=160); plt.close(fig)

imp_rows = []
fig, axes = plt.subplots(2, 1, figsize=(13, 8))
for ax, target in zip(axes, tm.TARGETS):
    y = frame[target].to_numpy(float); n = len(frame); split = int(n * .7); idx = np.arange(split, n)
    feats = tm.engineer_features(frame, target); cols = feats.columns[feats.iloc[:split].notna().any()]
    model = make_pipeline(SimpleImputer(strategy="median"), RandomForestRegressor(n_estimators=200, max_features=1.0, min_samples_leaf=2, random_state=42))
    model.fit(feats.iloc[:split][cols], y[:split]); pred = np.maximum(0, model.predict(feats.iloc[idx][cols]))
    base = tm.baseline_predictions(y)
    ax.plot(local.iloc[:split], y[:split], color="lightgray", label="Treino (real)")
    ax.plot(local.iloc[idx], y[idx], color="black", lw=2, label="Teste (real)")
    ax.plot(local.iloc[idx], pred, color="#264653", ls="--", marker="o", ms=3, label="Random Forest")
    ax.plot(local.iloc[idx], base["Lag 24h"][idx], color="#f4a261", ls=":", label="Baseline Lag 24h")
    ax.plot(local.iloc[idx], base["Lag 1h"][idx], color="#8ab17d", ls=":", label="Baseline Lag 1h")
    ax.set_title(f"Real x previsto — {target} (partição 72h, teste = últimas 30%){tag}"); ax.grid(alpha=.3); ax.legend(fontsize="small", ncol=5)
    rf = model.named_steps["randomforestregressor"]
    for c, v in zip(cols, rf.feature_importances_): imp_rows.append({"target": target, "feature": c, "importancia": v})
fig.tight_layout(); fig.savefig(out / "real_vs_previsto.png", dpi=160); plt.close(fig)

imp = pd.DataFrame(imp_rows); imp.to_csv(out / "importancia_features.csv", index=False)
fig, axes = plt.subplots(1, 2, figsize=(13, 5))
for ax, target in zip(axes, tm.TARGETS):
    s = imp[imp.target == target].sort_values("importancia").tail(10)
    ax.barh(s.feature, s.importancia, color="#2a9d8f"); ax.set_title(f"Top 10 features — {target}")
fig.tight_layout(); fig.savefig(out / "importancia_features.png", dpi=160); plt.close(fig)
print("ok", out)
