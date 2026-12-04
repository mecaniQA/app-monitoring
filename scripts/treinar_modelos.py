#!/usr/bin/env python3
"""Avalia baselines e Random Forest com backtesting temporal progressivo."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline


PARTITIONS = (18, 36, 54, 72)
TARGETS = ("sucesso", "erro")
BASELINE_NAMES = (
    "Lag 1h",
    "Lag 3h",
    "Lag 12h",
    "Lag 24h",
    "Média móvel 3h",
    "Média móvel 12h",
    "Média móvel 24h",
)


def load_series(path):
    frame = pd.read_csv(path, parse_dates=["timestamp"])
    required = {"timestamp", *TARGETS}
    if not required.issubset(frame.columns):
        raise ValueError(f"O CSV precisa conter as colunas: {sorted(required)}")
    frame = frame.loc[:, ["timestamp", *TARGETS]].sort_values("timestamp")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    if frame["timestamp"].duplicated().any():
        raise ValueError("A série contém timestamps duplicados.")
    if frame[list(TARGETS)].isna().any().any():
        raise ValueError("A série contém contagens ausentes.")
    if (frame[list(TARGETS)] < 0).any().any():
        raise ValueError("As contagens de requisições não podem ser negativas.")
    if len(frame) < 72:
        raise ValueError(
            f"São necessárias 72 horas completas; a série possui {len(frame)} pontos."
        )
    gaps = frame["timestamp"].diff().dropna()
    if not gaps.eq(pd.Timedelta(hours=1)).all():
        raise ValueError("A série precisa ter timestamps consecutivos de uma hora.")
    return frame.tail(72).reset_index(drop=True)


def engineer_features(frame, target):
    timestamp = frame["timestamp"]
    hour = timestamp.dt.hour
    weekday = timestamp.dt.dayofweek
    features = pd.DataFrame(
        {
            "hour_sin": np.sin(2 * np.pi * hour / 24),
            "hour_cos": np.cos(2 * np.pi * hour / 24),
            "weekday_sin": np.sin(2 * np.pi * weekday / 7),
            "weekday_cos": np.cos(2 * np.pi * weekday / 7),
            "business_hours": ((hour >= 8) & (hour < 18)).astype(int),
        }
    )
    values = frame[target]
    for lag in (1, 2, 3, 12, 24):
        features[f"lag_{lag}h"] = values.shift(lag)
    for window in (3, 12, 24):
        prior = values.shift(1)
        features[f"mean_{window}h"] = prior.rolling(window, min_periods=window).mean()
        if window in (12, 24):
            features[f"std_{window}h"] = prior.rolling(
                window, min_periods=window
            ).std()
    features["change_1h"] = values.shift(1) - values.shift(2)
    return features


def baseline_predictions(values):
    predictions = {name: np.full(len(values), np.nan) for name in BASELINE_NAMES}
    for index in range(len(values)):
        for lag, name in ((1, "Lag 1h"), (3, "Lag 3h"), (12, "Lag 12h"), (24, "Lag 24h")):
            if index >= lag:
                predictions[name][index] = values[index - lag]
        for window, name in (
            (3, "Média móvel 3h"),
            (12, "Média móvel 12h"),
            (24, "Média móvel 24h"),
        ):
            if index >= window:
                predictions[name][index] = np.mean(values[index - window : index])
    return predictions


def score(y_true, y_pred):
    valid = np.isfinite(y_pred)
    if not valid.any():
        return {"mae": None, "mse": None, "n_test": 0}
    return {
        "mae": float(mean_absolute_error(y_true[valid], y_pred[valid])),
        "mse": float(mean_squared_error(y_true[valid], y_pred[valid])),
        "n_test": int(valid.sum()),
    }


def evaluate(frame):
    results = []
    all_features = {target: engineer_features(frame, target) for target in TARGETS}
    for target in TARGETS:
        actual = frame[target].to_numpy(dtype=float)
        baselines = baseline_predictions(actual)
        for partition_hours in PARTITIONS:
            partition_size = min(partition_hours, len(frame))
            split = max(1, int(partition_size * 0.7))
            if split >= partition_size:
                split = partition_size - 1
            test_indices = np.arange(split, partition_size)
            y_test = actual[test_indices]

            for name, predictions in baselines.items():
                metrics = score(y_test, predictions[test_indices])
                results.append(
                    {
                        "target": target,
                        "partition_hours": partition_hours,
                        "model": name,
                        **metrics,
                    }
                )

            features = all_features[target]
            training_features = features.iloc[:split]
            usable_features = training_features.columns[
                training_features.notna().any()
            ]
            model = make_pipeline(
                SimpleImputer(strategy="median"),
                RandomForestRegressor(
                    n_estimators=200,
                    max_features=1.0,
                    min_samples_leaf=2,
                    random_state=42,
                    n_jobs=1,
                ),
            )
            model.fit(training_features[usable_features], actual[:split])
            predictions = np.maximum(
                0,
                model.predict(features.iloc[test_indices][usable_features]),
            )
            results.append(
                {
                    "target": target,
                    "partition_hours": partition_hours,
                    "model": "Random Forest",
                    **score(y_test, predictions),
                }
            )
    return pd.DataFrame(results)


def create_plots(metrics, output_dir):
    for target in TARGETS:
        subset = metrics.loc[metrics["target"] == target]
        figure, axes = plt.subplots(1, 2, figsize=(14, 5))
        for axis, metric, label in (
            (axes[0], "mae", "MAE (requisições/hora)"),
            (axes[1], "mse", "MSE (requisições/hora)²"),
        ):
            for model_name, model_data in subset.groupby("model", sort=False):
                values = model_data.sort_values("partition_hours")
                axis.plot(
                    values["partition_hours"],
                    values[metric],
                    marker="o",
                    label=model_name,
                )
            axis.set_xlabel("Horas cumulativas avaliadas")
            axis.set_ylabel(label)
            axis.set_xticks(PARTITIONS)
            axis.grid(True, alpha=0.3)
        axes[1].legend(loc="best", fontsize="small")
        figure.suptitle(f"Comparação dos modelos — {target}")
        figure.tight_layout()
        figure.savefig(output_dir / f"comparacao_{target}.png", dpi=160)
        plt.close(figure)


def main():
    parser = argparse.ArgumentParser(
        description="Avalia sete baselines e Random Forest em quatro partições."
    )
    parser.add_argument("--input", default="data/serie_temporal_3dias.csv")
    parser.add_argument("--output-dir", default="data/resultados")
    args = parser.parse_args()

    frame = load_series(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    metrics = evaluate(frame)
    metrics.to_csv(output_dir / "metricas_modelos.csv", index=False)
    create_plots(metrics, output_dir)
    print(metrics.to_string(index=False))
    print(f"\nResultados salvos em {output_dir.resolve()}")


if __name__ == "__main__":
    main()
