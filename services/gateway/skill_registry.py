"""Reviewed local ZIP skill registry. Metadata only; no execution or network.

Trust boundary:
* The HTTP/UI caller NEVER constructs ReviewedImport. A trusted gateway adapter
  must inspect the exact archive and obtain a source/license human decision,
  then construct a review bound to its SHA-256. Neither archive frontmatter,
  filename, source URL nor an arbitrary caller-supplied Git hash is approval.
* The calling gateway authenticates owner/workspace and any enablement
  permissions. This stdlib store is not an authentication or sandbox boundary.
* All files are copied as uninterpreted, exact bytes into an immutable version.
  SKILL.md is not parsed as YAML and no scripts/hooks/installers are run.

This is a single-process writer for a private gateway-owned directory. Sharing
the root across processes requires a real cross-process transaction/lock first.
Generated skill outputs and learner files must live OUTSIDE this registry root.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import threading
from typing import Any
import unicodedata
import uuid
import zipfile

from skill_archives import ArchivePreview, inspect_zip


class SkillNotFound(LookupError):
    """No installed skill exists under this canonical name."""


class AlreadyInstalled(ValueError):
    """An installed skill already owns this case-insensitive canonical name."""


class RegistryConflict(ValueError):
    """An operation used an outdated registry or enablement revision."""


class ReviewRejected(ValueError):
    """The exact source/license package lacks acceptable trusted approval."""


class RemovalCleanupPending(OSError):
    """Atomic removal committed, but deleting the private tombstone failed."""


# Temporary allowlist for reviewed inputs only. An SPDX identifier here is
# NEVER inferred from archive content; the trusted gateway must independently
# review the actual source, licenses, notices and separate file/asset licenses.
# Copyleft, unknown and custom licenses remain gated. The pinned MIT book-study
# received owner approval for development on 2026-11-29; exact archive review
# is still required for every import, including same-named skills.
_PERMISSIVE_LICENSES = frozenset({
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC",
    "0BSD", "CC0-1.0", "Unlicense", "OFL-1.1", "CC-BY-4.0",
})
_NOTICE_PREFIXES = (
    "license", "licence", "notice", "copying", "copyright",
    "third_party_license", "third-party-license",
    "third_party_notice", "third-party-notice", "attribution",
)
_SKILL_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}\Z")
_SHA256 = re.compile(r"[a-f0-9]{64}\Z")
_REVIEW_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{2,159}\Z")
_WINDOWS_RESERVED = re.compile(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z")
_REMOVED_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}-[a-f0-9]{32}\Z")
_LOCK = threading.RLock()
_SCHEMA = 1


@dataclass(frozen=True)
class ReviewedImport:
    """Trusted gateway review of ONE exact ZIP and ONE selected SKILL.md.

    The ZIP's own name/license/frontmatter cannot supply these fields. The
    trusted adapter must verify reviewer identity, source authenticity, license
    coverage and any human gates BEFORE creating this object; do not expose it
    as a public HTTP request body. Git provenance is deliberately absent from
    the local-ZIP API. A 64-hex content digest is never a Git commit.
    """

    archive_sha256: str
    selected_skill_file: str
    skill_id: str
    display_name: str
    license_ids: tuple[str, ...]
    reviewed_license_files: tuple[str, ...]
    reviewed_by: str
    decision_ref: str
    approved: bool = False


def _identity(value: str, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 256
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
    ):
        raise ValueError(f"invalid {label}")
    return value


def _canonical_id(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid skill ID")
    normalized = unicodedata.normalize("NFC", value).casefold()
    if (
        not _SKILL_ID.fullmatch(normalized)
        or normalized in (".", "..")
        or normalized.endswith(".")
        or _WINDOWS_RESERVED.fullmatch(normalized)
    ):
        raise ValueError("invalid skill ID")
    return normalized


def _content_digest(files: dict[str, bytes], inherited_notices: dict[str, bytes]) -> str:
    """Hash selected file names, classifications, lengths and exact bytes.

    Independent of ZIP compression, unrelated sibling packages and ZIP entry
    order. This is a selected package CONTENT digest, not a VCS commit hash.
    """
    digest = hashlib.sha256(b"merge-kit-selected-skill-v1\0")
    for kind, bundle in (("payload", files), ("notices", inherited_notices)):
        for name, body in sorted(bundle.items()):
            encoded = name.encode("utf-8")
            digest.update(kind.encode("ascii") + b"\0")
            digest.update(len(encoded).to_bytes(4, "big"))
            digest.update(encoded)
            digest.update(len(body).to_bytes(8, "big"))
            digest.update(body)
    return digest.hexdigest()


def _applicable_license_files(preview: ArchivePreview, selected: str) -> tuple[str, ...]:
    skill_dir = selected.split("/")[:-1]
    prefix = "/".join(skill_dir) + "/" if skill_dir else ""
    result = []
    candidates = set(preview.license_files)
    # inspect_zip recognizes standard LICENSE/COPYING/NOTICE prefixes; do not
    # lose inherited THIRD_PARTY_NOTICES, COPYRIGHT or attribution texts.
    for name in preview.files:
        if name.split("/")[-1].casefold().startswith(_NOTICE_PREFIXES):
            candidates.add(name)
    for name in candidates:
        # Include licenses/notices inside the selected package and at each
        # ancestor. Sibling package license notices are not copied.
        parent = name.split("/")[:-1]
        inherited = len(parent) <= len(skill_dir) and parent == skill_dir[:len(parent)]
        if name.startswith(prefix) or inherited:
            result.append(name)
    return tuple(sorted(result))


def _within_selected_or_ancestors(name: str, selected: str) -> bool:
    selected_dir = selected.split("/")[:-1]
    parent = name.split("/")[:-1]
    prefix = "/".join(selected_dir) + "/" if selected_dir else ""
    return (
        name.startswith(prefix)
        or (len(parent) <= len(selected_dir) and parent == selected_dir[:len(parent)])
    )


def _selected_files(preview: ArchivePreview, selected: str) -> tuple[str, ...]:
    if selected not in preview.skill_files:
        raise ReviewRejected("selected path is not a SKILL.md in this ZIP")
    prefix = selected[:-len("SKILL.md")]
    # A nested SKILL.md would introduce another package, with ambiguous
    # boundaries: a selected ZIP package must have exactly one SKILL.md.
    if any(name != selected and name.startswith(prefix) for name in preview.skill_files):
        raise ReviewRejected("selected package contains another nested SKILL.md")
    return tuple(name for name in preview.files if name.startswith(prefix))


def _review(preview: ArchivePreview, review: ReviewedImport) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    if not isinstance(review, ReviewedImport) or review.approved is not True:
        raise ReviewRejected("trusted source and license approval is required")
    if not isinstance(review.archive_sha256, str) or not _SHA256.fullmatch(review.archive_sha256):
        raise ReviewRejected("review requires the exact lowercase archive SHA-256")
    if preview.sha256 != review.archive_sha256:
        raise ReviewRejected("review is for different ZIP bytes")
    try:
        skill_id = _canonical_id(review.skill_id)
        _identity(review.display_name, "reviewed display name")
        _identity(review.reviewed_by, "reviewer")
    except ValueError as exc:
        raise ReviewRejected(str(exc)) from exc
    if not isinstance(review.decision_ref, str) or not _REVIEW_REF.fullmatch(review.decision_ref):
        raise ReviewRejected("a traceable reviewer decision reference is required")
    selected = review.selected_skill_file
    if not isinstance(selected, str) or not selected.endswith("SKILL.md"):
        raise ReviewRejected("explicit selected SKILL.md path is required")
    if (
        not isinstance(review.license_ids, tuple)
        or not review.license_ids
        or any(type(item) is not str or item not in _PERMISSIVE_LICENSES for item in review.license_ids)
        or len(set(review.license_ids)) != len(review.license_ids)
    ):
        raise ReviewRejected("unknown, copyleft or otherwise unapproved license gate")
    files = _selected_files(preview, selected)
    required_licenses = _applicable_license_files(preview, selected)
    reviewed_licenses = review.reviewed_license_files
    if (
        not required_licenses
        or not isinstance(reviewed_licenses, tuple)
        or any(type(name) is not str for name in reviewed_licenses)
        or len(set(reviewed_licenses)) != len(reviewed_licenses)
        or not set(required_licenses).issubset(reviewed_licenses)
        or any(name not in preview.files or not _within_selected_or_ancestors(name, selected)
               for name in reviewed_licenses)
    ):
        raise ReviewRejected("all applicable license/notice file paths must be independently reviewed")
    return skill_id, files, tuple(sorted(reviewed_licenses))


def _write_bytes(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())


def _write_json(path: Path, data: dict[str, Any]) -> None:
    body = (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    _write_bytes(path, body)


class SkillRegistry:
    """Single-process, filesystem-atomic registry with immutable payloads.

    Directory layout under the private root:

      owners/<owner-sha>/skills/<id>/record.json     owner-private pointer
      owners/<owner-sha>/skills/<id>/versions/sha256-<hex>/
        payload/SKILL.md                            original selected bytes
        payload/...                                 selected sibling files
        notices/<ZIP-path>                          inherited notices
      owners/<owner-sha>/skills/<id>/scopes/<workspace-sha>.json

    Entire skill trees are renamed atomically into owner-private tombstones on
    removal, then deleted. Output and learner data are OUTSIDE this root.
    Scope records bind installation UUID and content digest so updates never
    silently reactivate an old workspace approval. They grant no execution
    or network permissions.
    """

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe(self, path: Path) -> Path:
        if not path.is_relative_to(self.root) or path.resolve() != path:
            raise ValueError("registry path must not be redirected through a symlink/junction")
        return path

    def _owner_root(self, owner: str) -> Path:
        owner_hash = hashlib.sha256(_identity(owner, "owner").encode("utf-8")).hexdigest()
        return self._safe(self.root / "owners" / owner_hash)

    def _skill_root(self, owner: str, skill_id: str) -> Path:
        return self._safe(self._owner_root(owner) / "skills" / _canonical_id(skill_id))

    def _registry_file(self, owner: str, skill_id: str) -> Path:
        return self._safe(self._skill_root(owner, skill_id) / "record.json")

    def _version_dir(self, owner: str, skill_id: str, content_digest: str) -> Path:
        if not _SHA256.fullmatch(content_digest):
            raise ValueError("invalid local content SHA-256")
        return self._safe(
            self._skill_root(owner, skill_id) / "versions" / ("sha256-" + content_digest)
        )

    def _scope_file(self, owner: str, workspace: str, skill_id: str) -> Path:
        workspace_hash = hashlib.sha256(_identity(workspace, "workspace").encode("utf-8")).hexdigest()
        return self._safe(
            self._skill_root(owner, skill_id) / "scopes" / (workspace_hash + ".json")
        )

    def _atomic_json(self, path: Path, data: dict[str, Any]) -> None:
        path = self._safe(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._safe(path.parent)
        descriptor, name = tempfile.mkstemp(prefix=".registry-", dir=path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(data, stream, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def _read_record(self, owner: str, skill_id: str) -> dict[str, Any]:
        skill_id = _canonical_id(skill_id)
        try:
            with self._registry_file(owner, skill_id).open("r", encoding="utf-8") as stream:
                record = json.load(stream)
        except FileNotFoundError:
            raise SkillNotFound("skill is not installed") from None
        if (
            not isinstance(record, dict)
            or record.get("schemaVersion") != _SCHEMA
            or record.get("skillId") != skill_id
            or not isinstance(record.get("installationId"), str)
            or not isinstance(record.get("revision"), int)
            or record["revision"] < 1
            or not isinstance(record.get("versions"), list)
            or record.get("activeVersionRef") not in record["versions"]
        ):
            raise ValueError("invalid registry record")
        return record

    def _version_metadata(self, owner: str, skill_id: str, version_ref: str) -> dict[str, Any]:
        prefix = "sha256:"
        if not isinstance(version_ref, str) or not version_ref.startswith(prefix):
            raise ValueError("only local sha256: versions are supported by this ZIP registry")
        digest = version_ref[len(prefix):]
        path = self._version_dir(owner, skill_id, digest) / "metadata.json"
        self._safe(path)
        try:
            with path.open("r", encoding="utf-8") as stream:
                metadata = json.load(stream)
        except FileNotFoundError:
            raise ValueError("missing immutable skill metadata") from None
        if (
            metadata.get("schemaVersion") != _SCHEMA
            or metadata.get("skillId") != _canonical_id(skill_id)
            or metadata.get("versionRef") != version_ref
            or metadata.get("contentSha256") != digest
            or metadata.get("sourceKind") != "local_zip"
            or metadata.get("gitCommit") is not None
            or not isinstance(metadata.get("files"), dict)
            or "SKILL.md" not in metadata["files"]
        ):
            raise ValueError("invalid immutable version metadata")
        return metadata

    @staticmethod
    def _prepare(data: bytes, review: ReviewedImport) -> tuple[str, dict[str, bytes], dict[str, bytes], dict[str, Any]]:
        preview = inspect_zip(data)
        skill_id, selected_files, license_paths = _review(preview, review)
        prefix = review.selected_skill_file[:-len("SKILL.md")]
        payload = {}
        notices = {}
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in selected_files:
                payload[name[len(prefix):]] = archive.read(name)
            for name in license_paths:
                if name not in selected_files:
                    notices[name] = archive.read(name)
        digest = _content_digest(payload, notices)
        metadata = {
            "schemaVersion": _SCHEMA,
            "skillId": skill_id,
            "displayName": review.display_name,
            "versionRef": f"sha256:{digest}",
            "contentSha256": digest,
            "archiveSha256": preview.sha256,
            "sourceKind": "local_zip",
            "gitCommit": None,  # A local digest is NOT proof of a Git commit.
            "selectedSkillFile": review.selected_skill_file,
            "files": {name: hashlib.sha256(body).hexdigest() for name, body in sorted(payload.items())},
            "executableCandidates": sorted(
                name[len(prefix):] for name in preview.executable_candidates
                if name in selected_files
            ),
            "inheritedNotices": {
                name: hashlib.sha256(body).hexdigest() for name, body in sorted(notices.items())
            },
            "licenseIds": list(review.license_ids),
            "reviewedLicenseFiles": list(license_paths),
            "review": {"decisionRef": review.decision_ref, "reviewedBy": review.reviewed_by},
        }
        return skill_id, payload, notices, metadata

    def _publish_version(
        self, owner: str, skill_id: str, payload: dict[str, bytes],
        notices: dict[str, bytes], metadata: dict[str, Any],
    ) -> bool:
        target = self._version_dir(owner, skill_id, metadata["contentSha256"])
        if target.exists():
            # Immutable versions are not rewritten on reinstall/rollback.
            existing = self._version_metadata(owner, skill_id, metadata["versionRef"])
            if existing != metadata:
                raise RegistryConflict("existing immutable version has different provenance")
            for category, checks in (("payload", existing["files"]), ("notices", existing["inheritedNotices"])):
                for relative, expected in checks.items():
                    path = self._safe(target / category / relative)
                    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                        raise ValueError("existing immutable version was modified")
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        self._safe(target.parent)
        stage = Path(tempfile.mkdtemp(prefix=".pending-", dir=target.parent))
        self._safe(stage)
        try:
            for name, body in payload.items():
                _write_bytes(self._safe(stage / "payload" / name), body)
            for name, body in notices.items():
                _write_bytes(self._safe(stage / "notices" / name), body)
            _write_json(self._safe(stage / "metadata.json"), metadata)
            # Rename a completed version directory to make it visible at once.
            # The global lock protects same-process writers; never replace.
            if target.exists():
                raise RegistryConflict("version appeared during install")
            os.rename(stage, target)
            return True
        finally:
            if stage.exists():
                shutil.rmtree(stage)

    def _change_install(
        self, owner: str, data: bytes, review: ReviewedImport, *,
        replacing: str | None, expected_revision: int | None,
    ) -> dict[str, Any]:
        _identity(owner, "owner")
        skill_id, payload, notices, metadata = self._prepare(data, review)
        with _LOCK:
            if replacing is None:
                if self._registry_file(owner, skill_id).exists():
                    raise AlreadyInstalled("skill name is installed; use explicit update")
                record = {
                    "schemaVersion": _SCHEMA,
                    "skillId": skill_id,
                    "installationId": str(uuid.uuid4()),
                    "revision": 1,
                    "activeVersionRef": metadata["versionRef"],
                    "versions": [metadata["versionRef"]],
                    "review": metadata["review"],
                    "displayName": metadata["displayName"],
                }
            else:
                if skill_id != _canonical_id(replacing):
                    raise ValueError("update cannot change a skill's canonical ID")
                previous = self._read_record(owner, replacing)
                if type(expected_revision) is not int or expected_revision != previous["revision"]:
                    raise RegistryConflict("registry revision changed; reload before updating")
                if previous["activeVersionRef"] == metadata["versionRef"]:
                    raise AlreadyInstalled("this exact selected content is already active")
                record = {
                    **previous,
                    # A rollback or reinstall of identical bytes must never
                    # resurrect any workspace's earlier enablement record.
                    "installationId": str(uuid.uuid4()),
                    "revision": previous["revision"] + 1,
                    "activeVersionRef": metadata["versionRef"],
                    "versions": list(dict.fromkeys([*previous["versions"], metadata["versionRef"]])),
                    "review": metadata["review"],
                    "displayName": metadata["displayName"],
                }
            published = self._publish_version(owner, skill_id, payload, notices, metadata)
            try:
                self._atomic_json(self._registry_file(owner, skill_id), record)
            except BaseException:
                # If publishing the pointer fails, don't leave a newly-created
                # unreferenced version behind. Never touch older versions.
                if published:
                    target = self._version_dir(owner, skill_id, metadata["contentSha256"])
                    shutil.rmtree(target)
                raise
            return self.detail(owner, skill_id)

    def install(self, owner: str, data: bytes, review: ReviewedImport) -> dict[str, Any]:
        """Install one reviewed local ZIP package; disabled in every workspace."""
        return self._change_install(owner, data, review, replacing=None, expected_revision=None)

    def update(
        self, owner: str, skill_id: str, data: bytes, review: ReviewedImport, *, expected_revision: int,
    ) -> dict[str, Any]:
        """Explicitly switch active immutable version; old versions stay readable.

        Workspace enablements remain bound to the former digest and therefore
        turn ineffective until an authorized caller explicitly enables this
        new version.
        """
        return self._change_install(
            owner, data, review, replacing=skill_id, expected_revision=expected_revision
        )

    def remove(self, owner: str, skill_id: str, *, expected_revision: int) -> dict[str, Any]:
        """Atomically unpublish and delete this owner's skill, all versions/scopes.

        The entire private skill tree moves by one same-volume rename before
        deletion. A failed rename leaves all files/enablement intact. An error
        deleting the already-unpublished tombstone raises RemovalCleanupPending
        (never report full success); it can be safely retried via
        `cleanup_removed(owner)`. No other owner or workspace outputs are
        ever in this deletion boundary.
        """
        with _LOCK:
            record = self._read_record(owner, skill_id)
            if type(expected_revision) is not int or expected_revision != record["revision"]:
                raise RegistryConflict("registry revision changed; reload before removing")
            source = self._skill_root(owner, skill_id)
            tombstones = self._safe(self._owner_root(owner) / ".removed")
            tombstones.mkdir(parents=True, exist_ok=True)
            self._safe(tombstones)
            tombstone = self._safe(tombstones / (record["skillId"] + "-" + uuid.uuid4().hex))
            # Commit point: every version, scope and record becomes invisible
            # in a single rename. No partial path-by-path removal is possible.
            os.rename(source, tombstone)
            try:
                shutil.rmtree(tombstone)
            except OSError as exc:
                raise RemovalCleanupPending(
                    "skill unregistered, but private tombstone cleanup is pending"
                ) from exc
            return {
                "skillId": record["skillId"],
                "removed": True,
                "versionsRemoved": len(record["versions"]),
            }

    def cleanup_removed(self, owner: str) -> int:
        """Retry deletion of owner-private tombstones after interrupted cleanup.

        This never touches active skill paths or workspace-created outputs.
        The trusted gateway must authorize the owner before calling it.
        """
        with _LOCK:
            directory = self._safe(self._owner_root(owner) / ".removed")
            if not directory.exists():
                return 0
            cleaned = 0
            for target in directory.iterdir():
                self._safe(target)
                if not _REMOVED_NAME.fullmatch(target.name) or not target.is_dir():
                    raise ValueError("unexpected removal tombstone type")
                shutil.rmtree(target)
                cleaned += 1
            return cleaned

    def detail(
        self, owner: str, skill_id: str, *, workspace: str | None = None,
    ) -> dict[str, Any]:
        """Metadata and review provenance, not the untrusted SKILL.md body."""
        with _LOCK:
            record = self._read_record(owner, skill_id)
            metadata = self._version_metadata(owner, skill_id, record["activeVersionRef"])
            result = {
                **record,
                "sourceKind": "local_zip",
                "versionRef": metadata["versionRef"],
                "contentSha256": metadata["contentSha256"],
                "archiveSha256": metadata["archiveSha256"],
                "gitCommit": None,
                "selectedSkillFile": metadata["selectedSkillFile"],
                "files": sorted(metadata["files"]),
                "executableCandidates": list(metadata["executableCandidates"]),
                "inheritedNotices": sorted(metadata["inheritedNotices"]),
                "licenseIds": list(metadata["licenseIds"]),
                "reviewedLicenseFiles": list(metadata["reviewedLicenseFiles"]),
            }
            if workspace is not None:
                scope = self._read_scope(owner, workspace, skill_id)
                result["enabled"] = self._is_enabled(owner, workspace, record)
                result["enablementRevision"] = scope["revision"] if scope else 0
            return result

    def list(
        self, owner: str, *, workspace: str | None = None,
    ) -> list[dict[str, Any]]:
        """List installed skills, optionally annotating one authorized scope."""
        with _LOCK:
            directory = self._safe(self._owner_root(owner) / "skills")
            if not directory.exists():
                return []
            results = []
            for skill_directory in sorted(directory.iterdir()):
                self._safe(skill_directory)
                if not skill_directory.is_dir() or not (skill_directory / "record.json").exists():
                    continue
                results.append(self.detail(owner, skill_directory.name, workspace=workspace))
            return results

    def read(
        self, owner: str, skill_id: str, relative_path: str = "SKILL.md", *,
        version_ref: str | None = None, inherited_notice: bool = False,
    ) -> bytes:
        """Return exact selected file or inherited notice bytes. No execution.

        For inherited notices pass the original ZIP-relative path with
        `inherited_notice=True`; payload names do not use a reserved prefix.
        The caller can read old versions while installed, for review/rollback.
        """
        with _LOCK:
            record = self._read_record(owner, skill_id)
            ref = version_ref or record["activeVersionRef"]
            if ref not in record["versions"]:
                raise SkillNotFound("version is not registered for this skill")
            metadata = self._version_metadata(owner, skill_id, ref)
            if not isinstance(relative_path, str):
                raise ValueError("invalid file path")
            if type(inherited_notice) is not bool:
                raise ValueError("inherited_notice must be boolean")
            if inherited_notice:
                name = relative_path
                expected = metadata["inheritedNotices"].get(name)
                category = "notices"
            else:
                name = relative_path
                expected = metadata["files"].get(name)
                category = "payload"
            if expected is None:
                raise FileNotFoundError("file is not part of this reviewed package")
            path = self._safe(
                self._version_dir(owner, skill_id, metadata["contentSha256"]) / category / name
            )
            body = path.read_bytes()
            if hashlib.sha256(body).hexdigest() != expected:
                raise ValueError("immutable skill file has been modified")
            return body

    def verified_package(self, owner, skill_id, version_ref):
        """Reconstruct exactly the reviewed payload. Ignore unregistered files."""
        with _LOCK:
            record = self._read_record(owner, skill_id)
            if version_ref not in record["versions"]:
                raise SkillNotFound("version is unavailable")
            meta = self._version_metadata(owner, skill_id, version_ref)
            payload, notices = {}, {}
            root = self._version_dir(owner, skill_id, meta["contentSha256"])
            for category, files, output in (("payload", meta["files"], payload),
                                            ("notices", meta["inheritedNotices"], notices)):
                for name, digest in files.items():
                    path = self._safe(root / category / name)
                    if not path.is_relative_to(root / category) or not path.is_file():
                        raise ValueError("unavailable package file")
                    body = path.read_bytes()
                    if hashlib.sha256(body).hexdigest() != digest:
                        raise ValueError("package file changed")
                    output[name] = body
            if _content_digest(payload, notices) != meta["contentSha256"]:
                raise ValueError("package content changed")
            if not meta["licenseIds"] or not set(meta["licenseIds"]) <= _PERMISSIVE_LICENSES:
                raise ReviewRejected("package requires a new review")
            return payload

    def stage_update(self, owner, skill_id, data, review, *, expected_revision, installation_id):
        """Register trusted, reviewed bytes for a later explicit switch in Skills."""
        key, payload, notices, meta = self._prepare(data, review)
        with _LOCK:
            record = self._read_record(owner, skill_id)
            if (record["skillId"] != key or record["installationId"] != installation_id or
                    type(expected_revision) is not int or expected_revision != record["revision"]):
                raise RegistryConflict("the installed package changed")
            if meta["versionRef"] in record["versions"]:
                raise AlreadyInstalled("this version is already registered")
            created = self._publish_version(owner, key, payload, notices, meta)
            try:
                record["versions"].append(meta["versionRef"])
                record["revision"] += 1
                self._atomic_json(self._registry_file(owner, key), record)
            except BaseException:
                if created:
                    shutil.rmtree(self._version_dir(owner, key, meta["contentSha256"]))
                raise
            return self.detail(owner, key)

    def changes(self, owner, skill_id, target, *, against=None):
        """Describe registered versions without serving their private contents."""
        with _LOCK:
            row = self._read_record(owner, skill_id)
            if target not in row["versions"] or target == row["activeVersionRef"]:
                raise RegistryConflict("choose another registered version")
            if against is not None and (against == target or against == row["activeVersionRef"]
                                        or against not in row["versions"]):
                raise RegistryConflict("choose another saved comparison version")
            current = self._version_metadata(owner, skill_id, against or row["activeVersionRef"])
            proposed = self._version_metadata(owner, skill_id, target)
            old, new = current["files"], proposed["files"]
            def licenses(meta):
                prefix = meta["selectedSkillFile"][:-len("SKILL.md")]
                return {name: meta["inheritedNotices"].get(name) or meta["files"][name[len(prefix):]]
                        for name in meta["reviewedLicenseFiles"]}
            return dict(versionRef=target, added=len(new.keys() - old.keys()),
                        removed=len(old.keys() - new.keys()),
                        modified=sum(old[k] != new[k] for k in old.keys() & new.keys()),
                        licenses=proposed["licenseIds"], executables=len(proposed["executableCandidates"]),
                        noticesChanged=licenses(current) != licenses(proposed))

    def manage(self, owner, workspace, skill_id, *, installation_id, expected_revision,
               scope_revision, action, target=None):
        """Commit the exact selection the owner reviewed, under the registry writer lock."""
        with _LOCK:
            row = self.detail(owner, skill_id, workspace=workspace)
            if (type(expected_revision) is not int or type(scope_revision) is not int or
                    (row["installationId"], row["revision"], row["enablementRevision"]) !=
                    (installation_id, expected_revision, scope_revision)):
                raise RegistryConflict("package changed since review")
            if action == "switch":
                self.changes(owner, skill_id, target)
                self.verified_package(owner, skill_id, target)
                meta = self._version_metadata(owner, skill_id, target)
                record = self._read_record(owner, skill_id)
                record.update(installationId=str(uuid.uuid4()), activeVersionRef=target,
                              revision=expected_revision + 1, displayName=meta["displayName"],
                              review=meta["review"])
                try:
                    self._atomic_json(self._registry_file(owner, skill_id), record)
                except OSError:
                    # An interrupted replace may have committed. Only our exact
                    # record, including the new activation UUID, confirms it.
                    # Never retry a write or infer success from the version alone.
                    if self._read_record(owner, skill_id) != record:
                        raise
            elif target is not None:
                raise ValueError("unexpected version target")
            elif action in ("enable", "disable"):
                if action == "enable":
                    self.verified_package(owner, skill_id, row["versionRef"])
                self.set_enabled(owner, workspace, skill_id, action == "enable",
                                 expected_revision=scope_revision)
            elif action == "remove":
                return self.remove(owner, skill_id, expected_revision=expected_revision)
            else:
                raise ValueError("unsupported package action")
            return self.detail(owner, skill_id, workspace=workspace)

    def _read_scope(self, owner: str, workspace: str, skill_id: str) -> dict[str, Any] | None:
        path = self._scope_file(owner, workspace, skill_id)
        try:
            with path.open("r", encoding="utf-8") as stream:
                record = json.load(stream)
        except FileNotFoundError:
            return None
        if record.get("schemaVersion") != _SCHEMA or record.get("skillId") != _canonical_id(skill_id):
            raise ValueError("invalid skill enablement record")
        return record

    def _is_enabled(self, owner: str, workspace: str, installed: dict[str, Any]) -> bool:
        scope = self._read_scope(owner, workspace, installed["skillId"])
        return bool(
            scope
            and scope.get("enabled") is True
            and scope.get("installationId") == installed["installationId"]
            and scope.get("versionRef") == installed["activeVersionRef"]
        )

    def is_enabled(self, owner: str, workspace: str, skill_id: str) -> bool:
        with _LOCK:
            try:
                record = self._read_record(owner, skill_id)
            except SkillNotFound:
                return False
            return self._is_enabled(owner, workspace, record)

    def set_enabled(
        self, owner: str, workspace: str, skill_id: str, enabled: bool, *,
        expected_revision: int,
    ) -> dict[str, Any]:
        """Set inclusion only; not a skill execution/network/files permission.

        Expected revision is 0 for a new owner/workspace binding. Subsequent
        changes must use the returned revision, including after an update.
        An authorized gateway caller must verify owner/workspace membership.
        """
        if type(enabled) is not bool or type(expected_revision) is not int or expected_revision < 0:
            raise ValueError("enabled must be bool and expected_revision a non-negative integer")
        with _LOCK:
            record = self._read_record(owner, skill_id)
            scope = self._read_scope(owner, workspace, skill_id)
            revision = scope["revision"] if scope else 0
            if expected_revision != revision:
                raise RegistryConflict("enablement revision changed; reload before editing")
            updated = {
                "schemaVersion": _SCHEMA,
                "skillId": record["skillId"],
                "installationId": record["installationId"],
                "versionRef": record["activeVersionRef"],
                "enabled": enabled,
                "revision": revision + 1,
            }
            self._atomic_json(self._scope_file(owner, workspace, skill_id), updated)
            return updated.copy()

    def enabled_catalog(self, owner: str, workspace: str) -> list[dict[str, Any]]:
        """Trusted gateway's enabled-version lookup for future chat adapters.

        Local ZIPs have `versionRef=sha256:<64hex>` and `gitCommit=None`.
        Do not put their digest into a chat field requiring a Git commit.
        """
        with _LOCK:
            return [
                {
                    "skillId": item["skillId"],
                    "versionRef": item["versionRef"],
                    "sourceKind": item["sourceKind"],
                    "contentSha256": item["contentSha256"],
                    "gitCommit": None,
                }
                for item in self.list(owner, workspace=workspace) if item["enabled"]
            ]
