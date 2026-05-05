import json
import unittest
from pathlib import Path

from lambda_function import LocalContext, lambda_handler


class TestLambdaFunction(unittest.TestCase):
    def test_dry_run_cycle_returns_report(self):
        response = lambda_handler({"mode": "dry-run", "source": "demo"}, LocalContext())
        self.assertEqual(response["statusCode"], 200)
        body = json.loads(response["body"])
        self.assertGreater(body["summary"]["RecommendationsCount"], 0)
        self.assertGreater(body["summary"]["TotalEstimatedSavings"], 0)
        self.assertTrue(Path(body["ReportPath"]).exists())
        self.assertTrue(Path(body["CsvReportPath"]).exists())


if __name__ == "__main__":
    unittest.main()
