"""Isolated worker fixture. Supplied on stdin only to the private restore stack."""
from dataclasses import replace
import io
import json
import sys
import zipfile


def run(stage, previous):
    from credential_vault import CredentialVault
    from identity import GatewayConfig
    from skill_archives import inspect_zip
    from skill_chats import SkillChats
    from skill_delegations import pending
    from skill_permissions import ReviewedSkill, SkillPermissions
    from skill_preferences import SkillPreferences
    from skill_registry import SkillRegistry, ReviewedImport
    from skill_turns import SkillTurns, SkillDispatch, ReviewedManifest, SelectionError

    cfg = GatewayConfig.from_env()
    assert cfg.local_workspace and stage in ("request", "decide", "resume", "withdrawn")
    root = cfg.state_dir / "synthetic-worker"
    registry = SkillRegistry(root / "skills")
    policy = SkillPermissions(root / "permissions")
    owner, workspace = cfg.local_subject, "personal"
    manifests = {}
    steps = []
    for name in ("guide", "reader"):
        if stage == "request":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as archive:
                archive.writestr("SKILL.md", "Synthetic study exercise.")
                archive.writestr("LICENSE", "Synthetic fixture notice")
            data = buf.getvalue()
            registry.install(owner, data, ReviewedImport(inspect_zip(data).sha256, "SKILL.md", name,
                name, ("MIT",), ("LICENSE",), "fixture", "TEST-REVIEW", True))
            registry.set_enabled(owner, workspace, name, True, expected_revision=0)
        ref = registry.detail(owner, name, workspace=workspace)["versionRef"]
        auth = ReviewedSkill(name, ref, frozenset({"network"}), verified_source="fixture/" + name)
        manifest = dict(id=name, description="Study exercise", commands=[dict(name="start")],
                        default_command="start")
        manifests[owner, name, ref] = ReviewedManifest(manifest, auth)
        steps.append(SkillDispatch(name, name + " agent", name, ref, auth.capabilities,
                                   "synthetic schedule" if name == "guide" else None))
    turns = SkillTurns(registry, SkillChats(root / "chats"), policy, SkillPreferences(root / "prefs"),
                       lambda *key: manifests.get(key), review_store=CredentialVault(root, cfg.session_secret))
    if stage == "request":
        chat = turns.create_chat(owner, workspace, skill_id="guide")["chatId"]
        policy.decide(owner, workspace, chat, manifests[owner, "guide", steps[0].version_ref].authorization,
                      "always-allow")
    else:
        chat = previous["chat"]
    scope = owner, workspace, chat
    engines = ("tutor", "classroom")

    def denied(callback):
        try:
            callback()
        except SelectionError:
            return
        raise AssertionError("Unexpected permission")

    if stage == "request":
        for engine in engines:
            turns.prepare_dispatch(*scope, engine=engine, steps=steps[:1])
            denied(lambda: turns.prepare_dispatch(*scope, engine=engine, steps=steps))
    requests = {i["engine"]: (i, grant) for i, _, grant in pending(policy, *scope, turns)}
    assert set(requests) == set(engines)
    tokens = {engine: pair[0]["token"] for engine, pair in requests.items()}
    assert len(set(tokens.values())) == 2 and (not previous or tokens != previous["tokens"])
    result = dict(chat=chat, tokens=tokens, pins=previous.get("pins", {}))
    if stage == "decide":
        assert all(item["status"] == "ask" for item, _ in requests.values())
        policy.decide(*scope, requests["tutor"][1], "always-allow")
        denied(lambda: turns.prepare_dispatch(*scope, engine="classroom", steps=steps))
        policy.set_trusted_source(owner, workspace, "fixture/reader", True)
        result["pins"] = {e: turns.prepare_dispatch(*scope, engine=e, steps=steps) for e in engines}
    elif stage in ("resume", "withdrawn"):
        def resume(engine, assignment=steps):
            return turns.resume_dispatch(*scope, engine=engine, steps=assignment, pin=result["pins"][engine])
        if stage == "resume":
            for engine in engines:
                assert resume(engine)
                denied(lambda: resume(engine, [steps[0], replace(steps[1], agent_id="another")]))
            policy.revoke(owner, workspace, requests["tutor"][1])
            policy.set_trusted_source(owner, workspace, "fixture/reader", False)
        else:
            policy.set_trusted_source(owner, workspace, "fixture/reader", True)
        for engine in engines:
            denied(lambda: resume(engine))
    return result


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1], json.loads(sys.argv[2]))))
