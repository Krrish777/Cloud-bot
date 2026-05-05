import unittest

from report_generator import aggregate_service_costs, build_summary


class TestReportGenerator(unittest.TestCase):
    def test_aggregate_service_costs(self):
        data = [
            {
                "Groups": [
                    {
                        "Keys": ["EC2"],
                        "Metrics": {"UnblendedCost": {"Amount": "10.25", "Unit": "USD"}},
                    },
                    {
                        "Keys": ["S3"],
                        "Metrics": {"UnblendedCost": {"Amount": "5.00", "Unit": "USD"}},
                    },
                ]
            },
            {
                "Groups": [
                    {
                        "Keys": ["EC2"],
                        "Metrics": {"UnblendedCost": {"Amount": "2.75", "Unit": "USD"}},
                    }
                ]
            },
        ]
        self.assertEqual(aggregate_service_costs(data), {"EC2": 13.0, "S3": 5.0})

    def test_build_summary(self):
        summary = build_summary(
            {"EC2": 10.0, "S3": 5.0},
            [{"ResourceID": "i-1"}],
            [{"Status": "DryRun", "EstimatedSavings": 3.5}],
        )
        self.assertEqual(summary["TotalSpend"], 15.0)
        self.assertEqual(summary["TotalEstimatedSavings"], 3.5)
        self.assertEqual(summary["ActionsCount"], 1)


if __name__ == "__main__":
    unittest.main()
