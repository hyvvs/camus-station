"""Shared material-path boundary for the API adapter and isolated worker.

Ordinary dot-prefixed learning files are valid materials. Native application
state, version-control metadata and conventional credential stores are not.
"""
from pathlib import PurePosixPath

PRIVATE_NAMES=frozenset({".deeptutor", ".git", ".ssh", ".aws", ".azure", ".docker",
                         ".kube", ".gnupg", ".config", ".codex", ".netrc", ".npmrc", ".pypirc"})


def private_component(name):
    value=name.lower()
    return value in PRIVATE_NAMES or value==".env" or value.startswith(".env.")


def material_path(value):
    if not isinstance(value,str) or not value or "\\" in value or "\x00" in value:
        raise ValueError("Invalid material path")
    path=PurePosixPath(value)
    if path.is_absolute() or any(p in {".",".."} or private_component(p) for p in path.parts):
        raise ValueError("Material must stay inside the admitted workspace and outside private application state")
    return path
