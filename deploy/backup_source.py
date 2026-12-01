"""Back up committed source, including native shallow-history boundaries.

No credentials, untracked work, native data or browser state are collected.
The destination must be new. No source refs/config or existing backup changes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if result.returncode:
        # A Git diagnostic can include a private local path; keep it off logs.
        raise RuntimeError("Git source backup step failed: " + args[0])
    return result.stdout.decode("utf-8").strip()


def backup_source(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    root = Path(git(source, "rev-parse", "--show-toplevel")).resolve()
    if source != root or destination.is_relative_to(root):
        raise ValueError("Use the repository root and a new backup outside it")
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Commit or separately preserve uncommitted source before this committed-source backup")
    commit, refs = git(root, "rev-parse", "HEAD"), git(root, "show-ref", "--head")
    branch = git(root, "symbolic-ref", "-q", "HEAD") if git(root, "branch", "--show-current") else None
    destination.mkdir(parents=True, exist_ok=False)
    bundle, restore = destination / "source.bundle", destination / "source-restore.git"
    shallow = Path(git(root, "rev-parse", "--git-path", "shallow"))
    if not shallow.is_absolute():
        shallow = root / shallow
    boundaries = shallow.read_bytes() if shallow.is_file() else None
    git(root, "bundle", "create", str(bundle), "--all")
    git(root, "bundle", "verify", str(bundle))
    git(root, "init", "--bare", str(restore))
    git(restore, "bundle", "unbundle", str(bundle))
    if boundaries is not None:
        (destination / "source-shallow").write_bytes(boundaries)
        (restore / "shallow").write_bytes(boundaries)
    heads = git(restore, "bundle", "list-heads", str(bundle)).splitlines()
    for line in heads:
        sha, ref = line.split(" ", 1)
        if ref.startswith("refs/"):
            # Separate argv avoids Windows text-mode CRLF conversion of stdin.
            git(restore, "update-ref", ref, sha)
    if branch:
        git(restore, "symbolic-ref", "HEAD", branch)
    else:
        git(restore, "update-ref", "--no-deref", "HEAD", commit)
    git(restore, "fsck", "--full", "--no-reflogs")
    if git(restore, "rev-parse", "HEAD") != commit:
        raise RuntimeError("Restored source does not match the recorded commit")
    if (git(root, "rev-parse", "HEAD") != commit or git(root, "show-ref", "--head") != refs
        or (shallow.read_bytes() if shallow.is_file() else None) != boundaries
        or git(root, "status", "--porcelain", "--untracked-files=normal")):
        raise RuntimeError("Source changed during backup; do not accept this snapshot")
    digest = hashlib.sha256()
    with bundle.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    receipt = {"commit": commit, "headRef": branch, "bundleSha256": digest.hexdigest(),
               "originalShallowBoundaries": len(boundaries.splitlines()) if boundaries else 0,
               "offlineRestoreVerified": True,
               "historyScope": "All locally available objects and refs, with original shallow boundaries",
               "excludes": ["uncommitted source", "untracked/private configuration", "native data", "browser data"]}
    (destination / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = backup_source(args.source, args.destination)
    print("PASS committed source offline restore: " + result["commit"])
