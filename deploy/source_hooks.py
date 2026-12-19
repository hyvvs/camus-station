"""Private local image inputs for the reviewed Chat hooks."""
import hashlib
import json
from pathlib import Path

if __package__:
    from .adapt_native_identity import prepare
else:
    from adapt_native_identity import prepare

ROOT = Path(__file__).resolve().parents[1]
BASE = Path("deeptutor/services")
TURNS = "deeptutor/services/session/turns/"
FILES = {TURNS+"request_preparer.py", TURNS+"executor.py"}


def chat_hooks(folder=None):
    """Apply the same reviewed branding manifest as the complete native build."""
    manifest = json.loads((ROOT/"deploy/native-identity.json").read_bytes())
    brand = json.loads((ROOT/"apps/shell/lib/brand.json").read_bytes())
    manifest["files"] = [row for row in manifest["files"] if row["file"] in FILES]
    checked = prepare(ROOT/"upstream/deeptutor", manifest, brand)
    if set(checked) != FILES:
        raise ValueError("Both Chat turn hooks must be reviewed before packaging")
    hint = BASE/"chat_hints.py"
    checked[hint.as_posix()] = (ROOT/"upstream/deeptutor"/hint).read_text(encoding="utf-8")
    hashes = {}
    for path, data in checked.items():
        name = Path(path).name
        branded = data.encode("utf-8")
        hashes[name] = hashlib.sha256(branded).hexdigest()
        if folder:
            target = folder / Path(path).relative_to(BASE)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(branded)
    return hashes
