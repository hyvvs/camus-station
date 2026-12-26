"""Review only server-resolved permissions for packages installed in General."""
import hashlib
import hmac
import json

from fastapi import Depends, HTTPException, Request, Response

from deeptutor_client import git_blob, SOCRATIC_BLOB, LICENSE_BLOB, SOCRATIC_COMMIT
from skill_delegations import pending
from skill_registry import SkillRegistry, SkillNotFound, _LOCK as packages_lock
from skill_chats import SkillChats, ChatNotFound, _LOCK as chats_lock
from skill_permissions import CAPABILITIES, ReviewedSkill, SkillPermissions, _LOCK as policy_lock


SPACE = "personal"


def reviewed_authorization(registry, owner, row):
    """Use only the same independently pinned manifest as the worker."""
    name, version = row["skillId"], row["versionRef"]
    if name != "socratic-tutor":
        return None
    data = registry.verified_package(owner, name, version)
    notice = registry.read(owner, name, "LICENSE.md", version_ref=version, inherited_notice=True)
    if git_blob(data["SKILL.md"]) != SOCRATIC_BLOB or git_blob(notice) != LICENSE_BLOB:
        return None
    return ReviewedSkill(name, version, frozenset(), starter_pack=True,
                         verified_source="github.com/janestreet/agent_skills@" + SOCRATIC_COMMIT)


def check_launch(policy, owner, chat, version):
    skill = ReviewedSkill("socratic-tutor", version, frozenset(), starter_pack=True)
    if policy.evaluate(owner, SPACE, chat, skill).status != "approved":
        raise HTTPException(409, "Socratic tutor is blocked. Review skill permissions to continue.")


