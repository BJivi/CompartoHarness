"""Tests for deterministic, self-contained diagram rendering."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from verifier.check_circuit import load_json
from visualizer.build_html import document, summary


class VisualizerTests(unittest.TestCase):
    def test_diagram_is_offline_and_embeds_manifest(self):
        manifest = load_json(ROOT / "tests/fixtures/valid_manifest.json")
        output = document(manifest)
        self.assertIn("<svg", output)
        self.assertIn("Embedded circuit manifest", output)
        self.assertIn("<script>", output)
        self.assertNotIn("https://", output)
        self.assertEqual(output, document(manifest))

    def test_summary_metrics(self):
        manifest = load_json(ROOT / "tests/fixtures/valid_manifest.json")
        result = summary(manifest)
        self.assertEqual(result["nodes"], 3)
        self.assertEqual(result["wires"], 2)
        self.assertEqual(result["violations"], 0)


if __name__ == "__main__":
    unittest.main()
