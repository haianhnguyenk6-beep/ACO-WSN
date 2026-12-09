import unittest
from pathlib import Path
from app import validated_query

class DeepReleaseTests(unittest.TestCase):

    def test_reject_invalid_switches(self):
        for query in ('hc=2', 'hc=true', 'greedy=abc', 'greedy=', 'seed=', 'seed=1&seed=2', 'hc=0&hc=1'):
            with self.subTest(query=query):
                with self.assertRaises(ValueError):
                    validated_query(query)

    def test_valid_and_legacy(self):
        for query in ('', 'seed=0&hc=1&greedy=0', 'greedy=legacy&hc=1'):
            self.assertIsInstance(validated_query(query), dict)

    def test_export_control(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn('id="synthetic-factorial-csv"', (root / 'templates/v113.html').read_text(encoding='utf8'))
        self.assertIn('factorialCSVRows=ARMS.flatMap', (root / 'assets/benchmark_ui.js').read_text(encoding='utf8'))