def register_access(app, config, csrf, current):
    from personal_skills import instructions

    @app.post("/gateway/skill-library/permissions/{operation}")
    async def permissions(operation: str, request: Request, response: Response, principal=Depends(csrf)):
        response.headers["Cache-Control"] = "private, no-store"
        if not config.continuous_frontend or operation not in {"review", "decide"}:
            raise HTTPException(404, "Not found")
        if principal.origin != config.authority_origin or request.query_params:
            raise HTTPException(403, "Use Skills in General.")
        data = await instructions(request)
        fields = {"chatId"} if operation == "review" else {"chatId", "skillId", "decision", "review"}
        chat_id = data.get("chatId")
        if (set(data) != fields or (chat_id is not None and
                (not isinstance(chat_id, str) or not chat_id or len(chat_id) > 64))
                or (operation == "decide" and (not isinstance(data["review"], str)
                    or not isinstance(data["decision"], str)
                    or not (data["skillId"] is None or isinstance(data["skillId"], str))))):
            raise HTTPException(400, "Review permissions again.")
        root, owner = config.state_dir, principal.owner_id
        registry = SkillRegistry(root / "skills")
        policy = SkillPermissions(root / "skill-permissions")
        chats = SkillChats(root / "skill-chats")

        def active():
            if current(request).session_hash != principal.session_hash:
                raise HTTPException(401, "Session changed. Reopen Skills.")

        def snapshot():
            state, stamp = policy.review_state(owner, SPACE)
            chat = chats.get(owner, SPACE, chat_id) if chat_id else None
            assignments = {item["skillId"]: item["versionRef"] for item in chat["bindings"]} if chat else {}
            rows, grants, workers = [], {}, {}
            sources = set(state["trustedSources"])
            requests = {}
            for info, conversation, scoped in pending(policy, owner, SPACE, chat_id, app.state.skill_dispatch):
                requests[info["token"]] = (info, conversation, scoped)
                if info["source"]:
                    sources.add(info["source"])
            for row in registry.list(owner, workspace=SPACE):
                name, version = row["skillId"], row["versionRef"]
                if chat and assignments.get(name) != version:
                    continue
                grant = reviewed_authorization(registry, owner, row)
                guidance = False
                if grant is None and not chat and config.local_workspace:
                    from skill_guidance import reviewed
                    projection = reviewed(registry, owner, row)
                    if projection:
                        guidance = True
                        grant = projection[0]
                if grant is None:
                    if not chat:
                        from skill_imports import origin_for
                        origin = origin_for(registry, owner, row)
                        if origin and origin.pin():
                            registry.verified_package(owner, name, version)
                            sources.add(origin.pin())
                    # An archive safety review is not a capability manifest.
                    continue
                if not guidance and (grant.skill_id, grant.version) != (name, version):
                    raise ValueError("review changed")
                grants[name] = grant
                if (not chat and config.local_workspace and owner == config.local_subject
                        and grant.starter_pack and name == "socratic-tutor" and not grant.capabilities):
                    from skill_guidance import WORKERS, ready, worker_offer
                    for worker, (engine, _, _) in WORKERS.items():
                        if ready(engine) and (engine != "tutor" or len(config.internal_secret) >= 32):
                            offer, scoped = worker_offer(policy, owner, row, grant, worker)
                            if not offer.get("savesFor") or not offer["blocked"]:
                                workers[offer["token"]] = (offer, scoped)
                if grant.verified_source:
                    sources.add(grant.verified_source)
                decision = policy.evaluate(owner, SPACE, chat_id or "workspace", grant)
                unattended = policy.evaluate(owner, SPACE, chat_id or "workspace", grant, scheduled=True)
                rows.append(dict(skillId=name, name=row["displayName"], versionRef=version,
                    installationId=row["installationId"], revision=row["revision"],
                    scopeRevision=row["enablementRevision"], enabled=row["enabled"],
                    capabilities=sorted(grant.capabilities), starter=grant.starter_pack,
                    workspace=state["workspace"].get(grant.key()),
                    status=("ask" if guidance and grant.key() not in state["workspace"] else decision.status),
                    scheduled="denied" if guidance else unattended.status,
                    **({"guidance": True} if guidance else {}),
                    chatChoice=policy.chat_choice(state, chat_id, grant) if chat else None))
            source_keys = {"source:" + hashlib.sha256(name.encode()).hexdigest(): name
                           for name in sorted(sources)} if not chat else {}
            result = dict(trustAll=state["trustAll"], packages=rows,
                          requests=[item[0] for item in requests.values()],
                          sources=[dict(token=key, source=value, trusted=value in state["trustedSources"])
                                   for key, value in source_keys.items()])
            if not chat_id and config.local_workspace and owner == config.local_subject:
                result["pausedOperations"] = policy.paused_operations(owner, SPACE)
            if workers:
                result["workers"] = [offer for offer, _ in workers.values()]
            material = [principal.session_hash, owner, SPACE, stamp, state, result,
                        [chat_id, chat["revision"], chat["bindings"]] if chat else None]
            result["review"] = hashlib.sha256(json.dumps(material, sort_keys=True,
                separators=(",", ":"), allow_nan=False).encode()).hexdigest()
            return result, grants, requests, source_keys, workers

        try:
            # One local gateway process. Keep the compare and durable write
            # together with version switches, chat edits and job checks.
            with packages_lock, chats_lock, policy_lock:
                active()
                result, grants, requests, sources, workers = snapshot()
                if operation == "review":
                    return result
                if not hmac.compare_digest(result["review"].encode(), data["review"].encode()):
                    raise HTTPException(409, "Permissions or the installed version changed. Review again.")
                active()
                name, choice = data["skillId"], data["decision"]
                if choice in ("pause-operation", "resume-operation"):
                    if "pausedOperations" not in result or name not in CAPABILITIES:
                        raise HTTPException(400, "Invalid worker operation.")
                    policy.set_worker_pause(owner, SPACE, name, choice == "pause-operation")
                elif name is None and not chat_id and choice in ("trust-all", "ask"):
                    policy.set_trust_all(owner, SPACE, choice == "trust-all")
                elif name is None and not chat_id and choice == "reset-agents":
                    policy.reset_delegations(owner, SPACE)
                elif name in sources and choice in ("trust-source", "remove-trust"):
                    policy.set_trusted_source(owner, SPACE, sources[name], choice == "trust-source")
                elif name in workers:
                    offer, scoped = workers[name]
                    if choice == "revoke":
                        policy.revoke(owner, SPACE, scoped)
                    elif choice == "always-allow" and not offer["blocked"]:
                        policy.decide(owner, SPACE, None, scoped, choice)
                    else:
                        raise HTTPException(409, "Check the worker and workspace permissions.")
                elif name in requests:
                    item, conversation, scoped = requests[name]
                    if choice == "revoke":
                        policy.revoke(owner, SPACE, scoped)
                    elif choice == "reset" and not chat_id:
                        policy.reset_workspace(owner, SPACE, scoped)
                    elif choice == "not-now":
                        policy.decide(owner, SPACE, conversation, scoped, choice)
                    elif (choice in ("allow", "always-allow") and not item["blocked"]
                          and (choice != "allow" or (not item["schedule"] and item["workspace"] is not False))
                          and (not chat_id or item["workspace"] is not False)):
                        policy.decide(owner, SPACE, conversation, scoped, choice)
                    else:
                        raise HTTPException(409, "Check the agent, schedule and workspace permissions.")
                elif name in grants:
                    grant = grants[name]
                    enabled = next(r["enabled"] for r in result["packages"] if r["skillId"] == name)
                    if choice not in ("revoke", "not-now", "reset") and not enabled:
                        raise HTTPException(409, "Enable this version in Skills before allowing it.")
                    if choice == "revoke":
                        policy.revoke(owner, SPACE, grant)
                    elif choice == "reset" and not chat_id:
                        policy.reset_workspace(owner, SPACE, grant)
                    elif choice == "always-allow" or (chat_id and choice in ("allow", "not-now")):
                        if chat_id and choice in ("allow", "always-allow") and policy.is_revoked(owner, SPACE, grant):
                            raise HTTPException(409, "Restore workspace access in Skills first.")
                        policy.decide(owner, SPACE, chat_id, grant, choice)
                    else:
                        raise HTTPException(400, "Choose a valid permission.")
                else:
                    raise HTTPException(400, "Choose a reviewed version.")
                policy.rotate_review(owner, SPACE)
                return snapshot()[0]
        except (ValueError, KeyError, TypeError, OSError, SkillNotFound, ChatNotFound):
            raise HTTPException(409, "Couldn’t verify these permissions. Refresh Skills.") from None
