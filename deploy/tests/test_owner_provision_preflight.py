"""Credential-safe regression tests; no actual Docker calls or state writes."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import provision_local_owner as provision


class PreflightTests(unittest.TestCase):
    def test_unavailable_engine_message_is_safe(self):
        failure = subprocess.CompletedProcess(
            ["docker", "info"], 1, "",
            "failed to connect to the Docker API: dockerDesktopLinuxEngine; synthetic-private-value",
        )
        with patch.object(provision.subprocess, "run", return_value=failure):
            with self.assertRaises(RuntimeError) as caught:
                provision.run(["docker", "info"])
        self.assertIn("Start Docker Desktop", str(caught.exception))
        self.assertNotIn("synthetic-private-value", str(caught.exception))

    def test_other_docker_error_stays_redacted(self):
        failure = subprocess.CompletedProcess(["docker"], 1, "", "synthetic-private-value")
        with patch.object(provision.subprocess, "run", return_value=failure):
            with self.assertRaisesRegex(RuntimeError, r"Docker step failed \(exit 1\)") as caught:
                provision.run(["docker"])
        self.assertNotIn("synthetic-private-value", str(caught.exception))

    def test_non_linux_engine_rejected_before_provisioning(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "owner.env"
            with patch.object(provision, "run", return_value="windows\n") as run:
                with self.assertRaisesRegex(RuntimeError, "requires Linux containers"):
                    provision.ensure_fresh("synthetic-project", config, 8081)
            run.assert_called_once_with(["docker", "info", "--format", "{{.OSType}}"], timeout=30)
            self.assertFalse(config.exists())


if __name__ == "__main__":
    unittest.main()
