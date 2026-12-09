import unittest
from app import validated_query

class MaximumAuditTests(unittest.TestCase):

    def test_malformed_query_not_ignored(self):
        for raw in ('seed=42&garbage', 'seed=42&hc', 'seed=%FF', 'seed=%', 'seed=42%2', 'seed=%GG', 'seed=42&'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    validated_query(raw, {'seed', 'hc'})

    def test_valid_percent_encoding(self):
        self.assertEqual(validated_query('se%65d=%34%32&hc=1', {'seed', 'hc'}), {'seed': ['42'], 'hc': ['1']})
