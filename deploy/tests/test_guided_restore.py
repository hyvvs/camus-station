"""Synthetic recovery boundaries, without starting Docker."""
from contextlib import ExitStack
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import guided_restore as guided
import check_restored_providers as providers


class GuidedStorage(unittest.TestCase):
    def setUp(self):
        self.config = {"volumes": {k: {} for k in guided.VOLUMES},
                       "services": {"gateway": {"image": "sha256:" + "0"*64}}}
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(guided, "guard_local_desktop_storage"))

    def test_isolated_sources_and_recovered_targets(self):
        with patch.object(guided, "hold_volumes") as hold, patch.object(guided, "restore") as restore:
            source = guided.storage(self.stack, self.config)
            self.assertEqual(set(source), guided.VOLUMES)
            with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                guided.storage(self.stack, self.config, {})
            restore.assert_not_called()
            destination = guided.storage(self.stack, self.config, dict.fromkeys(source))
            self.assertTrue(set(source.values()).isdisjoint(destination.values()))
            for key, name in destination.items():
                self.assertEqual(self.config["volumes"][key], {"name": name, "external": True})
            self.assertEqual(hold.call_args.kwargs["sizes"], restore.call_args.kwargs["sizes"])
            self.assertGreater(hold.call_args.kwargs["sizes"]["tutor-data"], 2048)

    def test_refuse_owner_input_before_container_or_volume_action(self):
        self.config["volumes"]["gateway-state"] = {"name": providers.OWNER + "gateway-state"}
        with patch.object(providers, "docker") as docker:
            with self.assertRaisesRegex(RuntimeError, "Unexpected storage"):
                guided.storage(self.stack, self.config)
            run, prefix, names = guided.names(guided.VOLUMES)
            names["gateway-state"] = providers.OWNER + "gateway-state"
            with self.assertRaisesRegex(RuntimeError, "Only fresh"):
                providers.hold_volumes(self.stack, run, prefix, names, "image")
            docker.assert_not_called()

    def test_no_shutdown_outside_synthetic_project(self):
        compose = Mock()
        with self.assertRaisesRegex(RuntimeError, "Not a synthetic"):
            guided.cold_copy(self.stack, guided.ROOT, self.config, {}, compose, None)
        compose.assert_not_called()
