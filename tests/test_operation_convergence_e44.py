"""Tests for the governed Convergence boundary."""
import copy
import importlib.util
import unittest

from experiments.operation_convergence_e44 import (
    CHECKS, MEMORY_REVISION, REQUESTS, commitment, validate_receipt, review, run,
)


def fixture_receipt():
    phases = {name: dict.fromkeys(keys, True) for name, keys in CHECKS.items()}
    phases["create"].update(parent_observation=[11, 0, 0, 1],
                            child_observation=[12, 0, 1, 2])
    phases["revoke"]["main_only_restore"] = False
    return {"schema": "operation-continuum-e43-v1", "status": "SIMULATED",
            "authority": "NONE", "expected_memory_revision": MEMORY_REVISION,
            "phases": phases, "limitations": ["Synthetic fixture only."]}


class ConvergenceTests(unittest.TestCase):
    def test_receipt_and_strict_denials(self):
        receipt = fixture_receipt()
        self.assertEqual(validate_receipt(receipt), commitment(receipt))
        for key, value in (("authority", "LIVE"), ("status", "COMPLETE"),
                           ("expected_memory_revision", "untrusted")):
            altered = dict(receipt, **{key: value})
            with self.assertRaises(ValueError):
                validate_receipt(altered)
        for phase, keys in CHECKS.items():
            for key in keys:
                altered = copy.deepcopy(receipt)
                altered["phases"][phase][key] = False
                with self.assertRaises(ValueError):
                    validate_receipt(altered)
        altered = copy.deepcopy(receipt)
        altered["permissions"] = ["genesis.live.execute"]
        with self.assertRaises(ValueError):
            validate_receipt(altered)
        altered = copy.deepcopy(receipt)
        altered["phases"]["create"]["child_observation"][0] = 11
        with self.assertRaises(ValueError):
            validate_receipt(altered)

    @unittest.skipUnless(importlib.util.find_spec("phios"), "native PhiOS not provisioned")
    def test_native_governance(self):
        result = review(fixture_receipt())
        self.assertEqual(result["status"], "HELD")
        self.assertEqual(result["authority"], "NONE")
        self.assertFalse(result["executor_entered"])
        self.assertFalse(result["evidence_independently_verified"])
        self.assertEqual(len(result["decisions"]), len(REQUESTS))
        for item in result["decisions"]:
            self.assertFalse(item["permission"]["allowed"])
            self.assertFalse(item["permission"]["granted"])
            self.assertEqual(item["effects"]["status"], "CLASSIFIED")
            self.assertFalse(item["effects"]["execution_authority"])
        self.assertEqual(len(result["negative_controls"]), 3)
        for value in result["negative_controls"].values():
            self.assertEqual(value["status"], "BLOCKED")

    @unittest.skipUnless(importlib.util.find_spec("phios") and
                         importlib.util.find_spec("phimemory9"),
                         "native dependencies not provisioned")
    def test_native_end_to_end(self):
        result = run()
        self.assertEqual(result["continuity_sha256"], commitment(result["continuity"]))
        self.assertEqual(result["status"], "HELD")
        self.assertEqual(result["authority"], "NONE")
        self.assertFalse(result["executor_entered"])
        self.assertEqual(result["integration_scope"]["PhiStream"],
                         "deferred; inference is outside this fixture")
