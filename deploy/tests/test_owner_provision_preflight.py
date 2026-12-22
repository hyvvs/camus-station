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
    def test_fresh_configuration_separates_classroom_reads_and_preserves_old_config(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "owner.env"
            provision.prepare_config(config, "synthetic", "private synthetic fixture", 18091)
            fields = dict(line.split("=", 1) for line in config.read_text().splitlines() if "=" in line)
            self.assertTrue(len(fields["CAMUS_CLASSROOM_SKILLS_KEY"].strip("'")) == 64)
            self.assertTrue(fields["CAMUS_CLASSROOM_SKILLS_KEY"] != fields["GATEWAY_INTERNAL_SECRET"])
            old = b"# existing fixture without a classroom reader\n"
            config.write_bytes(old)
            with self.assertRaises(FileExistsError):
                provision.prepare_config(config, "synthetic", "another synthetic fixture", 18091)
            self.assertEqual(config.read_bytes(), old)

    def test_existing_start_retains_only_explicit_reviewed_profile(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "owner.env"
            marker = config.with_suffix(".runtime.json")
            self.assertEqual(provision.installed_compose_args("test", config), provision.compose_args("test", config))
            marker.write_text(json.dumps({"version": 1, "profile": "native-personal"}))
            self.assertEqual(provision.installed_compose_args("test", config)[-4:], ["-f", "deploy/compose.continuous-local.yaml", "-f", "deploy/compose.native-personal-local.yaml"])
            for value in ({"version": 1, "profile": "../other"}, {"version": 1, "profile": "native-personal", "files": ["other"]}, {"version": True, "profile": "native-personal"}, {"version": 1, "profile": []}):
                marker.write_text(json.dumps(value))
                with self.assertRaises(RuntimeError):
                    provision.installed_compose_args("test", config)
            marker.write_text("{")
            with self.assertRaises(RuntimeError):provision.installed_compose_args("test", config)

    def test_ordinary_start_never_replaces_existing_containers_or_pulls(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "owner.env"
            config.write_text("# synthetic")
            with patch.object(provision, "ENV_FILE", config), patch.object(sys, "argv", ["provision", "start"]), patch.object(provision, "run", return_value="") as run:
                self.assertEqual(provision.main(), 0)
            command = run.call_args.args[0]
            self.assertIn("--no-recreate", command)
            self.assertEqual(command[-2:], ["--pull", "never"])
            self.assertNotIn("build", command)

    def test_unavailable_engine_message_is_safe(self):
        failure = subprocess.CompletedProcess(
            ["docker", "info"], 1, b"",
            b"failed to connect to the Docker API: dockerDesktopLinuxEngine; synthetic-private-value",
        )
        with patch.object(provision.subprocess, "run", return_value=failure):
            with self.assertRaises(RuntimeError) as caught:
                provision.run(["docker", "info"])
        self.assertIn("Start Docker Desktop", str(caught.exception))
        self.assertNotIn("synthetic-private-value", str(caught.exception))

    def test_other_docker_error_stays_redacted(self):
        failure = subprocess.CompletedProcess(["docker"], 1, b"", b"synthetic-private-value\x81")
        with patch.object(provision.subprocess, "run", return_value=failure):
            with self.assertRaisesRegex(RuntimeError, r"Docker step failed \(exit 1\)") as caught:
                provision.run(["docker"])
        self.assertNotIn("synthetic-private-value", str(caught.exception))

    def test_real_child_mixed_encoding_does_not_lose_output(self):
        output = provision.run([
            sys.executable, "-c",
            "import sys; sys.stdout.buffer.write(b'linux\\n'); "
            "sys.stderr.buffer.write(b'\\x81' * 60000)",
        ])
        self.assertEqual(output, "linux\n")

    def test_real_child_input_is_utf8_and_output_is_recoverable(self):
        output = provision.run([
            sys.executable, "-c",
            "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read() + b'\\x81')",
        ], input_text="caf\u00e9")
        self.assertEqual(output, "caf\u00e9\ufffd")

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
