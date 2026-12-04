import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mecaniqa_api.settings")

import django

django.setup()

from django.test import Client
from mecaniqa_api import views


class ApiTelemetryFlowTests(unittest.TestCase):
    def setUp(self):
        self.client = Client()

    def test_success_and_error_requests_are_visible_in_metrics(self):
        with patch.object(views.random, "random", side_effect=[0.99, 0.0, 0.0]):
            success = self.client.get("/api/manutencoes/")
            error = self.client.get("/api/manutencoes/")

        self.assertIn(success.status_code, (200, 201, 202))
        self.assertIn(error.status_code, (400, 404, 422, 429))
        self.assertEqual(self.client.get("/health/").status_code, 200)

        metrics = self.client.get("/metrics").content.decode()
        self.assertIn("mecaniqa_api_requests_success_total", metrics)
        self.assertIn("mecaniqa_api_requests_error_total", metrics)


if __name__ == "__main__":
    unittest.main()
