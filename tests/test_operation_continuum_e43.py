"""Continuum's synthetic source and optional pinned native fixture checks."""
import importlib.util
import unittest

from experiments.operation_continuum_e43 import observations, run


class ContinuumTests(unittest.TestCase):
    def test_synthetic_source(self):
        parent, child = observations()
        self.assertEqual((parent, child), observations())
        self.assertEqual(parent.origin, 0)
        self.assertEqual(child.origin, 0)
        self.assertLess(parent.tick, child.tick)
        self.assertEqual(child.tick, 12)
        self.assertNotEqual(parent.identity, child.identity)

    @unittest.skipUnless(importlib.util.find_spec("phimemory9"), "native dependency not provisioned")
    def test_native_process_continuity(self):
        result = run()
        self.assertEqual(result["authority"], "NONE")
        phases = result["phases"]
        self.assertTrue(phases["create"]["implicit_expression_denied"])
        self.assertTrue(phases["create"]["authenticated_reference_admitted"])
        self.assertTrue(phases["resume"]["restart_idempotent"])
        self.assertTrue(phases["resume"]["descendant_expression"])
        self.assertTrue(phases["resume"]["tamper_denied"])
        self.assertTrue(phases["resume"]["wrong_key_denied"])
        for stage in ("revoke", "restored"):
            self.assertTrue(phases[stage]["descendant_held"])
            self.assertTrue(phases[stage]["replay_denied"])
        self.assertTrue(phases["restored"]["main_only_restore"])
