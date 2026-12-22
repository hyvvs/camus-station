"""Copy one quiescent desktop volume into a new volume. Runs inside the pinned gateway only."""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys


def entries(root):
    # lstat every entry. Links are preserved as links and never traversed.
    pending = [root]
    while pending:
        path = pending.pop()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            pending.extend(sorted(path.iterdir(), reverse=True))
        elif not (stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)):
            raise ValueError("Unsupported volume entry")
        yield path, info


def fingerprint(root):
    digest = hashlib.sha256()
    links = {}
    for path, info in entries(root):
        fields = [str(path.relative_to(root)), info.st_mode, info.st_uid, info.st_gid, info.st_mtime_ns]
        if stat.S_ISLNK(info.st_mode):
            fields.append(os.readlink(path))
        if stat.S_ISREG(info.st_mode):
            fields.append(links.setdefault((info.st_dev, info.st_ino), fields[0]))
            with path.open("rb") as stream:
                fields.append(hashlib.file_digest(stream, "sha256").hexdigest())
        digest.update(repr(fields).encode("utf-8", "surrogatepass") + b"\0")
    return digest.digest()


def run(source, destination, mode):
    if mode == "fingerprint":
        return fingerprint(source).hex()
    if mode == "measure":
        return sum(max(entry.st_size, 4096) for _, entry in entries(source))
    if mode != "copy" or any(destination.iterdir()) or source.samefile(destination):
        raise ValueError("A fresh empty volume is required")
    before = fingerprint(source)
    subprocess.run(["cp", "-a", "--", str(source) + "/.", str(destination)], check=True)
    if before != fingerprint(destination) or before != fingerprint(source):
        raise ValueError("Volume changed during transfer")
    return "verified"


if __name__ == "__main__":
    print(run(Path("/previous"), Path("/replacement"), sys.argv[1]))
