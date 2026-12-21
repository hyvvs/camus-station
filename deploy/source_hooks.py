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
    # A stand-alone worker can import the native classes without ever running
    # the API installer. Give those extension points a conservative default.
    # An installed worker replaces both defaults with the reviewed handlers.
    # The packaged worker owns the live turn. Verify a kept skill before
    # constructing its manifest and again after each learner input wait.
    worker = checked[TURNS+"executor.py"]
    start = "            skills_manifest = skill_manifest()"
    resume = "                return await reply_queue.get()"
    dispatch = "            context = UnifiedContext("
    if any(worker.count(anchor) != 1 for anchor in (start, resume, dispatch)):
        raise ValueError("Review native skill dispatch and input resumption")
    worker = worker.replace(start, """            skill_check = getattr(self, "camus_check_skill_job", None)
            skill_pin = await skill_check(self.store, session_id, turn_id) if skill_check else None
""" + start)
    worker = worker.replace(dispatch, """            if skill_check and await skill_check(self.store, session_id, turn_id, skill_pin) != skill_pin:
                raise RuntimeError("The conversation skill changed. Reopen Skills before continuing.")
""" + dispatch)
    checked[TURNS+"executor.py"] = worker.replace(resume, """                reply = await reply_queue.get()
                if skill_check and skill_pin is not None:
                    await skill_check(self.store, session_id, turn_id, skill_pin)
                    await self.skill_manifest_extension(self.store, session_id, "")
                return reply""")
    checked[TURNS+"executor.py"] += """

async def _camus_unconfigured(self, execution):
    session = await self.store.get_session(execution.session_id)
    if (not session or (session.get("preferences") or {}).get("camus_passage") is not None
            or "_camus_passage" in execution.payload):
        raise RuntimeError("Resume this passage in Camus Station.")
    if ((session.get("preferences") or {}).get("camus_skill_chat") or {}).get("bindings"):
        raise RuntimeError("Resume this skill in Camus Station.")
    return False


TurnExecutor.source_execution_extension = _camus_unconfigured
"""
    checked[TURNS+"request_preparer.py"] += """

def _camus_unconfigured(*args, **kwargs):
    raise RuntimeError("Resume this passage in Camus Station.")


TurnRequestPreparer.restrict_turn = staticmethod(_camus_unconfigured)
"""
    hint = BASE/"chat_hints.py"
    checked[hint.as_posix()] = (ROOT/"upstream/deeptutor"/hint).read_text(encoding="utf-8")
    # Package the projection alongside the reader. A process importing Memory
    # directly must see the same policy before its first read, even without
    # uvicorn, the API bootstrap, /bridge on sys.path, or a connected account.
    reader = BASE/"memory/snapshot/adapters.py"
    source = (ROOT/"upstream/deeptutor"/reader).read_text(encoding="utf-8")
    if hashlib.sha256(source.encode()).hexdigest() != "b83c5bc41f5e05b7b50ebbdc0dc78aa448a13475bdb668357567f7463a48fc59":
        raise ValueError("Review updated native Memory readers before packaging")
    checked[reader.as_posix()] = source + """
import sys as _camus_sys
from .camus_source_memory import install as _camus_install
_camus_install(_camus_sys.modules[__name__])
"""
    checked[reader.with_name("camus_source_memory.py").as_posix()] = (
        ROOT/"services/native-engine/source_memory.py").read_text(encoding="utf-8")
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
