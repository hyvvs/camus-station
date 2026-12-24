"""Parse marketplace install references as data; never execute pasted commands."""

from __future__ import annotations

from dataclasses import dataclass
import re
import shlex
from urllib.parse import urlsplit, unquote


_OWNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
_REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}")
_SKILL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}")
_SEGMENT = re.compile(r"[A-Za-z0-9_.@+-]{1,200}")


@dataclass(frozen=True)
class SkillSource:
    owner: str
    repo: str
    skill: str | None = None
    ref: str | None = None
    path: str | None = None
    exact_file: bool = False

    @property
    def repository_url(self) -> str:
        return f"https://github.com/{self.owner}/{self.repo}"


def _repo(owner: str, repo: str) -> tuple[str, str]:
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not _OWNER.fullmatch(owner) or not _REPO.fullmatch(repo) or repo in (".", ".."):
        raise ValueError("invalid GitHub repository")
    return owner.lower(), repo.lower()


def _name(value: str) -> str:
    if not _SKILL.fullmatch(value) or value in (".", ".."):
        raise ValueError("invalid skill name")
    return value


def _url(value: str) -> SkillSource:
    url = urlsplit(value)
    if (
        url.scheme != "https" or url.netloc not in ("github.com", "skills.sh", "www.skills.sh")
        or url.query or url.fragment
    ):
        raise ValueError("use an HTTPS github.com or skills.sh skill URL without query or fragment")
    parts = url.path.strip("/").split("/")
    # Decode each segment individually; encoded separators must never create
    # additional path components or escape the selected repository.
    parts = [unquote(part) for part in parts]
    if len(parts) < 2 or any(not _SEGMENT.fullmatch(part) or part in (".", "..") for part in parts):
        raise ValueError("invalid repository URL path")
    owner, repo = _repo(*parts[:2])
    if url.netloc in ("skills.sh", "www.skills.sh"):
        if len(parts) != 3:
            raise ValueError("skills.sh URL must identify an owner, repository and skill")
        return SkillSource(owner, repo, skill=_name(parts[2]))
    if len(parts) == 2:
        return SkillSource(owner, repo)
    if len(parts) < 4 or parts[2] not in ("tree", "blob"):
        raise ValueError("use a repository URL, tree URL or SKILL.md blob URL")
    ref = parts[3]
    tail = parts[4:]
    if parts[2] == "blob":
        if not tail or tail[-1] != "SKILL.md":
            raise ValueError("a skill file URL must point to SKILL.md")
        tail = tail[:-1]
    # GitHub permits slash-containing refs. Resolving ref/path ambiguity is
    # the fetcher's responsibility, not a reason to guess a commit here.
    return SkillSource(owner, repo, ref=ref, path="/".join(tail) or None, exact_file=parts[2] == "blob")


def parse_skill_source(value: str) -> SkillSource:
    """Accept URLs or the exact ecosystem install syntax, as inert text.

    The returned ref (if any) is NOT a pin or proof of origin. The importer
    must resolve the GitHub ref and path to an exact commit, verify archive
    provenance, then select the package. No network or filesystem access
    occurs here.
    """
    if not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise ValueError("provide a skill URL or install command")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("install input must be one line")
    value = value.strip()
    if value.startswith("https://"):
        return _url(value)
    try:
        tokens = shlex.split(value, posix=True)
    except ValueError:
        raise ValueError("invalid install command quoting") from None
    if (len(tokens) not in (4, 6) or tokens[:3] != ["npx", "skills", "add"]
            or (len(tokens) == 6 and tokens[4] != "--skill")):
        raise ValueError("use npx skills add <repo> --skill <name> (pasted text only)")
    source, skill = tokens[3], _name(tokens[5]) if len(tokens) == 6 else None
    if source.startswith("https://"):
        result = _url(source)
        if skill is None:
            return result
        if result.skill is not None and result.skill != skill:
            raise ValueError("conflicting skill names")
        return SkillSource(result.owner, result.repo, skill, result.ref, result.path, result.exact_file)
    parts = source.split("/")
    if len(parts) != 2:
        raise ValueError("repository must be owner/repo or an HTTPS URL")
    owner, repo = _repo(*parts)
    return SkillSource(owner, repo, skill=skill)
