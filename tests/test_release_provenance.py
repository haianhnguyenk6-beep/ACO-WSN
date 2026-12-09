import unittest
from app import validated_query

class ReleaseProvenanceTests(unittest.TestCase):

    def test_unknown_parameter_not_ignored(self):
        for query, allowed in [('greddy=1', {'greedy'}), ('hc=1', {'seed'}), ('rounds=99', {'seed'})]:
            with self.subTest(query=query):
                with self.assertRaises(ValueError):
                    validated_query(query, allowed)

    def test_locked_coverage_rejects_duplicate_filter(self):
        with self.assertRaises(ValueError):
            validated_query('set=validation&set=holdout', {'set'})

    def test_valid_subset(self):
        self.assertEqual(validated_query('seed=0&greedy=legacy&hc=0', {'seed', 'greedy', 'hc'}), {'seed': ['0'], 'greedy': ['legacy'], 'hc': ['0']})
