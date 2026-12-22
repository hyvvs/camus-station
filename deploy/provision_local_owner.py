"""Explicit, fresh, persistent localhost owner setup; no model credentials.

Run from an interactive terminal, never pass a password as an argument.
This project is separate from the existing merge-kit-dev preview/volumes.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / "deploy" / "gateway.owner.env"
PROJECT = "merge-kit-local-owner"
PROFILES = ("local", "identity", "tutor-core", "classroom")
sys.path.insert(0, str(ROOT / "services" / "gateway"))
from identity import hash_password  # noqa: E402
import bcrypt  # noqa: E402

ALLOWED_ENV = (
    "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "HOME", "USERPROFILE",
    "HOMEDRIVE", "HOMEPATH", "TEMP", "TMP", "COMSPEC", "APPDATA",
    "LOCALAPPDATA", "PROGRAMDATA", "DOCKER_HOST", "DOCKER_CONTEXT",
    "DOCKER_CONFIG", "DOCKER_BUILDKIT", "BUILDKIT_PROGRESS", "PROGRAMFILES",
    "PROGRAMFILES(X86)", "PROGRAMW6432", "ALLUSERSPROFILE",
    "DOCKER_CLI_PLUGIN_EXTRA_DIRS",
)


def clean_env():
    return {**{k: os.environ[k] for k in ALLOWED_ENV if k in os.environ},
            "NEXT_TELEMETRY_DISABLED": "1"}


def run(args, *, input_text=None, timeout=120):
    # No CLI arguments contain credentials; capture output rather than expose
    # Docker's potentially sensitive interpolation/error diagnostics.
    # Docker/BuildKit can emit UTF-8 or non-UTF-8 console bytes. Capture bytes
    # so Windows' locale decoder cannot kill subprocess reader threads.
    result = subprocess.run(args, cwd=ROOT, env=clean_env(),
                            input=None if input_text is None else input_text.encode("utf-8"),
                            capture_output=True, timeout=timeout)
    stdout = result.stdout.decode("utf-8", errors="replace")
    stderr = result.stderr.decode("utf-8", errors="replace")
    if result.returncode:
        # Classify known transport failures without echoing Docker's raw
        # output, which can include interpolated private configuration.
        diagnostic = (stderr + stdout).casefold()
        if ("failed to connect to the docker api" in diagnostic
                or "cannot connect to the docker daemon" in diagnostic
                or "error during connect" in diagnostic
                or "dockerdesktoplinuxengine" in diagnostic and "cannot find" in diagnostic):
            raise RuntimeError(
                "Docker engine is unavailable. Start Docker Desktop (Linux containers), "
                "wait until `docker info` succeeds, then retry. No existing volumes will be reset."
            )
        raise RuntimeError(f"Docker step failed (exit {result.returncode}). Inspect local Docker status without sharing secrets.")
    return stdout


def compose_args(project, env_file):
    desktop = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / (
        "Docker/Docker/resources/cli-plugins/docker-compose.exe"
    )
    cli = [str(desktop)] if os.name == "nt" and desktop.is_file() else ["docker", "compose"]
    return [*cli, "--env-file", str(env_file), "-f", "deploy/compose.dev.yaml",
            "-f", "deploy/compose.owner-local.yaml", "-p", project,
            *[item for profile in PROFILES for item in ("--profile", profile)]]


def classroom_reader_file(env_file, *, upgrade=False):
    """Add one private dotenv alongside a legacy owner file on explicit rebuild only."""
    from tempfile import mkstemp

    key = b"CAMUS_CLASSROOM_SKILLS_KEY"
    target = env_file.with_suffix(".skills.env")
    if not upgrade and not os.path.lexists(target):
        return None

    def plain(path, limit):
        if (path.is_symlink() or not path.is_file() or path.resolve() != path.absolute()
                or path.stat().st_size > limit):
            raise RuntimeError("Review the private local setup before upgrading Skills.")
        return path.read_bytes()

    # Never rewrite the owner's dotenv or interpolate any of its other fields.
    original = plain(env_file, 1024 * 1024)
    present = re.findall(rb"(?m)^[ \t]*(?:export[ \t]+)?" + key + rb"\b[^\r\n]*", original)
    if present:
        if (len(present) != 1 or os.path.lexists(target) or not re.fullmatch(
                rb"[ \t]*(?:export[ \t]+)?" + key + rb"""[ \t]*=[ \t]*(['"]?)[a-zA-Z0-9_-]{32,256}\1[ \t]*""", present[0])):
            raise RuntimeError("Conflicting or incomplete Classroom reader settings. Existing settings were preserved.")
        return None
    if not os.path.lexists(target):
        if not upgrade:
            raise RuntimeError("The private Skills configuration changed during startup.")
        fd, draft = mkstemp(dir=target.parent, prefix="." + target.name + ".")
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(key + b"='" + secrets.token_hex(32).encode("ascii") + b"'\n")
                file.flush()
                os.fsync(file.fileno())
            if original != plain(env_file, 1024 * 1024):
                raise RuntimeError("Local configuration changed. Retry the upgrade.")
            try:
                os.link(draft, target)  # Atomic, exclusive publication. A racing rebuild reuses the winner.
            except FileExistsError:
                pass
        finally:
            Path(draft).unlink(missing_ok=True)
    if not re.fullmatch(key + rb"='[0-9a-f]{64}'\n", plain(target, 128)):
        raise RuntimeError("Invalid private Skills configuration. No credentials were replaced.")
    return target


def installed_compose_args(project, env_file, *, upgrade=False):
    """Retain an explicitly installed local profile across start/stop/rebuild.

    Fresh provisioning remains unchanged. This receipt never selects arbitrary
    files or enables an optional profile merely because its images exist.
    """
    args = compose_args(project, env_file)
    marker = Path(env_file).with_suffix(".runtime.json")
    if not marker.exists() and not marker.is_symlink():
        return args
    if marker.is_symlink() or marker.stat().st_size > 1024:
        raise RuntimeError("Invalid local runtime receipt; review the installed profile before starting.")
    try:
        value = json.loads(marker.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        raise RuntimeError("Invalid local runtime receipt; review the installed profile before starting.") from None
    profiles = {
        "continuous": ("deploy/compose.continuous-local.yaml",),
        "native-personal": ("deploy/compose.continuous-local.yaml", "deploy/compose.native-personal-local.yaml"),
    }
    if not isinstance(value, dict) or set(value) != {"version", "profile"} or type(value["version"]) is not int or value["version"] != 1 or not isinstance(value["profile"], str) or value["profile"] not in profiles:
        raise RuntimeError("Unknown local runtime receipt; refusing to replace the installed profile.")
    for file in profiles[value["profile"]]:
        if not (ROOT / file).is_file() or (ROOT / file).is_symlink():
            raise RuntimeError("Installed runtime overlay is missing; refusing a fallback to another profile.")
        args.extend(["-f", file])
    reader = classroom_reader_file(env_file, upgrade=upgrade)
    if reader:
        index = args.index("--env-file") + 2
        args[index:index] = ["--env-file", str(reader)]
    return args


def ensure_fresh(project, env_file, port):
    if env_file.exists() or env_file.is_symlink():
        raise RuntimeError("Owner config already exists; refusing to overwrite it.")
    if run(["docker", "info", "--format", "{{.OSType}}"], timeout=30).strip() != "linux":
        raise RuntimeError("This stack requires Linux containers. Switch Docker Desktop to Linux containers, then retry.")
    for cmd in (("ps", "-aq"), ("volume", "ls", "-q"), ("network", "ls", "-q")):
        if run(["docker", *cmd, "--filter", f"label=com.docker.compose.project={project}"]).strip():
            raise RuntimeError("Project has existing containers, volumes or networks; refusing to provision over them.")
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            raise RuntimeError("Requested loopback port is occupied; choose a different port.") from None


def prepare_config(env_file, username, password, port):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", username):
        raise ValueError("Use a local account name of 1–64 letters, digits, dots, underscores or hyphens.")
    if not 12 <= len(password) or len(password.encode("utf-8")) > 72:
        raise ValueError("Use a password of at least 12 characters and at most 72 UTF-8 bytes (native bcrypt limit).")
    auth = {"version": 1, "enabled": True, "username": username,
            "password_hash": bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii"),
            "token_expire_hours": 24, "cookie_secure": False, "private_login_hosts": []}
    values = {
        "MERGE_PROXY_PORT": str(port),
        "CLASSROOM_OWNER_BRIDGE_ENABLED": "1",
        "GATEWAY_LOCAL_USERNAME": username,
        "GATEWAY_LOCAL_SUBJECT": "local-owner-" + secrets.token_hex(16),
        "GATEWAY_LOCAL_PASSWORD_SCRYPT": hash_password(password),
        "GATEWAY_SESSION_SECRET": secrets.token_urlsafe(48),
        "GATEWAY_INTERNAL_SECRET": secrets.token_urlsafe(48),
        "CAMUS_CLASSROOM_SKILLS_KEY": secrets.token_hex(32),
        "PERSISTENCE_POSTGRES_PASSWORD": secrets.token_hex(32),
    }
    # Single-quoted dotenv values prevent Compose expanding '$' in scrypt.
    fd = os.open(env_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as file:
        file.write("# Private local owner configuration; do not commit or share.\n")
        file.writelines(f"{k}='{v}'\n" for k, v in values.items())
    return auth


KEY_BOOTSTRAP = '''
import os
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
path = '/state/openmaic-issuer-private.pem'
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'wb') as f:
    f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
'''
AUTH_BOOTSTRAP = '''
import json, os, sys
from pathlib import Path
path = Path('/app/data/user/settings/auth.json')
path.parent.mkdir(parents=True, exist_ok=True)
auth = json.load(sys.stdin)
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w', encoding='utf-8') as f:
    json.dump(auth, f)
'''


def bootstrap(project, env_file, auth):
    compose = compose_args(project, env_file)
    run([*compose, "config", "--quiet"])
    print("Building the local development images (no provider calls)...", flush=True)
    run([*compose, "build"], timeout=1800)
    print("Provisioning the new private gateway and native account volumes...", flush=True)
    run([*compose, "run", "--rm", "--no-deps", "-T", "--entrypoint", "python",
         "gateway", "-c", KEY_BOOTSTRAP])
    run([*compose, "run", "--rm", "--no-deps", "-T", "--entrypoint", "python",
         "tutor-core-api", "-c", AUTH_BOOTSTRAP], input_text=json.dumps(auth))
    print("Starting the new owner stack...", flush=True)
    run([*compose, "up", "-d", "--no-build"], timeout=300)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "start", "stop", "rebuild"))
    parser.add_argument("--port", type=int, default=8081, help="init only; local edge port")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Use a loopback port between 1024 and 65535.")
    try:
        if args.action == "init":
            ensure_fresh(PROJECT, ENV_FILE, args.port)
            username = "workspace-owner"
            password = secrets.token_urlsafe(32)  # Native bootstrap only; never a user account prompt.
            auth = prepare_config(ENV_FILE, username, password, args.port)
            del password
            bootstrap(PROJECT, ENV_FILE, auth)
            print(f"Local stack started at http://shell.localhost:{args.port}/. Wait for native readiness; the personal workspace opens directly.")
        else:
            if not ENV_FILE.is_file() or ENV_FILE.is_symlink():
                raise RuntimeError("No local owner config; run init once in an interactive terminal.")
            compose = installed_compose_args(PROJECT, ENV_FILE, upgrade=args.action == "rebuild")
            if args.action == "stop":
                run([*compose, "stop"], timeout=300)
            else:
                if args.action == "rebuild":
                    run([*compose, "build"], timeout=1800)
                    run([*compose, "up", "-d", "--no-build", "--pull", "never"], timeout=300)
                else:
                    # Start is recovery, not an upgrade. Compose versions can
                    # disagree about image-index versus platform-image labels
                    # even when configuration, image and volumes are identical.
                    run([*compose, "up", "-d", "--no-build", "--no-recreate", "--pull", "never"], timeout=300)
            print("Local owner stack command completed; persistent volumes preserved.")
        return 0
    except (RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
    except (OSError, subprocess.TimeoutExpired, KeyboardInterrupt, EOFError):
        print("Local owner operation interrupted or unavailable. Existing volumes/config are preserved.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
