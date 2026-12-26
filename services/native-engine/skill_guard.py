"""Native selections only narrow access. Re-resolve the actor and grants at use."""
from contextlib import contextmanager
from copy import copy
from contextvars import ContextVar, copy_context
import asyncio
from functools import wraps
from hashlib import sha256
import json
import os
import re


_STOP = "A selected skill changed or is unavailable. Reopen Skills and select it again."
_active = ContextVar("camus_active_skill_lease", default=None)
_occurrence = ContextVar("camus_schedule_occurrence", default=None)


def check_schedule():
    firing = _occurrence.get()
    if firing is not None:
        firing.check()


def _digest(*values):
    return "sha256:" + sha256(json.dumps(values, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


def _version(detail):
    # Same canonical instructions as the gateway's personal_skills.version_of.
    text = detail.content.replace("\r\n", "\n")
    if text.startswith("---\n"):
        _, separator, text = text[4:].partition("\n---\n")
        if not separator:
            raise RuntimeError(_STOP)
    return _digest(detail.name, detail.description, text.strip())


def _resolve():
    from deeptutor.multi_user.context import get_current_user
    from deeptutor.services.skill.runtime import runtime_skills, skill_sources
    from deeptutor.services.workspace.context import current_workspace_id

    actor = get_current_user().id
    workspace = current_workspace_id()
    resolved = runtime_skills()
    layers = {service.root: layer for service, _, layer in skill_sources(workspace_id=workspace)}
    return _digest(actor, workspace), {name: (layers[service.root], service)
                                       for name, service in resolved.items()}


_PACKAGE = re.compile(r"cs-[a-z0-9-]{1,28}-[0-9a-f]{20}")


def _personal():
    from deeptutor.multi_user.context import get_current_user_or_none
    from deeptutor.services.workspace.context import current_workspace_id
    actor = get_current_user_or_none()
    if (os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" or not actor or current_workspace_id()
            or _occurrence.get() is not None or isinstance(_active.get(), _AgentLease)):
        raise RuntimeError(_STOP)
    return actor.username


async def package_instructions(selected, snapshot, choices=None):
    if not snapshot:
        return []
    ids = [name for name in selected if _PACKAGE.fullmatch(name)
           and snapshot[1].get(name) == _digest("camus-package", name)]
    if not ids:
        return []
    import httpx
    try:
        async with httpx.AsyncClient(base_url="http://gateway:8000", timeout=6,
                                     trust_env=False, follow_redirects=False) as client:
            response = await client.post("/internal/skills/instructions/tutor",
                headers={"X-Camus-Reader": os.environ["GATEWAY_INTERNAL_SECRET"]},
                json={"owner": _personal(), "ids": ids})
            response.raise_for_status()
            rows = {item["id"]: item for item in response.json()}
            if set(ids) != set(rows) or any(row["versionRef"][7:27] != key[-20:] for key, row in rows.items()):
                raise ValueError
            for pick in choices or ():
                if pick["id"] in rows and (pick["layer"] != "package"
                                           or pick["versionRef"] != rows[pick["id"]]["versionRef"]):
                    raise ValueError
            return [rows[name] for name in ids]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise RuntimeError(_STOP) from None


def _snapshot(selected, choices=None):
    """No paths, instruction text or permission claims in the execution payload."""
    try:
        scope, available = _resolve()
        expected = {}
        if choices is not None:
            if not isinstance(choices, list) or len(choices) > len(selected):
                raise RuntimeError(_STOP)
            for item in choices:
                if set(item) != {"id", "layer", "versionRef"} or item["id"] in expected or item["id"] not in selected:
                    raise RuntimeError(_STOP)
                expected[item["id"]] = item
        pins = {}
        for name in selected or available:
            choice = expected.get(name)
            if name not in available and selected and _PACKAGE.fullmatch(name):
                from deeptutor.services.workspace.resources import current_resources
                _personal()
                allowed = current_resources().skills
                if allowed is not None and name not in allowed:
                    raise RuntimeError(_STOP)
                if choice and (choice["layer"] != "package" or not isinstance(choice["versionRef"], str)
                               or choice["versionRef"][7:27] != name[-20:]):
                    raise RuntimeError(_STOP)
                pins[name] = _digest("camus-package", name)
                continue
            layer, service = available[name]
            if choice and choice["layer"] != layer:
                raise RuntimeError(_STOP)
            # Builtins in an inherited catalog are immutable application files.
            # Keep their provenance so a later shadow cannot replace them.
            body = None
            if selected or layer != "builtin":
                detail = service.get_detail(name)
                if detail.name != name:
                    raise RuntimeError(_STOP)
                body = detail.content
            pins[name] = _digest(layer, str(service.root), body)
            if choice and choice["versionRef"] is not None:
                # The shared personal format intentionally omits native headers.
                # Other selections pin the exact runtime layer and content.
                if choice["versionRef"] != _digest(scope, pins[name]):
                    if layer != "account" or choice["versionRef"] != _version(detail):
                        raise RuntimeError(_STOP)
        return scope, pins
    except Exception:
        raise RuntimeError(_STOP) from None


def choice_version(name, layer):
    """Return an opaque decision only for the effective, permitted copy."""
    scope, pins = _snapshot([name], [{"id": name, "layer": layer, "versionRef": None}])
    return _digest(scope, pins[name])


def capture_chat(selected, choices):
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" and choices is None:
        return None
    return _snapshot(selected, choices)


_SAVED = "camus_skill_versions"


def reconcile_chat(snapshot, selected, choices, previous):
    """Match saved names one by one. A new pick can only replace its own pin."""
    if snapshot is None:
        return None
    scope, pins = snapshot
    prior = previous.get(_SAVED, {})
    if not isinstance(prior, dict):
        if selected:
            raise RuntimeError(_STOP)
        prior = {}
    # A legacy, unversioned picker can still start a turn. It cannot
    # acknowledge a changed saved copy on behalf of the learner.
    picked = {item["id"] for item in choices or () if item.get("versionRef") is not None
              or item.get("layer") == "builtin"}
    current = {}
    for name in selected:
        key = _digest(name)
        current[key] = _digest(scope, pins[name])
        if _PACKAGE.fullmatch(name) and pins[name] == _digest("camus-package", name):
            if name not in picked and prior.get(key) != current[key]:
                raise RuntimeError(_STOP)
        if key in prior and prior[key] != current[key] and name not in picked:
            raise RuntimeError(_STOP)
    return current


_LIMIT = "Study access changed. Reopen this conversation before continuing."


def policy_stamp():
    """Bind the effective native account restrictions, never private profile data."""
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1":
        return None
    from deeptutor.multi_user.context import get_current_user
    from deeptutor.multi_user.grants import load_grant
    from deeptutor.multi_user.learning_access import current_learning_policy

    policy = json.dumps(current_learning_policy(), sort_keys=True, separators=(",", ":"))
    user = get_current_user()
    if user.is_admin:
        return _digest(policy)
    # Mirror native tool_access semantics with a single normalized grant read.
    # An empty built-in list differs from inheritance. Absent MCP/CLI lists
    # already deny all. Reordering an identical grant must not cancel a turn.
    grant = load_grant(user.id)
    optional = grant.get("enabled_tools")
    return _digest(policy, None if optional is None else sorted(set(optional)),
                   sorted(set(grant.get("mcp_tools") or ())),
                   sorted(set(grant.get("cli_apps") or ())), grant.get("exec_enabled"))


def check_policy(stamp):
    if stamp is not None and policy_stamp() != stamp:
        raise RuntimeError(_LIMIT)


def session_stamp(preferences):
    return _digest(json.dumps([preferences.get(key) for key in
        ("workspace_id", "skills", "mcp", _SAVED, "camus_passage", "camus_skill_chat",
         "reading_material_id", "reading_workspace_id")], sort_keys=True, separators=(",", ":")))


@contextmanager
def chat_workspace(workspace):
    """Direct jobs may not have the request middleware's workspace context."""
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1":
        yield
        return
    from deeptutor.services.workspace.context import get_workspace_scope, workspace_context
    current = get_workspace_scope()
    if current is None:
        with workspace_context(workspace) as bound:
            if bound.archived:
                raise RuntimeError(_LIMIT)
            yield
    elif current.workspace_id == workspace and not current.archived:
        yield
    else:
        raise RuntimeError(_LIMIT)


async def retain_chat(store, session_id, previous, update, versions):
    """Under the native turn lease, reject stale writes without replacing preferences."""
    if versions is None:
        return
    latest = await store.get_session(session_id)
    if not latest or session_stamp(latest.get("preferences") or {}) != session_stamp(previous):
        raise RuntimeError(_STOP)
    if versions or _SAVED in previous:
        update[_SAVED] = versions


class _Lease:
    def __init__(self, snapshot, selected, policy=None, state=None):
        self.policy = policy
        self.state = state
        self.snapshot = snapshot
        self.selected = tuple(selected)
        self.closed = False
        self.guard_tools = os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1"
        if self.guard_tools:
            from deeptutor.services.camus_tool_guard import install
            install()
        self.parent = _active.get()
        try:
            self.task = asyncio.current_task()
        except RuntimeError:
            self.task = None
        self.scope = copy_context()

    async def current(self, store, session_id):
        if self.state is not None:
            session = await store.get_session(session_id)
            if not session or session_stamp(session.get("preferences") or {}) != self.state:
                raise RuntimeError(_LIMIT)
        self.check()
        rows = await package_instructions(self.selected, self.snapshot)
        if rows:
            self.check()
        return rows

    def check(self, service=None, name=None):
        if self.closed or (self.task is not None and self.task.cancelling()):
            raise RuntimeError(_STOP)
        check_schedule()
        if self.parent is not None:
            # Recheck the parent's own selection in its original context. The
            # child may narrow that selection, but may never add a new copy.
            parent = self.parent
            parent.scope.copy().run(parent.check)
            if parent.snapshot is not None and self.snapshot is not None:
                if (not self.snapshot or self.snapshot[0] != parent.snapshot[0]
                        or not self.snapshot[1].keys() <= parent.snapshot[1].keys()):
                    raise RuntimeError(_STOP)
                # Compare explicit pins even when the parent inherited builtins.
                if self.snapshot[1]:
                    names = list(self.snapshot[1])
                    if parent.scope.copy().run(_snapshot, names) != _snapshot(names):
                        raise RuntimeError(_STOP)
        check_policy(self.policy)
        if self.snapshot is None:
            return
        if _snapshot(self.selected) != self.snapshot:
            raise RuntimeError(_STOP)
        if service is not None:
            live = _resolve()[1].get(name)
            if not live or live[1].root != service.root or name not in self.snapshot[1]:
                raise RuntimeError(_STOP)


@contextmanager
def watch_chat(snapshot, selected, policy=None, state=None):
    if snapshot is None and os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
        # A detached worker cannot infer an earlier inherited catalog from
        # today's grants. Legacy clients get a snapshot at normal admission.
        raise RuntimeError(_STOP)
    lease = _Lease(snapshot, selected, policy, state)
    token = _active.set(lease)
    try:
        lease.check()
        yield lease
    finally:
        lease.closed = True
        _active.reset(token)


def _partner_tools(runner):
    config = runner.config

    def names(value):
        return None if value is None else sorted(set(value))

    owner_id = getattr(config, "owner_id", "")
    owner_policy = None
    if owner_id and not getattr(config, "workspace_id", ""):
        from deeptutor.multi_user.paths import user_context
        from deeptutor.services.partners.workspace_binding import workspace_owner
        with user_context(workspace_owner(owner_id)):
            owner_policy = policy_stamp()
    return _digest(getattr(config, "workspace_id", ""), owner_id, owner_policy,
                   names(getattr(config, "enabled_tools", None)),
                   names(getattr(config, "builtin_tools", None)), names(getattr(config, "mcp_tools", ())))


class _AgentLease(_Lease):
    """The channel sender is not necessarily the Partner's content owner."""


    coach = None
    guidance = ""

    def check(self, service=None, name=None):
        super().check(service, name)
        if hasattr(self, "runner") and self.tools != _partner_tools(self.runner):
            raise RuntimeError(_LIMIT)
        if self.coach:
            owner, alias, digest, client = self.coach
            if (_digest(_read_coach(client, owner, alias)) != digest
                    or self.route != _route(self.runner, self.message)):
                raise RuntimeError(_STOP)


_COACH = re.compile(r"@(cs-(?:coach|save(?:-card)?|(?:save-(?:card-)?)?(?:telegram|slack|mattermost|feishu|napcat|whatsapp|zulip|msteams|wecom|qq|dingtalk))-[0-9a-f]{20})(?=\s|$)")


def _coach_channel(alias):
    code = alias[3:-21]
    if code in ("save", "coach", "save-card"):
        return "web"
    return code.removeprefix("save-").removeprefix("card-")


def _read_coach(client, owner, alias):
    import httpx
    try:
        response = client.post("/internal/skills/instructions/partner",
            headers={"X-Camus-Reader": os.environ["GATEWAY_INTERNAL_SECRET"]},
            json={"owner": owner, "ids": [alias]})
        response.raise_for_status()
        row, = response.json()
        if (row["id"] != alias or not re.fullmatch(r"sha256:[0-9a-f]{64}", row["versionRef"])
                or row["versionRef"][7:27] != alias[-20:]
                or not isinstance(row["body"], str) or not row["body"].strip()):
            raise ValueError
        return row["body"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise RuntimeError(_STOP) from None


def _linked_direct(runner, msg, alias):
    """Use only the original adapter's private sender and live native account link."""
    from deeptutor.services.partners.links import linked_user_id, list_links, link_key
    from deeptutor.services.partners.interaction import actor_for_account
    meta, sender = msg.metadata or {}, msg.sender_id
    channel = _coach_channel(alias)
    if (msg.channel != channel or meta.get("is_group") or not isinstance(sender, str)
            or not sender.strip() or not isinstance(msg.chat_id, str) or not msg.chat_id.strip()):
        raise RuntimeError(_STOP)
    if any(field in meta for field in ("client_submission_id", "event_id")):
        raise RuntimeError(_STOP)
    if channel in ("msteams", "wecom", "qq", "dingtalk"):
        from deeptutor.services.camus_skill_channels import event_for
        event = event_for(msg)
        if event is None:
            raise RuntimeError(_STOP)
    elif channel in ("feishu", "napcat", "whatsapp", "zulip"):
        event = meta.get("message_id")
        if channel == "feishu":
            if (meta.get("chat_type") != "p2p" or meta.get("msg_type") != "text"
                    or sender != msg.chat_id or not re.fullmatch(r"ou_[a-zA-Z0-9_-]+", sender)
                    or not isinstance(event, str) or not re.fullmatch(r"om_[a-zA-Z0-9_-]+", event)):
                raise RuntimeError(_STOP)
        elif channel == "napcat":
            if (meta.get("is_group") is not False or not re.fullmatch(r"[1-9][0-9]*", sender)
                    or msg.chat_id != f"private:{sender}" or type(event) is not int or not event):
                raise RuntimeError(_STOP)
        elif channel == "whatsapp":
            # The bridge can supply an unrelated phone alias for a LID.
            # Only accept a direct address that itself matches the linked sender.
            if (meta.get("is_group") is not False or not re.fullmatch(r"[1-9][0-9]*", sender)
                    or msg.chat_id not in (sender+"@lid", sender+"@s.whatsapp.net")
                    or not isinstance(event, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", event)):
                raise RuntimeError(_STOP)
        else:
            # Zulip uses "private" for both group DMs and one-to-one messages.
            people = meta.get("display_recipient")
            user = meta.get("recipient_user_id")
            ids = [row.get("id") for row in people if isinstance(row, dict)] if isinstance(people, list) else []
            if (meta.get("msg_type") != "private" or type(user) is not int or user <= 0
                    or sender.split("|", 1)[0] != str(user) or msg.chat_id != f"pm:{user}"
                    or not isinstance(people, list) or len(people) != 2 or len(ids) != 2
                    or any(type(i) is not int or i <= 0 for i in ids) or ids[0] == ids[1] or user not in ids
                    or type(event) is not int or event <= 0):
                raise RuntimeError(_STOP)
            event = (event, sorted(ids))
    elif channel == "telegram":
        user, event = meta.get("user_id"), meta.get("message_id")
        if (meta.get("is_group") is not False or meta.get("is_forum")
                or type(user) is not int or user <= 0 or type(event) is not int or event <= 0
                or str(user) != msg.chat_id or sender.split("|", 1)[0] != str(user)):
            raise RuntimeError(_STOP)
    else:
        # The adapters retain different native proofs of a direct message.
        # Absence of group metadata alone is never sufficient.
        envelope = meta.get(channel)
        if not isinstance(envelope, dict) or any(k in meta for k in ("message_id","event_id","client_submission_id")):
            raise RuntimeError(_STOP)
        if channel == "slack":
            item = envelope.get("event")
            if (not isinstance(item, dict) or item.get("type") != "message"
                    or item.get("subtype") or item.get("bot_id") or item.get("user") != sender
                    or item.get("channel") != msg.chat_id or item.get("channel_type") != "im"
                    or envelope.get("channel_type") != "im"):
                raise RuntimeError(_STOP)
            event = item.get("ts")
            if not isinstance(event, str) or not re.fullmatch(r"[0-9]{1,16}\.[0-9]{1,9}", event):
                raise RuntimeError(_STOP)
        elif channel == "mattermost" and envelope.get("channel_type") == "D":
            event = envelope.get("post_id")
            if not isinstance(event, str) or not re.fullmatch("[a-z0-9]{26}", event):
                raise RuntimeError(_STOP)
        else:
            raise RuntimeError(_STOP)
    account = linked_user_id(runner.partner_id, channel, sender)
    if not account or not msg.actor or account != msg.actor.id or actor_for_account(account) != msg.actor:
        raise RuntimeError(_STOP)
    key = link_key(channel, sender)
    links = list_links(runner.partner_id, account)
    epoch = next((r.get("linked_at") for r in links if r["key"] == key), None)
    if not epoch:
        raise RuntimeError(_STOP)
    return _digest(account, key, epoch, event)


def _direct_coach(runner, msg, options):
    from deeptutor.services.workspace.context import current_workspace_id
    from deeptutor.services.workspace.resources import current_resources
    from deeptutor.multi_user.context import get_current_user_or_none
    match = _COACH.match(msg.content or "")
    if not match:
        return None
    if _coach_channel(match[1]) != "web":
        _linked_direct(runner, msg, match[1])
        actor = msg.actor
    else:
        actor = get_current_user_or_none()
        if msg.channel != "web" or msg.sender_id != "web":
            raise RuntimeError(_STOP)
    if (not actor or actor != msg.actor
            or current_workspace_id() or getattr(runner.config, "workspace_id", "")
            or _occurrence.get() is not None or _active.get() is not None
            or (msg.metadata or {}).get("is_group") or "_cron_job_id" in (msg.metadata or {})
            or options is None or options.conversation_history is not None or options.shared_context
            or options.group_id or options.group_name or options.group_members or options.allow_invoke_other
            or not options.persist or not msg.content[match.end():].strip()):
        raise RuntimeError(_STOP)
    allowed = current_resources().skills
    if allowed is not None and match[1] not in allowed:
        raise RuntimeError(_STOP)
    return actor.username, match[1]


def partner_guidance(msg, manifest):
    """Keep instructions in this turn's manifest, out of the Partner and chat stores."""
    lease = _active.get()
    if not isinstance(lease, _AgentLease) or not lease.coach:
        return manifest
    owner, alias, digest, client = lease.coach
    if getattr(msg, "_camus_coach", None) != (owner, alias, digest):
        raise RuntimeError(_STOP)
    return (manifest or "") + "\n\n## Selected teaching method for this turn only\n" + lease.guidance


def _delivery_key(runner, msg):
    metadata = msg.metadata or {}
    # Scheduled reminders may inherit routing metadata from the message
    # that created them. That message does not identify a particular firing.
    firing = _occurrence.get()
    if firing is not None:
        firing.check()
        return _digest("partner", runner.partner_id, firing.key)[7:]
    if "_cron_job_id" in metadata:
        return None
    event = next(((field, metadata[field]) for field in ("message_id", "event_id", "client_submission_id")
                  if type(metadata.get(field)) in (int, str) and str(metadata[field]).strip()), None)
    if event is None and msg.channel == "dingtalk":
        from deeptutor.services.camus_skill_channels import event_for
        origin = event_for(msg)
        if origin:
            event = ("dingtalk", origin)
    if event is None and msg.channel in ("slack", "msteams", "mattermost"):
        # Native adapters nest message identities. Thread and conversation
        # IDs belong to many submissions and cannot identify one delivery.
        nested = metadata.get(msg.channel)
        if isinstance(nested, dict):
            if msg.channel == "slack":
                item = nested.get("event")
                value = item.get("ts") if isinstance(item, dict) else None
                field = "slack.event.ts"
            elif msg.channel == "mattermost":
                value = nested.get("post_id")
                field = "mattermost.post_id"
            else:
                value = nested.get("activity_id")
                field = "msteams.activity_id"
            if isinstance(value, str) and value.strip():
                event = (field, value)
    if event is None:
        return None
    return _digest(runner.partner_id, msg.channel, msg.chat_id, msg.sender_id, event)[7:]


def _receipt(key, stamp, *, read_only=False):
    """No message content, paths, room IDs or credentials in the persisted receipt."""
    from deeptutor.multi_user.paths import SYSTEM_ROOT

    directory = SYSTEM_ROOT / "camus-skill-deliveries"
    if directory.is_symlink():
        raise RuntimeError(_STOP)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = directory / key
    if read_only:
        if file.is_symlink():
            raise RuntimeError(_STOP)
        if not file.exists():
            return False
        if not file.is_file() or file.stat().st_size != len(stamp) or file.read_bytes() != stamp:
            raise RuntimeError(_STOP)
        return True
    try:
        fd = os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        if file.is_symlink() or not file.is_file() or file.stat().st_size != len(stamp) or file.read_bytes() != stamp:
            raise RuntimeError(_STOP) from None
        return False
    else:
        with os.fdopen(fd, "wb") as stream:
            stream.write(stamp)
            stream.flush()
            os.fsync(stream.fileno())
        return True


def _route(runner, msg):
    marker = _COACH.match(msg.content or "")
    extra = ()
    if marker and _coach_channel(marker[1]) != "web":
        extra = (_linked_direct(runner, msg, marker[1]),)
    return _digest(runner.partner_id, msg.channel, msg.chat_id, msg.sender_id,
                   msg.session_key, getattr(msg.actor, "id", None), _partner_tools(runner),
                   (marker[1], getattr(msg.actor, "username", None)) if marker else None, *extra)


def stage_delivery(runner, msg):
    """Capture before waiting for the bus or session lock, without touching channel metadata."""
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" or hasattr(msg, "_camus_delivery"):
        return
    from deeptutor.services.partners.workspace_binding import partner_content_context

    try:
        identity = copy(msg)
        runner._identify(identity)
        actor = getattr(identity.actor, "id", None)
        with partner_content_context(runner.partner_id, runner.config):
            scope, pins = _snapshot([])
        route = _route(runner, identity)
        key = _delivery_key(runner, msg)
        if key:
            # The same delivery after restart must still refer to the original
            # linked sender, destination, owner ceiling and Partner selection.
            stamp = _digest(scope, actor, msg.session_key, sorted(pins.items()), route)[7:].encode()
            _receipt(key, stamp)
        msg._camus_delivery = (actor, (scope, pins), route)
    except Exception:
        # Keep routing and non-model commands available. Orchestration fails
        # closed inside the ordinary Partner error and channel delivery path.
        msg._camus_delivery = None


def attach_inbox(runner):
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1":
        return
    publish = runner.bus.publish_inbound

    @wraps(publish)
    async def enqueue(msg):
        from deeptutor.services.camus_skill_channels import bind_origin
        bind_origin(runner.bus, msg)
        stage_delivery(runner, msg)
        await publish(msg)
    runner.bus.publish_inbound = enqueue


def watch_agent(run):
    @wraps(run)
    async def invoke(runner, msg, *args, **kwargs):
        # A primary attempt and fallback belong to the same inbound message.
        stage_delivery(runner, msg)
        saved = getattr(msg, "_camus_delivery", None)
        lease = _AgentLease(None, ())
        if os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
            lease.runner = runner
            lease.tools = _partner_tools(runner)
            # Partner schedules use the existing turn-state slot to pin
            # permissions across firings, as Chat does for session preferences.
            lease.state = lease.tools
            lease.snapshot = saved[1] if saved and saved[2] == _route(runner, msg) else ()
            msg._camus_started = True
        client = None
        if os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1" and _COACH.match(msg.content or ""):
            import httpx
            msg._camus_coach = None
            try:
                owner, alias = _direct_coach(runner, msg, kwargs.get("options"))
                if not saved or saved[2] != _route(runner, msg):
                    raise RuntimeError(_STOP)
                client = httpx.Client(base_url="http://gateway:8000", timeout=4, trust_env=False,
                                      follow_redirects=False)
                body = await asyncio.to_thread(_read_coach, client, owner, alias)
                msg._camus_coach = (owner, alias, _digest(body))
                lease.message, lease.route = msg, saved[2]
                lease.coach = (*msg._camus_coach, client)
                lease.guidance = body
            except Exception:
                return _STOP, [], []
            finally:
                if client and not lease.coach:
                    client.close()
        token = _active.set(lease)
        try:
            result = await run(runner, msg, *args, **kwargs)
            if os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
                msg._camus_policy = lease.policy
            if _occurrence.get() is not None:
                # The native fallback can convert a permission exception into
                # text. Do not send it as a successful scheduled answer.
                from deeptutor.services.partners.workspace_binding import partner_content_context
                with partner_content_context(runner.partner_id, runner.config):
                    bind_agent()
            return result
        finally:
            lease.closed = True
            _active.reset(token)
            if client:
                lease.guidance = ""
                client.close()
    return invoke


def save_answer(runner, msg, final):
    """Only copy a completed private answer after native persistence succeeds."""
    if not getattr(msg, "_camus_can_save", False) or not getattr(msg, "_camus_coach", None):
        return final
    owner, alias, _ = msg._camus_coach
    if not alias.startswith("cs-save-") or not final or msg.channel != _coach_channel(alias):
        return final
    import httpx
    if not current_delivery(runner, msg):
        return _STOP
    try:
        # Derive a stable receipt for redelivered submissions. Older clients
        # supply no event ID, so use the server-generated turn identity.
        run = _delivery_key(runner, msg) or _digest(runner.partner_id, msg.session_key, msg._camus_turn)[7:]
        with httpx.Client(base_url="http://gateway:8000", timeout=4, trust_env=False,
                          follow_redirects=False) as client:
            response = client.post("/internal/skills/partner-answer",
                headers={"X-Camus-Reader": os.environ["GATEWAY_INTERNAL_SECRET"]},
                json={"owner": owner, "id": alias, "run": run, "text": final})
            response.raise_for_status()
            if response.json().get("saved") is not True:
                raise ValueError
        return final
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        return final + "\n\nCouldn’t confirm saving a copy. Check saved items in Skills."


def current_delivery(runner, msg):
    # Check again after callbacks, including the final activity mirror. A
    # failed turn must not publish buffered tokens, traces or attachments.
    if not getattr(msg, "_camus_started", False):
        return True
    try:
        check_delivery(runner, msg)
        return True
    except Exception:
        if _occurrence.get() is not None:
            raise
        return False


def check_delivery(runner, msg):
    """The native runner can turn exceptions into a fallback or user-visible error."""
    if _occurrence.get() is None and not getattr(msg, "_camus_started", False):
        return
    from deeptutor.services.partners.workspace_binding import partner_content_context
    check_schedule()
    saved = getattr(msg, "_camus_delivery", None)
    if hasattr(msg, "_camus_coach"):
        import httpx
        if not msg._camus_coach or getattr(runner.config, "workspace_id", ""):
            raise RuntimeError(_STOP)
        owner, alias, digest = msg._camus_coach
        with httpx.Client(base_url="http://gateway:8000", timeout=4, trust_env=False,
                          follow_redirects=False) as client:
            if _digest(_read_coach(client, owner, alias)) != digest:
                raise RuntimeError(_STOP)
    with partner_content_context(runner.partner_id, runner.config):
        check_policy(getattr(msg, "_camus_policy", None))
        if not saved or saved[2] != _route(runner, msg) or saved[1] != _snapshot([]):
            raise RuntimeError(_STOP)


async def check_frame(runner, msg):
    lease = _active.get()
    if isinstance(lease, _AgentLease) and getattr(msg, "_camus_started", False):
        saved = getattr(msg, "_camus_delivery", None)
        if not saved or saved[2] != _route(runner, msg):
            raise RuntimeError(_STOP)
        # Re-resolving a workspace includes synchronous disk reads. Keep
        # them off the event loop while preserving the original context.
        await asyncio.to_thread(lease.check)


def bind_agent():
    # The Partner enters the native private/shared scope here, then enters
    # the same scope again for its orchestrator, tools and channel replies.
    lease = _active.get()
    if isinstance(lease, _AgentLease) and os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
        if lease.snapshot is None:
            lease.snapshot = _snapshot([])
        if lease.policy is None:
            lease.policy = policy_stamp()
            lease.scope = copy_context()
        # A fresh worker read runs off the event loop just before execute,
        # including fallback attempts. The scope itself is synchronous here.
        if lease.coach:
            _Lease.check(lease)
        else:
            lease.check()
        firing = _occurrence.get()
        if firing is not None:
            firing.bind(lease)


def checked_read(reader):
    """Guard read_skill without changing the catalog or non-turn editor reads."""
    @wraps(reader)
    def read(service, name, *args, **kwargs):
        lease = _active.get()
        if lease:
            lease.check(service, name)
        result = reader(service, name, *args, **kwargs)
        if lease:
            lease.check(service, name)
        return result
    return read
