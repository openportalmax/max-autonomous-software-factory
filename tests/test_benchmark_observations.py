import unittest

from tools.benchmark_observations import complexity


class ObservationTests(unittest.TestCase):
    def test_nested_decisions_are_not_charged_to_parent_or_double_counted(self):
        metrics = complexity(b"""
import os, sys
from os import path

def outer(a, b):
    def inner(values):
        return [v for v in values if v]
    if a and b or a:
        return inner(b)
""")
        self.assertEqual(metrics["decisions"], {"outer:5": 3, "inner:6": 2})
        self.assertEqual(metrics["fan_out"], 2)
