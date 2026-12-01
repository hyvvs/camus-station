"""Lossless native pointers and selection intent; neither confers authorization.

Resolvers must use the authenticated gateway principal, the original engine's
workspace/resource grants, and registered native handlers. A pointer is data,
not a URL, a credential, a selected owner, or proof of access.
"""
from dataclasses import dataclass, field
import re


class ContextError(ValueError):
    """Invalid reference shape or ambiguous selection intent."""


def _fields(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ContextError("Use exactly the documented reference/selection fields")


@dataclass(frozen=True)
class NativeReference:
    engine: str
    kind: str
    id: str = field(repr=False)

    def __post_init__(self):
        if self.engine not in ("tutor", "classroom"):
            raise ContextError("Unknown native engine")
        if not isinstance(self.kind, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", self.kind):
            raise ContextError("Use a registered native resource kind")
        if not isinstance(self.id, str):
            raise ContextError("Native IDs must remain strings")
        # Empty is the actual Tutor General workspace identifier, not a missing ID.
        if not self.id and (self.engine, self.kind) != ("tutor", "workspace"):
            raise ContextError("Only the explicit Tutor General workspace has an empty ID")

    @property
    def key(self):
        # Keep a tuple: delimiter joining could alias two different native IDs.
        return self.engine, self.kind, self.id

    def to_payload(self):
        return {"engine": self.engine, "kind": self.kind, "id": self.id}

    @classmethod
    def from_payload(cls, value):
        _fields(value, ("engine", "kind", "id"))
        return cls(value["engine"], value["kind"], value["id"])


@dataclass(frozen=True)
class ResourceSelection:
    mode: str
    references: tuple[NativeReference, ...] = ()

    def __post_init__(self):
        if self.mode not in ("none", "selected", "inherit"):
            raise ContextError("Specify none, selected or inherit explicitly")
        if not isinstance(self.references, tuple) or not all(isinstance(r, NativeReference) for r in self.references):
            raise ContextError("Use immutable native references")
        if (self.mode == "selected") != bool(self.references):
            raise ContextError("Only selected mode carries a nonempty resource list")
        if len(set(self.references)) != len(self.references):
            raise ContextError("A selected native resource must not be repeated")
        # inherit delegates to the original authenticated native policy. It never
        # means 'all resources', and an empty explicit list never becomes inherit.

    def to_payload(self):
        return {"mode": self.mode, "references": [r.to_payload() for r in self.references]}

    @classmethod
    def from_payload(cls, value):
        _fields(value, ("mode", "references"))
        if not isinstance(value["references"], list):
            raise ContextError("Resource references must be a list")
        return cls(value["mode"], tuple(NativeReference.from_payload(r) for r in value["references"]))
