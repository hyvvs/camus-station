"""Read-only ZIP inspection before a skill import. No code execution or writes."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import io
import re
import stat
import unicodedata
import zipfile


MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_FILES = 4096
MAX_SKILL_TEXT_BYTES = 1024 * 1024
_RESERVED = re.compile(r"(?i)(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?")


@dataclass(frozen=True)
class ArchivePreview:
    sha256: str
    files: tuple[str, ...]
    skill_files: tuple[str, ...]
    expanded_bytes: int
    # Informational only: a filename is not evidence of a license or safety.
    license_files: tuple[str, ...]
    executable_candidates: tuple[str, ...]


def _parts(name: str) -> tuple[str, ...]:
    if not name or len(name) > 1024 or name.startswith("/") or "\\" in name:
        raise ValueError("unsafe ZIP entry path")
    parts = tuple(name.rstrip("/").split("/"))
    for part in parts:
        if (
            not part or part in (".", "..") or len(part) > 240
            or part.endswith((" ", ".")) or _RESERVED.fullmatch(part)
            or any(ch in '<>:"|?*' or ord(ch) < 32 or ord(ch) == 127 for ch in part)
        ):
            raise ValueError("unsafe ZIP entry path")
    return parts


def _normalized(parts: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(unicodedata.normalize("NFC", part).casefold() for part in parts)


def inspect_zip(data: bytes) -> ArchivePreview:
    """Inspect package/archive paths, actual bytes and skill text encoding.

    Validates entries before any future extraction. Rejects malformed or
    oversized archives, special files, encryption, collisions and Windows
    path hazards. Does not judge license clearance or trust executable code.
    Archive limits are intentionally bounded for the initial ZIP input path;
    a later repository fetcher must select and verify the pinned package.
    """
    if not isinstance(data, bytes) or not data or len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("ZIP input is empty or exceeds the compressed size limit")
    files = []
    skills = []
    licenses = []
    executables = []
    total = 0
    # Track implicit parent directories as well as explicit entries, so
    # case/Unicode aliases and file-vs-directory collisions fail closed.
    seen: dict[tuple[str, ...], tuple[tuple[str, ...], bool]] = {}
    explicit: set[tuple[str, ...]] = set()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_FILES:
                raise ValueError("ZIP entry count exceeds limit")
            for entry in entries:
                parts = _parts(entry.orig_filename)
                directory = entry.is_dir()
                mode = stat.S_IFMT(entry.external_attr >> 16)
                if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise ValueError("ZIP contains a link or special file")
                if mode and directory != (mode == stat.S_IFDIR):
                    raise ValueError("ZIP entry type mismatch")
                # FILE_ATTRIBUTE_REPARSE_POINT, including Windows junctions.
                if entry.external_attr & 0x400:
                    raise ValueError("ZIP contains a reparse point")
                if entry.flag_bits & 1:
                    raise ValueError("encrypted ZIP entries are not accepted")
                key = _normalized(parts)
                if key in explicit:
                    raise ValueError("duplicate or aliased ZIP entry")
                explicit.add(key)
                for length in range(1, len(parts) + 1):
                    prefix = parts[:length]
                    prefix_key = _normalized(prefix)
                    is_dir = length < len(parts) or directory
                    previous = seen.setdefault(prefix_key, (prefix, is_dir))
                    if previous != (prefix, is_dir):
                        raise ValueError("ZIP paths alias or collide")
                if directory:
                    if entry.file_size != 0:
                        raise ValueError("ZIP directory has data")
                    continue
                if entry.file_size < 0 or total + entry.file_size > MAX_EXPANDED_BYTES:
                    raise ValueError("ZIP expanded size exceeds limit")
                name = "/".join(parts)
                is_skill = parts[-1] == "SKILL.md"
                if is_skill and entry.file_size > MAX_SKILL_TEXT_BYTES:
                    raise ValueError("SKILL.md exceeds text size limit")
                # Read the data in bounded chunks to validate CRC, decompression
                # and actual size rather than trusting the central directory.
                actual = 0
                body = bytearray() if is_skill else None
                with archive.open(entry, "r") as stream:
                    while chunk := stream.read(64 * 1024):
                        actual += len(chunk)
                        if actual > entry.file_size or total + actual > MAX_EXPANDED_BYTES:
                            raise ValueError("ZIP entry expands beyond declared size or limit")
                        if body is not None:
                            body.extend(chunk)
                if actual != entry.file_size:
                    raise ValueError("ZIP entry size mismatch")
                total += actual
                files.append(name)
                if body is not None:
                    if not body.decode("utf-8-sig").strip():
                        raise ValueError("empty SKILL.md")
                    skills.append(name)
                if parts[-1].upper().startswith(("LICENSE", "COPYING", "NOTICE")):
                    licenses.append(name)
                if (
                    "scripts" in (part.casefold() for part in parts[:-1])
                    or parts[-1].lower().endswith((".py", ".js", ".mjs", ".cjs", ".sh", ".ps1", ".bat", ".cmd", ".exe"))
                    or entry.external_attr >> 16 & 0o111
                ):
                    executables.append(name)
    except (zipfile.BadZipFile, UnicodeError, NotImplementedError, RuntimeError, OSError) as exc:
        raise ValueError("invalid or unsupported ZIP package") from exc
    if not skills:
        raise ValueError("ZIP contains no SKILL.md")
    return ArchivePreview(
        hashlib.sha256(data).hexdigest(), tuple(sorted(files)), tuple(sorted(skills)),
        total, tuple(sorted(licenses)), tuple(sorted(executables)),
    )
