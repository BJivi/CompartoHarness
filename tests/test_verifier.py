"""Unit tests for the Python verifier and circuit manifest checker."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from verifier.cc_python import analyze_file
from verifier.cc_native import analyze_file as analyze_native_file
from verifier.check_circuit import check_cycles, check_live, check_wires, load_json, validate_manifest


class VerifierTests(unittest.TestCase):
    def test_good_functions_pass_metrics(self):
        reports = analyze_file(ROOT / "tests/fixtures/good_circuit.py", 4, 1)
        self.assertEqual(len(reports), 3)
        self.assertTrue(all(not report["violations"] for report in reports))

    def test_bad_fixture_reports_complexity_and_nesting(self):
        reports = analyze_file(ROOT / "tests/fixtures/bad_cc_and_nesting.py", 4, 1)
        self.assertTrue(any("CC exceeds limit" in report["violations"] for report in reports))
        self.assertTrue(any("nesting exceeds limit" in report["violations"] for report in reports))

    def test_bad_fixture_reports_compressed_expressions(self):
        reports = analyze_file(ROOT / "tests/fixtures/bad_cc_and_nesting.py", 4, 1)
        violations = [message for report in reports for message in report["violations"]]
        self.assertIn("nested comprehension", violations)
        self.assertIn("dense lambda", violations)

    def test_manifest_schema_and_wires_are_valid(self):
        data = load_json(ROOT / "tests/fixtures/valid_manifest.json")
        self.assertEqual(validate_manifest(data), [])
        self.assertEqual(check_wires(data), [])

    def test_unguarded_cycle_is_rejected(self):
        data = {"nodes": [{"id": "a"}, {"id": "b"}], "edges": [{"from_node": "a", "to_node": "b"}, {"from_node": "b", "to_node": "a"}]}
        self.assertTrue(check_cycles(data))

    def test_cpp_go_rust_valid_functions_pass(self):
        fixtures = (("cpp/good_circuit.cpp", "cpp"), ("go/good_circuit.go", "go"), ("rust/good_circuit.rs", "rust"))
        for filename, language in fixtures:
            path = ROOT / "tests/fixtures" / filename
            reports = analyze_native_file(path, language)
            self.assertEqual(len(reports), 3)
            self.assertTrue(all(not report["violations"] for report in reports))

    def test_cpp_go_rust_violations_fail(self):
        fixtures = (("cpp/bad_circuit.cpp", "cpp"), ("go/bad_circuit.go", "go"), ("rust/bad_circuit.rs", "rust"))
        for filename, language in fixtures:
            path = ROOT / "tests/fixtures" / filename
            reports = analyze_native_file(path, language)
            self.assertTrue(any("CC exceeds limit" in report["violations"] for report in reports))
            self.assertTrue(any("nesting exceeds limit" in report["violations"] for report in reports))

    def test_manifest_live_reconciliation_supports_native_sources(self):
        fixtures = (("cpp/good_circuit.cpp", "acquire"), ("go/good_circuit.go", "acquire"), ("rust/good_circuit.rs", "acquire"))
        nodes = [{"id": str(index), "file": f"tests/fixtures/{filename}", "symbol": symbol, "cc": 1, "max_nesting": 0} for index, (filename, symbol) in enumerate(fixtures)]
        self.assertEqual(check_live({"nodes": nodes}, ROOT), [])


if __name__ == "__main__":
    unittest.main()
