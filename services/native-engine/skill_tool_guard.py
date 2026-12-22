"""Intersect native tool dispatch with the active Camus turn and its parents."""
import asyncio
from functools import wraps
from threading import Lock

from deeptutor.core.tool_protocol import ToolResult, provider_identity
from deeptutor.services import camus_skill_guard as guard


_lock = Lock()
_installed = False


def _permits(names, name):
    return names is None or name in names


def _identity(tool):
    return tool.name, *provider_identity(tool), getattr(tool, "owner", "_shared")


def _account_allows(identity):
    from deeptutor.multi_user import tool_access
    from deeptutor.tools.builtin import USER_TOGGLEABLE_TOOL_NAMES

    name, kind, provider, owner = identity
    if name in USER_TOGGLEABLE_TOOL_NAMES and not _permits(tool_access.allowed_optional_tools(), name):
        return False
    if (name == "exec" or kind == "cli") and tool_access.exec_override() is False:
        return False
    if kind == "cli":
        return bool(provider) and _permits(tool_access.allowed_cli_apps(), provider)
    if kind == "mcp" and owner == "_shared":
        return _permits(tool_access.allowed_mcp_tools(), name)
    return True


def _allows(lease, identity):
    from deeptutor.core.identities import partner_user_id, is_partner_user_id
    from deeptutor.multi_user.context import get_current_user
    from deeptutor.multi_user.paths import current_owner_id, user_context
    from deeptutor.services.partners.workspace_binding import workspace_owner
    from deeptutor.services.workspace.resources import current_resources
    from deeptutor.tools.builtin import USER_TOGGLEABLE_TOOL_NAMES, CONFIGURABLE_BUILTIN_TOOL_NAMES

    name, kind, provider, owner = identity
    agent = isinstance(lease, guard._AgentLease)
    if agent:
        if not hasattr(lease, "runner") or lease.policy is None:
            return False
        config = lease.runner.config
        if kind == "cli":
            return False
        if kind == "mcp" and (owner != "_shared" or not _permits(getattr(config, "mcp_tools", ()), name)):
            return False
        if name in CONFIGURABLE_BUILTIN_TOOL_NAMES and not _permits(getattr(config, "builtin_tools", None), name):
            return False
        if name in USER_TOGGLEABLE_TOOL_NAMES and name not in lease.runner._resolved_enabled_tools():
            return False

    # A private Partner owns a content directory but has no user grant. Apply
    # the configured Partner whitelist above and the actual owner's ceiling
    # here, including when a child tool runs in the same synthetic context.
    principal = get_current_user().id
    if is_partner_user_id(principal):
        binding = lease
        while binding and not isinstance(binding, guard._AgentLease):
            binding = binding.parent
        if not binding or partner_user_id(binding.runner.partner_id) != principal:
            return False
        with user_context(workspace_owner(binding.runner.config.owner_id)):
            if not _account_allows(identity):
                return False
    elif not _account_allows(identity):
        return False
    if kind == "mcp":
        shared = owner == "_shared"
        if not shared and (not owner or owner != current_owner_id()):
            return False
        origin = "deployment" if shared else "account"
        if not provider or not _permits(current_resources().mcp, f"{origin}:{provider}"):
            return False

    parent = lease.parent
    return parent is None or parent.scope.copy().run(_allows, parent, identity)


def _check(lease, identity):
    lease.check()
    # The current turn can be narrower than the context captured at admission.
    return _allows(lease, identity) and lease.scope.copy().run(_allows, lease, identity)


def _guarded(run, *, scoped=False):
    from deeptutor.runtime.registry.tool_registry import ToolRegistry

    @wraps(run)
    async def execute(self, name, /, **kwargs):
        lease = guard._active.get()
        if lease is None or not lease.guard_tools:
            return await run(self, name, **kwargs)
        if scoped and name not in self._overlay and type(self._base) is ToolRegistry:
            # Keep the native deferred-tool allowlist. Its base dispatch is guarded.
            return await run(self, name, **kwargs)
        tool = self.get(name)
        if tool is None:
            return await run(self, name, **kwargs)
        identity = _identity(tool)
        if not await asyncio.to_thread(_check, lease, identity):
            return ToolResult(content="This tool is unavailable for this turn. Review tool permissions.", success=False)
        if self.get(name) is not tool or _identity(tool) != identity or lease.closed:
            raise RuntimeError(guard._LIMIT)
        result = await run(self, name, **kwargs)
        if (not await asyncio.to_thread(_check, lease, identity)
                or self.get(name) is not tool or _identity(tool) != identity or lease.closed):
            raise RuntimeError(guard._LIMIT)
        return result

    return execute


def install():
    global _installed
    with _lock:
        if _installed:
            return
        from deeptutor.runtime.registry.scoped_registry import ScopedToolRegistry
        from deeptutor.runtime.registry.tool_registry import ToolRegistry

        ToolRegistry.execute = _guarded(ToolRegistry.execute)
        ScopedToolRegistry.execute = _guarded(ScopedToolRegistry.execute, scoped=True)
        _installed = True
