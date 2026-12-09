import unittest
from lifetime_study import live_path

class TestRelayConnectivity(unittest.TestCase):

    def test_dead_relay_excluded(self):
        parent = {1: 2, 2: 3, 3: 0}
        links = {(1, 2): 1.0, (2, 3): 1.0, (3, 0): 1.0}
        self.assertTrue(live_path(1, parent, links, {1, 2, 3}))
        self.assertFalse(live_path(1, parent, links, {1, 3}))
        self.assertFalse(live_path(1, parent, links, {2, 3}))
