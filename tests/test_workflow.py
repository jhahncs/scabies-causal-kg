"""Day 15: guard the GitHub Actions workflow (Claude backlog #8).

Text-level checks only, so the suite stays plain-Python with no YAML
dependency. The point is that the workflow cannot silently lose a Python
version, the unittest step, or gain an optional/heavy dependency.
"""

import unittest
from pathlib import Path

WORKFLOW = (
    Path(__file__).resolve().parent.parent / ".github" / "workflows" / "tests.yml"
)


class WorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_matrix_covers_python_310_to_313(self):
        for version in ("3.10", "3.11", "3.12", "3.13"):
            self.assertIn(f'"{version}"', self.text)

    def test_runs_unittest_and_smoke(self):
        self.assertIn("python -m unittest discover -s tests -v", self.text)
        self.assertIn("python main.py --validate-types", self.text)

    def test_no_optional_dependencies_or_network_steps(self):
        # OptimusKG / PanDerm / OLS steps need data, weights, or network;
        # CI must stay synthetic-data only.
        for forbidden in ("pip install", "optimuskg", "torch", "--ols-lookup"):
            self.assertNotIn(forbidden, self.text)

    def test_read_only_permissions(self):
        self.assertIn("permissions:\n  contents: read", self.text)


if __name__ == "__main__":
    unittest.main()
