import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from scripts import treinar_modelos


class PredictionPipelineTests(unittest.TestCase):
    def make_series(self, count=72):
        timestamps = pd.date_range("2026-11-29T00:00:00Z", periods=count, freq="h")
        hours = np.arange(count)
        return pd.DataFrame(
            {
                "timestamp": timestamps,
                "sucesso": 20 + 5 * np.sin(2 * np.pi * hours / 24),
                "erro": 3 + np.cos(2 * np.pi * hours / 24),
            }
        )

    def test_progressive_models_and_comparison_artifacts(self):
        frame = self.make_series()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "series.csv"
            frame.to_csv(source, index=False)
            output = Path(directory) / "results"
            with patch(
                "sys.argv",
                [
                    "treinar_modelos.py",
                    "--input",
                    str(source),
                    "--output-dir",
                    str(output),
                ],
            ):
                treinar_modelos.main()
            metrics = pd.read_csv(output / "metricas_modelos.csv")

            self.assertEqual(len(metrics), 2 * 4 * 8)
            self.assertTrue((metrics["model"] == "Random Forest").any())
            unavailable = metrics[
                (metrics["target"] == "sucesso")
                & (metrics["partition_hours"] == 18)
                & (metrics["model"] == "Lag 24h")
            ].iloc[0]
            self.assertEqual(unavailable["n_test"], 0)
            self.assertTrue((output / "comparacao_sucesso.png").is_file())
            self.assertTrue((output / "comparacao_erro.png").is_file())

    def test_rejects_insufficient_history(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "short.csv"
            self.make_series(71).to_csv(source, index=False)
            with self.assertRaisesRegex(ValueError, "72 horas completas"):
                treinar_modelos.load_series(source)


if __name__ == "__main__":
    unittest.main()
