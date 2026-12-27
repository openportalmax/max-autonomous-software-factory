import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import benchmark_parity, five_tier_qualification


def tier_rows():
    return [{
        "scaffold": key,
        "product": product,
        "target": "local-python",
        "gate_a": True,
        "gate_b": False,
        "job_id": f"first-{key}",
        "rebuild_job_id": f"second-{key}",
        "requirements": {
            "Reliability": {"result": "PASS", "evidence": [{"path": "first"}, {"path": "second"}]},
            "Packaging": {"result": "PASS"},
        },
        "process_elapsed_ns": [42],
    } for key, product in five_tier_qualification.PRODUCTS.items()]


class BenchmarkParityTests(unittest.TestCase):
    def test_register_requires_all_criteria_and_distinct_ids(self):
        register, _ = benchmark_parity.load_register(benchmark_parity.REGISTER)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "register.json"
            register["benchmarks"][1]["id"] = register["benchmarks"][0]["id"]
            path.write_text(json.dumps(register))
            with self.assertRaisesRegex(ValueError, "duplicate benchmark"):
                benchmark_parity.load_register(path)
            register["benchmarks"][0]["criterion"] = " "
            path.write_text(json.dumps(register))
            with self.assertRaisesRegex(ValueError, "incomplete benchmark"):
                benchmark_parity.load_register(path)

    def test_partial_or_duplicate_run_cannot_substitute_for_five_tiers(self):
        rows = tier_rows()
        for bad_rows in (rows[:-1], rows[:-1] + [rows[0]]):
            with self.subTest(count=len(bad_rows)), self.assertRaisesRegex(ValueError, "five-tier"):
                benchmark_parity.fixture_assessments({"tiers": bad_rows})

    def test_a_failed_package_comparison_is_not_credited(self):
        rows = tier_rows()
        rows[0]["requirements"]["Packaging"]["result"] = "FAIL"
        report = benchmark_parity.fixture_assessments({"tiers": rows})
        self.assertEqual([row["scaffold"] for row in report
                          if row["product_result"] != "FIXTURE_CRITERION_MET"],
                         [rows[0]["scaffold"]])

    def test_distributed_or_reused_job_cannot_be_reported_as_local_pair(self):
        for change in ({"target": "web"}, {"gate_b": True}, {"rebuild_job_id": tier_rows()[0]["job_id"]}):
            rows = tier_rows()
            rows[0].update(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "fixture scope"):
                benchmark_parity.fixture_assessments({"tiers": rows})
