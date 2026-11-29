"""Synthesis acceptance tests; full suite also runs in dedicated CI."""
import unittest

from experiments.operation_synthesis_e40 import (
    EXPERIMENTS, CONTRASTS, compare, digest, validate_report, markdown,
)


class SynthesisTests(unittest.TestCase):
    def example(self):
        return {"status": "SIMULATED", "authority": "NONE", "seeds": 3,
                "rows": [{}], "paired": [
                    {"seed": i, "regime": "a",
                     "metrics": {"a": {"x": a}, "b": {"x": b}}}
                    for i, (a, b) in enumerate(((4, 1), (1, 2), (3, 3)), 1)]}

    def test_direction_and_negative_findings(self):
        report = self.example()
        a = compare(report, "a", "b", "x", 1)[0]
        b = compare(report, "a", "b", "x", -1)[0]
        self.assertEqual((a["wins"], a["ties"], a["losses"]), (1, 1, 1))
        self.assertAlmostEqual(a["mean_advantage"], 2 / 3)
        self.assertEqual(a["finding"], "positive")
        self.assertEqual(b["finding"], "negative")
        self.assertAlmostEqual(b["mean_advantage"], -2 / 3)
        self.assertEqual(b["min_advantage"], -3)
        self.assertIn("negative", markdown({"seeds": 3,
                      "comparisons": [{"experiment": "test", **b}], "limitations": []}))

    def test_pair_integrity_and_digest(self):
        report = self.example()
        validate_report(report, 3, 1, 1)
        self.assertEqual(digest(report), digest(dict(reversed(list(report.items())))))
        report["paired"][1]["seed"] = 1
        with self.assertRaises(ValueError):
            validate_report(report, 3, 1, 1)
        with self.assertRaises(ValueError):
            compare(report, "a", "b", "x", 1)

    def test_stratification_and_topology(self):
        rows = [{"seed": 1, "regime": r, "outcomes": {
                    "tiles": {"metrics": {"p": {"x": a}}},
                    "rewired": {"metrics": {"p": {"x": b}}}}}
                for r, a, b in (("stable", 1, 0), ("drift", 0, 1))]
        result = compare({"seeds": 1, "paired": rows}, "tiles/p", "rewired/p", "x", 1)
        self.assertEqual([r["finding"] for r in result], ["negative", "positive"])

    def test_inventory(self):
        self.assertEqual(len(EXPERIMENTS), 8)
        self.assertEqual(sum(e[2] for e in EXPERIMENTS), 305)
        self.assertEqual({e[0] for e in EXPERIMENTS}, {c[0] for c in CONTRASTS})
        self.assertEqual(len(set(CONTRASTS)), len(CONTRASTS))
