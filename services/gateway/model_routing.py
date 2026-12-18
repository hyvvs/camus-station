"""Edit existing native assignments without round-tripping native providers or secrets."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from fastapi import Depends, Request

from capability_readiness import TUTOR, managed_connections
from chatgpt import ConnectionError
from connections import connection_body
from native_settings import CatalogConflict, fingerprint


def label(*parts):
    return " · ".join(dict.fromkeys(
        " ".join(x.split())[:180] for x in parts if isinstance(x, str) and x.strip()
    ))


def tutor_profiles(services, service):
    for profile in services.get(service, {}).get("profiles", []):
        pid = profile.get("id")
        if not pid or profile.get("provider_only"):
            continue
        name = profile.get("display_name") or profile.get("name") or pid
        if service == "search":
            yield {"profile_id": pid}, label(name)
            continue
        for model in profile.get("models", []):
            if model.get("id"):
                yield {"profile_id": pid, "model_id": model["id"]}, label(
                    name, model.get("name") or model.get("model") or model["id"]
                )


def task_assignment(source):
    if not source:
        return {"mode": "global"}
    mode = source.get("mode", "inherit")
    if mode == "reference":
        return {"mode": mode, "selection": source.get("selection")}
    if mode == "profiles":
        return {"mode": mode, "active_profile_id": source.get("active_profile_id"),
                "active_model_id": source.get("active_model_id")}
    return {"mode": mode}


def task_options(services, individual):
    if individual:
        yield {"mode": "global"}, "Follow background tasks"
    yield {"mode": "inherit"}, "Follow the conversation"
    for ids, name in tutor_profiles(services, "llm"):
        yield {"mode": "reference", "selection": ids}, label("Chat", name)
    for ids, name in tutor_profiles(services, "task"):
        yield {"mode": "profiles", "active_profile_id": ids["profile_id"],
               "active_model_id": ids["model_id"]}, label("Task model", name)


def classroom_options(view, slot):
    capability = slot["capability"]
    current = slot.get("assignment")
    parent = slot.get("parent")
    yield {}, "Use deployment default" if "serverDefault" in slot or not parent else "Follow parent role"
    yield {"assignment": None}, "Off"
    for p in view.get("providers", []):
        pid = p["id"]
        offer = p.get("capabilities", {}).get(capability)
        if not isinstance(offer, dict) or (p.get("key") or {}).get("unreadable"):
            continue
        if p.get("source") == "workspace" and not view.get("allowUserKeys"):
            continue
        models = offer.get("models", [])
        if capability in ("webSearch", "webFetch", "document") or not models and capability != "chat":
            models = [{"id": ""}]
        for model in models:
            mid = model.get("id")
            if not isinstance(mid, str) or not mid and capability == "chat":
                continue
            if slot["slot"] == "agent" and (model.get("capabilities") or {}).get("tools") is False:
                continue
            ref = pid + ":" + mid if mid else pid
            assignment = ref
            if isinstance(current, dict):
                # Native slotChange retains transport and window settings. Thinking
                # is specific to one model. Never replace a fallback with itself.
                if current.get("fallback") == ref:
                    continue
                assignment = {**current, "model": ref}
                if ref != current.get("model"):
                    assignment.pop("thinking", None)
            yield {"assignment": assignment}, label(pid, mid)


def provider_id(engine, value):
    if engine == "classroom":
        ref = value.get("assignment")
        if isinstance(ref, dict):
            ref = ref.get("model")
        return ref.split(":", 1)[0] if isinstance(ref, str) else None
    return (value.get("selection") or {}).get("profile_id") or value.get("profile_id") or value.get("active_profile_id")


@dataclass
class Route:
    engine: str
    key: str
    current: dict
    options: list
    effective: str
    editable: bool = True
    warning: str = ""

    def describe(self, value):
        return next((name for item, name in self.options if item == value), "Native selection")

    def command(self, value, view):
        if self.engine == "classroom":
            change = {"kind": "slots"}
            if "assignment" in value:
                change["set"] = {self.key: value["assignment"]}
            else:
                change["clear"] = [self.key]
            return "PUT", "/api/model-config", {"revision": view["revision"], "change": change}
        if self.key == "task" or self.key.startswith("task."):
            task = dict(value)
            if self.key != "task":
                task["task_kind"] = self.key[5:]
            edit = {"kind": "task_choice", "task": task}
        else:
            edit = {"kind": "default", "service": self.key, **value}
        return "POST", "/api/settings/apply/registry", edit


def tutor_routes(payload):
    services = payload["catalog"]["services"]
    routes = {}
    for key in TUTOR:
        if key == "task" or key not in services:
            continue
        bucket = services[key]
        current = {"profile_id": bucket.get("active_profile_id")}
        if key != "search":
            current["model_id"] = bucket.get("active_model_id")
        options = list(tutor_profiles(services, key))
        route = Route("tutor", key, current, options, "")
        if current["profile_id"]:
            route.effective = route.describe(current)
        routes[key] = route
    task = services.get("task")
    if not isinstance(task, dict):
        return routes
    pins = task.get("overrides") or {}
    for kind in [None, *[x["id"] for x in payload.get("task_kinds", [])]]:
        key = "task." + kind if kind else "task"
        value = pins.get(kind) if kind else task
        current = task_assignment(value) if kind else task_assignment(value or {"mode": "inherit"})
        route = Route("tutor", key, current, list(task_options(services, bool(kind))), "")
        route.effective = route.describe(current)
        if current["mode"] == "global":
            route.effective = routes["task"].effective
        # A future override with new fields must not be reduced to today's shape.
        if kind and value and (set(value) - set(current) or current not in [v for v, _ in route.options]):
            route.editable = False
        routes[key] = route
    return routes


def classroom_routes(view):
    routes = {}
    for slot in view["slots"]:
        key, effective = slot["slot"], slot["effective"]
        current = {"assignment": slot["assignment"]} if "assignment" in slot else {}
        writable = slot.get("locked") is False and not slot.get("configOnly") and "capability" in slot
        options = list(classroom_options(view, slot)) if writable else []
        route = Route("classroom", key, current, options,
                      label(effective.get("providerId"), effective.get("modelId")), writable)
        if isinstance(slot.get("assignment"), dict):
            route.warning = ("Changing the model resets model-specific thinking. Other options and the fallback stay in place. "
                             "Turning the role off or resetting it removes its own settings.")
        routes[key] = route
    return routes

class ModelRouting:
    def __init__(self, app, config):
        self.native = app.state.native_settings
        self.vault = app.state.connection_vault
        self.secret = config.session_secret

    def sign(self, *values):
        return hmac.new(self.secret, fingerprint(values).encode(), hashlib.sha256).hexdigest()

    async def snapshot(self, principal, engine):
        if engine not in ("tutor", "classroom"):
            raise ConnectionError("invalid_engine", "Choose Chat or Classroom.")
        try:
            if engine == "tutor":
                data = await self.native.request(principal, engine, "GET", "/api/settings/camus/review")
                if "catalog" not in data:
                    raise ConnectionError("native_permission", "Your workspace cannot edit these models.", 403)
                view, routes = data["catalog"], tutor_routes(data)
                revision = [view, data.get("task_kinds", [])]
            else:
                view = await self.native.view(principal, engine)
                routes = classroom_routes(view)
                revision = [view["revision"], view["slots"], view["providers"], view.get("allowUserKeys")]
            owner = principal.owner_id
            managed = managed_connections(self.vault, owner)
            unavailable = {key for key, row in managed.items() if row["status"] != "available"}
            # The generated transport profile's technical ID has no place in Settings.
            providers = self.vault.list(owner, "provider")
            names = {p["id"]: p["name"] for p in providers}
            versions = [(p["id"], p["revision"]) for p in providers]
            accounts = {a["id"]: a.get("label") for a in self.vault.list(owner, "chatgpt")}
            display = {}
            for entry in self.vault.list(owner, "review"):
                if not entry.get("generated"):
                    continue
                connection = entry.get("connection")
                if entry["kind"] == "chatgpt":
                    name = label("ChatGPT", accounts.get(connection) if len(accounts) > 1 else None)
                else:
                    name = names.get(connection, "Saved provider")
                display[entry["generated"]] = name

            def friendly(name, assignment):
                head, sep, rest = name.partition(" · ")
                if engine == "classroom":
                    return display.get(head, head) + sep + rest
                provider = display.get(provider_id(engine, assignment))
                if not provider or not sep:
                    return name
                if head in ("Chat", "Task model"):
                    return label(head, provider, rest.partition(" · ")[2])
                return label(provider, rest)

            for route in routes.values():
                route.effective = friendly(route.effective, route.current)
                route.options = [(v, friendly(name, v)) for v, name in route.options
                                 if provider_id(engine, v) not in unavailable or v == route.current]
            if not routes:
                raise ValueError
            return view, routes, self.sign(owner, engine, revision, sorted(unavailable), versions, display)
        except ConnectionError:
            raise
        except (KeyError, ValueError, TypeError, AttributeError):
            raise ConnectionError("native_contract", "Settings are incomplete. Refresh before making changes.", 502) from None

    def choices(self, route, version):
        return {self.sign(version, route.key, value): (value, name) for value, name in route.options}

    def project(self, routes, version):
        rows = []
        for route in routes.values():
            choices = self.choices(route, version) if route.editable else {}
            current = self.sign(version, route.key, route.current)
            rows.append({"id": route.key, "effective": route.effective, "warning": route.warning,
                         "current": current if current in choices else None,
                         "choices": [{"id": key, "label": name} for key, (_, name) in choices.items()]})
        return {"version": version, "rows": rows}

    async def update(self, principal, raw):
        if (set(raw) not in ({"engine", "id", "version", "choice"}, {"engine", "id", "version", "undo"})
                or not all(isinstance(x, str) and 0 < len(x) <= 160 for x in raw.values())):
            raise ConnectionError("invalid_request", "Select an available model or role.")
        engine, key = raw["engine"], raw["id"]
        owner, holder = principal.owner_id, secrets.token_hex(16)
        if not self.vault.acquire(owner, "native-settings", holder, seconds=180):
            raise ConnectionError("settings_busy", "Another settings change is in progress. Try again.", 409)
        try:
            view, routes, version = await self.snapshot(principal, engine)
            if version != raw["version"]:
                raise ConnectionError("native_conflict", "Settings changed. Refresh and review your choice again.", 409)
            route = routes.get(key)
            if not route or not route.editable:
                raise ConnectionError("native_locked", "This setting is managed by the deployment.", 409)
            changes = self.choices(route, version)
            if "undo" in raw:
                previous = self.vault.get(owner, "route-undo", engine)
                if not previous or previous["version"] != version or previous["route"] != key or previous["token"] != raw["undo"]:
                    raise ConnectionError("native_conflict", "The earlier setting is no longer available. Refresh settings.", 409)
                value = previous["value"]
            else:
                if raw["choice"] not in changes:
                    raise ConnectionError("invalid_choice", "Choose a model available for this role.", 409)
                value, _ = changes[raw["choice"]]
            if value == route.current:
                return {"message": "This choice is already active.", "version": version}
            method, path, command = route.command(value, view)
            error = None
            try:
                await self.native.request(principal, engine, method, path, command, catalog=view)
            except CatalogConflict:
                raise
            except ConnectionError as exc:
                if exc.status < 500:
                    raise
                error = exc
            # A lost response can be a committed edit. Never replay a mutation.
            try:
                _, latest, after = await self.snapshot(principal, engine)
            except ConnectionError:
                raise ConnectionError("unverified", "The save could not be verified. Refresh settings before retrying.", 503) from None
            if key not in latest or latest[key].current != value:
                if error and version == after:
                    raise error
                raise ConnectionError("native_verification", "The requested choice was not confirmed. Refresh to see the current setting.", 409)
            result = {"message": "Previous setting restored." if "undo" in raw else "Setting saved and verified.",
                      "version": after, "effective": latest[key].effective}
            # Store only a native assignment, never the full view or credentials.
            if "undo" not in raw and (engine == "classroom" or any(route.current == v for v, _ in route.options)):
                token = secrets.token_hex(18)
                old = self.vault.get(owner, "route-undo", engine)
                self.vault.put(owner, "route-undo", engine,
                               {"route": key, "value": route.current, "version": after, "token": token},
                               old["revision"] if old else 0)
                result["undo"] = token
            return result
        finally:
            self.vault.release(owner, "native-settings", holder)


def register_model_routing(app, config, session_dependency, write_dependency):
    service = ModelRouting(app, config)
    app.state.model_routing = service

    @app.post("/gateway/connections/routing")
    async def apply(request: Request, principal=Depends(write_dependency)):
        return await service.update(principal, await connection_body(request))
