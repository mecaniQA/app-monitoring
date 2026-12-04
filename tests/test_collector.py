import csv
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import coletar_telemetria


class TelemetryCollectorTests(unittest.TestCase):
    def test_collect_and_persist_only_healthy_hourly_points(self):
        now = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)
        timestamps = [int(datetime(2026, 12, 2, hour, tzinfo=timezone.utc).timestamp()) for hour in (10, 11)]

        def fake_query(_url, query, *_args):
            if "success_total" in query:
                return {timestamp: 10.0 for timestamp in timestamps}
            if "error_total" in query:
                return {timestamp: 2.0 for timestamp in timestamps}
            if query == coletar_telemetria.UP_QUERY:
                return {timestamps[0]: 1.0, timestamps[1]: 0.0}
            return {timestamps[0]: 700.0, timestamps[1]: 700.0}

        with patch.object(coletar_telemetria, "query_range", side_effect=fake_query):
            rows = coletar_telemetria.fetch_window("http://prometheus", now=now)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["sucesso"], 10.0)
        self.assertEqual(rows[0]["erro"], 2.0)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "telemetria.csv"
            self.assertEqual(coletar_telemetria.save_window(output, rows, now=now), 1)
            with output.open(newline="", encoding="utf-8") as source:
                stored = list(csv.DictReader(source))
        self.assertEqual(float(stored[0]["sucesso"]), 10.0)


if __name__ == "__main__":
    unittest.main()
