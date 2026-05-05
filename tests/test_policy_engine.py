import unittest

from policy_engine import evaluate_ec2, generate_recommendations


class TestPolicyEngine(unittest.TestCase):
    def test_idle_detection_below_threshold(self):
        policy = {"idle_cpu_threshold": 5.0, "hourly_rate": 0.096}
        result = evaluate_ec2("i-00001", 2.3, policy)
        self.assertIsNotNone(result)
        self.assertEqual(result["Action"], "STOP")
        self.assertEqual(result["EstimatedMonthlySavings"], 69.12)

    def test_active_at_exact_threshold(self):
        policy = {"idle_cpu_threshold": 5.0, "hourly_rate": 0.096}
        self.assertIsNone(evaluate_ec2("i-00002", 5.0, policy))

    def test_recommendations_sorted_descending(self):
        instances = [
            {"InstanceId": "i-A", "InstanceType": "t3.small", "HourlyRate": 0.048},
            {"InstanceId": "i-B", "InstanceType": "m5.xlarge", "HourlyRate": 0.192},
            {"InstanceId": "i-C", "InstanceType": "t3.micro", "HourlyRate": 0.012},
        ]
        metrics = {"i-A": 1.0, "i-B": 0.5, "i-C": 2.0}
        recos = generate_recommendations(instances, metrics, [], {"idle_cpu_threshold": 5.0})
        savings = [item["EstimatedMonthlySavings"] for item in recos]
        self.assertEqual(savings, sorted(savings, reverse=True))

    def test_unattached_ebs_included(self):
        recos = generate_recommendations(
            [],
            {},
            [{"VolumeId": "vol-test", "Size": 100, "Status": "available"}],
            {"resource_types": ["EBS"], "ebs_rate_per_gb": 0.08},
        )
        self.assertEqual(recos[0]["Action"], "DELETE")
        self.assertEqual(recos[0]["EstimatedMonthlySavings"], 8.0)


if __name__ == "__main__":
    unittest.main()
