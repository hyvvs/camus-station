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

    def test_reader_upgrade_is_explicit_stable_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder).resolve() / "owner.env"
            config.write_bytes(b"# synthetic\r\nGATEWAY_LOCAL_SUBJECT='existing-owner'\r\n")
            before = config.read_bytes()
            reader = config.with_suffix(".skills.env")
            self.assertNotIn(str(reader), provision.installed_compose_args("test", config, upgrade=True))
            config.with_suffix(".runtime.json").write_text('{"version":1,"profile":"continuous"}')
            self.assertNotIn(str(reader), provision.installed_compose_args("test", config))
            self.assertFalse(reader.exists())
            args = provision.installed_compose_args("test", config, upgrade=True)
            self.assertEqual(args[args.index("--env-file")+2:args.index("--env-file")+4], ["--env-file", str(reader)])
            initial = reader.read_bytes()
            self.assertEqual(provision.installed_compose_args("test", config), args)
            self.assertEqual(provision.installed_compose_args("test", config, upgrade=True), args)
            self.assertTrue(initial == reader.read_bytes())
            self.assertEqual(config.read_bytes(), before)
            for bad in [b"", initial + b"OTHER=unexpected\n", initial * 2]:
                reader.write_bytes(bad)
                with self.assertRaises(RuntimeError):
                    provision.installed_compose_args("test", config, upgrade=True)
                self.assertTrue(reader.read_bytes() == bad)
            reader.write_bytes(initial)
            config.write_bytes(before + initial)
            with self.assertRaises(RuntimeError):
                provision.installed_compose_args("test", config, upgrade=True)
            self.assertTrue(config.read_bytes() == before + initial)

    def test_concurrent_reader_upgrade_and_interrupted_publish(self):
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder).resolve() / "owner.env"
            config.write_text("# legacy")
            reader = config.with_suffix(".skills.env")
            with patch.object(provision.os, "link", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    provision.classroom_reader_file(config, upgrade=True)
            self.assertEqual(list(config.parent.iterdir()), [config])
            with ThreadPoolExecutor(4) as executor:
                results = list(executor.map(lambda _: provision.classroom_reader_file(config, upgrade=True), range(8)))
            self.assertEqual(set(results), {reader})
            self.assertEqual(set(config.parent.iterdir()), {config, reader})
            config.write_bytes(reader.read_bytes())
            reader.unlink()
            self.assertIsNone(provision.classroom_reader_file(config, upgrade=True))
            self.assertFalse(reader.exists())

    def test_cli_build_interruption_preserves_reader_and_owner_on_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder).resolve() / "owner.env"
            config.write_bytes(b"# original owner settings\r\n")
            receipt = config.with_suffix(".runtime.json")
            receipt.write_text('{"version":1,"profile":"native-personal"}')
            original = config.read_bytes(), receipt.read_bytes()
            reader = config.with_suffix(".skills.env")
            with patch.object(provision, "ENV_FILE", config), patch.object(provision, "run") as docker:
                def command(action, expected=0):
                    with patch.object(sys, "argv", ["provision", action]), patch("builtins.print"):
                        self.assertEqual(provision.main(), expected)
                    self.assertTrue(original == (config.read_bytes(), receipt.read_bytes()))
                command("start")
                self.assertIn("--no-recreate", docker.call_args.args[0])
                command("stop")
                self.assertFalse(reader.exists())
                docker.reset_mock()
                docker.side_effect = RuntimeError("interrupted build")
                command("rebuild", 1)
                self.assertEqual(docker.call_count, 1)
                self.assertEqual(docker.call_args.args[0][-1], "build")
                key = reader.read_bytes()
                docker.side_effect = None
                command("start")
                command("rebuild")
                command("stop")
                self.assertTrue(reader.read_bytes() == key)
                for call in docker.call_args_list:
                    args = call.args[0]
                    self.assertIn("deploy/compose.native-personal-local.yaml", args)
                    self.assertIn(str(reader), args)
                    self.assertFalse({"down", "--volumes", "--renew-anon-volumes"} & set(args))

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
