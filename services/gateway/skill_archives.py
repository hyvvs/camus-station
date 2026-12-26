"""Read-only ZIP inspection before a skill import. No code execution or writes."""

from __future__ import annotations

from dataclasses import dataclass
import gzip
import hashlib
import io
import re
import stat
import tarfile
import zlib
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


def _pax_path(block: bytes, global_header: bool) -> str | None:
    """Only path overrides and descriptive metadata, never size or sparse overrides."""
    path = None
    while block:
        digits, _, _ = block.partition(b" ")
        if not digits.isdigit() or len(digits) > 6:
            raise ValueError("invalid tar metadata")
        size = int(digits)
        if size > len(block) or size <= len(digits)+3 or block[size-1] != 10:
            raise ValueError("invalid tar metadata length")
        key, sep, value = block[len(digits)+1:size-1].partition(b"=")
        if not sep or b"\0" in value:
            raise ValueError("invalid tar metadata value")
        if key == b"path" and path is None and not global_header and value:
            path = value.decode("utf-8")
        elif key not in (b"mtime", b"atime", b"ctime", b"comment", b"uid", b"gid", b"uname", b"gname"):
            raise ValueError("unsupported tar metadata")
        block = block[size:]
    return path


def tar_to_zip(data: bytes) -> bytes:
    """Adapt regular local files in memory. The resulting ZIP still requires inspect_zip."""
    if not 0 < len(data) <= MAX_ARCHIVE_BYTES:
        raise ValueError("tar input exceeds limit")
    if data.startswith(b"\x1f\x8b"):
        ceiling = MAX_EXPANDED_BYTES + 1024 * MAX_FILES + 10240
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                data = stream.read(ceiling + 1)
        except (EOFError, OSError, zlib.error) as error:
            raise ValueError("invalid compressed tar") from error
        if len(data) > ceiling:
            raise ValueError("tar stream exceeds limit")
    out = io.BytesIO()
    seen = set()
    offset = total = count = 0
    pending = None
    with zipfile.ZipFile(out, "w") as archive:
        while offset+512 <= len(data):
            block = data[offset:offset+512]
            if block == bytes(512):
                break
            count += 1
            if count > 2 * MAX_FILES:
                raise ValueError("too many tar entries")
            try:
                entry = tarfile.TarInfo.frombuf(block, "utf-8", "strict")
            except tarfile.HeaderError as error:
                raise ValueError("invalid tar header") from error
            start = offset + 512
            offset = start + ((entry.size+511)//512)*512
            if entry.size < 0 or offset > len(data):
                raise ValueError("invalid tar size")
            if entry.type in (tarfile.XHDTYPE, tarfile.XGLTYPE):
                if pending is not None or entry.size > 8192:
                    raise ValueError("unsupported tar metadata")
                pending = _pax_path(data[start:start+entry.size], entry.type == tarfile.XGLTYPE)
                continue
            if entry.type not in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE) or entry.linkname:
                raise ValueError("only regular tar entries are accepted")
            name, pending = pending if pending is not None else entry.name, None
            if entry.isdir() and entry.size:
                raise ValueError("tar directory has data")
            if entry.isdir() and name in (".", "./"):
                continue
            name = name.removeprefix("./")
            if not entry.isdir() and name.endswith("/"):
                raise ValueError("invalid tar file")
            parts = _parts(name)
            key = _normalized(parts)
            total += entry.size
            if key in seen or len(seen) >= MAX_FILES or total > MAX_EXPANDED_BYTES:
                raise ValueError("duplicate or oversized tar contents")
            seen.add(key)
            target = zipfile.ZipInfo("/".join(parts) + ("/" if entry.isdir() else ""))
            target.create_system = 3
            mode = stat.S_IFDIR | 0o755 if entry.isdir() else stat.S_IFREG | 0o644 | (entry.mode & 0o111)
            target.external_attr = mode << 16
            target.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(target, memoryview(data)[start:start+entry.size])
            if out.tell() > MAX_ARCHIVE_BYTES:
                raise ValueError("normalized package exceeds limit")
    if pending is not None or len(data)-offset < 1024 or len(data)%512 or any(memoryview(data)[offset:]):
        raise ValueError("incomplete or concatenated tar")
    return out.getvalue()


def executable_name(name: str) -> bool:
    parts = name.split("/")
    return ("scripts" in (part.casefold() for part in parts[:-1])
            or parts[-1].lower().endswith((".py", ".js", ".mjs", ".cjs", ".sh", ".ps1", ".bat", ".cmd", ".exe")))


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
                if executable_name(name) or entry.external_attr >> 16 & 0o111:
                    executables.append(name)
    except (zipfile.BadZipFile, UnicodeError, NotImplementedError, RuntimeError, OSError) as exc:
        raise ValueError("invalid or unsupported ZIP package") from exc
    if not skills:
        raise ValueError("ZIP contains no SKILL.md")
    return ArchivePreview(
        hashlib.sha256(data).hexdigest(), tuple(sorted(files)), tuple(sorted(skills)),
        total, tuple(sorted(licenses)), tuple(sorted(executables)),
    )
