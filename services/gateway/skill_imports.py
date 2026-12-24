"""Private, expiring package review. Network access only for explicit public search and source requests."""
import asyncio
import base64
from dataclasses import dataclass, replace
import hashlib
import io
import json
import re
import secrets
import time
from urllib.parse import quote
import zipfile

from fastapi import Depends, HTTPException, Request, Response
import httpx

from skill_archives import executable_name, inspect_zip, tar_to_zip, ArchivePreview, MAX_ARCHIVE_BYTES, MAX_EXPANDED_BYTES, MAX_FILES
from skill_registry import (AlreadyInstalled, RegistryConflict, SkillRegistry, SkillNotFound, ReviewedImport, _LOCK,
                            _canonical_id, _applicable_license_files, _selected_files,
                            _PERMISSIVE_LICENSES, _content_digest)
from skill_sources import parse_skill_source
from skill_permissions import SkillPermissions, _LOCK as policy_lock


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def require(condition, message, status=400):
    if not condition:
        raise HTTPException(status, message)


@dataclass(frozen=True)
class Origin:
    kind: str
    repo: str = ""
    ids: str = ""
    commit: str = ""

    def reviewer(self, owner):
        return "hub-" + digest(owner)[:24] + "/" + (self.repo or self.kind)

    def pin(self):
        return "github.com/" + self.repo + "#" + self.ids + "@" + self.commit if self.repo else None

    def label(self):
        return self.pin() or ("Local folder" if self.kind == "folder" else "Local ZIP")

    def decision(self):
        return "/".join(("hub", self.kind, self.ids, self.commit, secrets.token_hex(12)))


def origin_for(registry, owner, row):
    # Only the gateway creates this receipt. Never use a package URL, README,
    # skill name, author declaration or a local content digest as a Git pin.
    meta = registry._version_metadata(owner, row["skillId"], row["versionRef"])
    return receipt_origin(owner, meta)


def receipt_origin(owner, meta):
    review = meta["review"]
    ref = review["decisionRef"]
    if not re.fullmatch(r"hub/(?:github/[1-9]\d{0,19}\.[1-9]\d{0,19}/[a-f0-9]{40}|(?:zip|folder)//)/[0-9a-f]{24}", ref):
        return None
    _, kind, ids, commit, _ = ref.split("/")
    repo = review["reviewedBy"].partition("/")[2] if kind == "github" else ""
    if repo:
        parsed = parse_skill_source("https://github.com/" + repo)
        if repo != parsed.owner + "/" + parsed.repo:
            return None
    origin = Origin(kind, repo, ids, commit)
    return origin if origin.reviewer(owner) == review["reviewedBy"] and bool(repo) == bool(commit) else None


def handle(row, origin):
    return dict(skillId=row["skillId"], versionRef=row["versionRef"],
                installationId=row["installationId"], remote=bool(origin.repo))


async def fetch(client, url, maximum, provider="GitHub"):
    async with client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response:
        require(response.status_code != 429 and not (response.status_code == 403
                and response.headers.get("x-ratelimit-remaining") == "0"),
                f"{provider} is limiting requests. Try later or open a local ZIP.", 429)
        require(response.status_code == 200 and response.headers.get("content-encoding", "identity") == "identity",
                f"{provider} could not verify this public source. Check the URL or try again later.", 502)
        result = bytearray()
        async for part in response.aiter_bytes(65536):
            require(len(result) + len(part) <= maximum, f"This {provider} source is too large.", 413)
            result.extend(part)
        return bytes(result)


def github_matches(items):
    """Do not resolve conflicting repository or publisher IDs by list order."""
    matches, names, ambiguous = {}, {}, set()
    for item in items:
        try:
            if item["private"] is not False or item.get("archived") or item.get("disabled"):
                continue
            repo = item["full_name"]
            candidate = parse_skill_source("https://github.com/" + repo)
            key = candidate.owner + "/" + candidate.repo
            if repo.lower() != key:
                continue
            owner, number = item["owner"]["id"], item["id"]
            if not all(type(i) is int and 0 < i < 10**20 for i in (owner, number)):
                continue
            identity = f"{owner}.{number}"
            if number in names and names[number] != key:
                ambiguous.update((key, names[number]))
            if key in matches and matches[key]["identity"] != identity:
                ambiguous.add(key)
            names[number] = key
            description = item.get("description")
            matches.setdefault(key, dict(source=candidate.repository_url, repo=repo, identity=identity,
                description=label(description, 160) if isinstance(description, str) else ""))
        except (KeyError, ValueError, TypeError):
            continue
    for key in ambiguous:
        matches.pop(key, None)
    return matches, ambiguous


def catalog_matches(items):
    """The public CLI catalog supplies hints only. Never fetch a result-provided URL."""
    matches = {}
    for item in items:
        try:
            slug = item["id"]
            candidate = parse_skill_source("https://skills.sh/" + slug)
            repo = candidate.owner + "/" + candidate.repo
            name = candidate.skill
            if (not name or slug.rpartition("/")[0].lower() != repo or slug.rpartition("/")[2] != name
                    or item.get("source", repo).lower() != repo):
                continue
            matches.setdefault(repo, {}).setdefault(name, dict(name=name, source=f"https://skills.sh/{repo}/{name}"))
        except (AttributeError, KeyError, ValueError, TypeError):
            continue
    return matches


async def search_page(directory, query, transport):
    github = directory == "github"
    provider = "GitHub" if github else "skills.sh"
    if github:
        url = "https://api.github.com/search/repositories?q=" + quote(
            (query + " topic:agent-skill archived:false").strip(), safe="") + "&per_page=12"
    else:
        url = "https://skills.sh/api/search?q=" + quote(query, safe="") + "&limit=12"
    try:
        async with asyncio.timeout(12), httpx.AsyncClient(
                transport=transport, follow_redirects=False, trust_env=False, timeout=10) as client:
            result = json.loads(await fetch(client, url, 512 * 1024, provider))
        items = result.get("items" if github else "skills")
        if not isinstance(items, list):
            raise ValueError()
        return items[:12], result.get("incomplete_results") is True or len(items) > 12
    except HTTPException as error:
        return error
    except (httpx.HTTPError, TimeoutError, ValueError, RecursionError, AttributeError):
        return HTTPException(502, f"{provider} search is unavailable. Try again or open a local package.")


async def discover(body, transport):
    """Send only an explicit public query to the selected directories."""
    query = body.get("query")
    directory = body.get("directory", "github")
    require(set(body) <= {"query", "directory"} and directory in ("github", "skills.sh", "both")
            and isinstance(query, str) and len(query) <= 96 and re.fullmatch(r"[\w +.#-]*", query)
            and (len(query.strip()) >= 2 or (directory == "github" and not query.strip())),
            "Enter at least two characters or browse GitHub.")
    query = " ".join(query.split())
    sources = ("github", "skills.sh") if directory == "both" else (directory,)
    pages = await asyncio.gather(*(search_page(key, query, transport) for key in sources))
    failed = [key for key, page in zip(sources, pages) if isinstance(page, HTTPException)]
    if len(failed) == len(sources):
        if len(pages) == 1:
            raise pages[0]
        raise HTTPException(502, "Both searches are unavailable. Try again or open a local package.")
    partial = False
    matches, ambiguous, catalog = {}, set(), {}
    for key, page in zip(sources, pages):
        if key in failed:
            continue
        items, truncated = page
        if key == "github":
            matches, ambiguous = github_matches(items)
            empty = not matches
        else:
            catalog = catalog_matches(items)
            empty = not catalog
        partial |= truncated or bool(items and empty)
    for repo, entries in catalog.items():
        if repo not in ambiguous:
            matches.setdefault(repo, dict(repo=repo))["skills"] = list(entries.values())
    result = dict(results=list(matches.values()), partial=partial or bool(ambiguous or failed))
    if failed:
        result["unavailable"] = failed
    return result


async def remote(source, transport, expected=None, identity_hint=None):
    repo = source.owner + "/" + source.repo
    api = "https://api.github.com/repos/" + repo
    async with httpx.AsyncClient(transport=transport, follow_redirects=False, trust_env=False,
                                 timeout=12) as client:
        async def identity():
            info = json.loads(await fetch(client, api, 512 * 1024))
            ids = (info["owner"]["id"], info["id"])
            require(info["full_name"].lower() == repo and info["private"] is False
                    and all(type(i) is int and 0 < i < 10**20 for i in ids),
                    "The public GitHub repository identity changed.", 409)
            return ".".join(map(str, ids)), info["default_branch"]

        ids, branch = await identity()
        require(identity_hint is None or identity_hint == ids, "This search result changed. Search again.", 409)
        require(not expected or expected.ids == ids, "Publisher or repository changed. Update stopped.", 409)
        ref = source.ref or branch
        exact = re.fullmatch("[0-9a-fA-F]{40}", ref)
        require(exact or ref == branch, "Use a repository URL or a link with the full commit ID.")
        commit = json.loads(await fetch(client, api + "/commits/" + quote(ref, safe=""), 2 * 1024**2))["sha"]
        require(re.fullmatch("[0-9a-f]{40}", commit) and (not exact or commit == ref.lower()),
                "GitHub returned a different commit.", 409)
        data = await fetch(client, "https://codeload.github.com/" + repo + "/zip/" + commit, MAX_ARCHIVE_BYTES)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            require(archive.comment == commit.encode(), "The archive does not match the GitHub commit.", 409)
        require((ids, branch) == await identity(), "The repository changed during review.", 409)
        return data, Origin("github", repo, ids, commit)


def clean(path):
    require(not re.search(r"(^|/)(\.git(/|$)|\.env($|\.)|id_rsa$|id_ed25519$|credentials$)|\.(pem|key|p12|pfx)$|[\u202a-\u202e\u2066-\u2069]",
                          path, re.I), "Remove private or ambiguous files before importing.")


def local(data):
    if set(data) == {"tar"} and isinstance(data["tar"], str):
        return tar_to_zip(base64.b64decode(data["tar"], validate=True)), Origin("zip")
    if set(data) == {"archive"} and isinstance(data["archive"], str):
        return base64.b64decode(data["archive"], validate=True), Origin("zip")
    require(set(data) == {"folder"} and isinstance(data["folder"], list)
            and 0 < len(data["folder"]) <= MAX_FILES, "Choose one ZIP, folder or public GitHub source.")
    output, paths, roots = io.BytesIO(), set(), set()
    with zipfile.ZipFile(output, "w") as archive:
        for record in data["folder"]:
            require(isinstance(record, dict) and set(record) == {"name", "content"},
                    "Invalid folder entry.")
            path = record["name"]
            require(isinstance(path, str) and "/" in path and len(path) <= 1024 and path not in paths
                    and not re.search(r"(^|/)\.", path) and not path.endswith("/")
                    and isinstance(record["content"], str), "Choose a single folder without hidden files.")
            clean(path)
            paths.add(path)
            roots.add(path.split("/")[0])
            archive.writestr(zipfile.ZipInfo(path), base64.b64decode(record["content"], validate=True))
    require(len(roots) == 1, "Choose one skill folder.")
    return output.getvalue(), Origin("folder")


@dataclass(frozen=True)
class Ticket:
    session: tuple
    expires: float
    origin: Origin
    data: bytes
    audit: ArchivePreview
    paths: tuple
    update: dict | None
    pin_token: str | None = None
    preview_ref: str = ""
    labels: tuple = ()
    converted: bool = False
    continued: bool = False
    pack_files: dict | None = None


def pack_entries(archive, audit, paths):
    """Fingerprint each complete portable directory independently, off the event loop."""
    roots = {path.partition("/")[0] for path in paths}
    if not 2 <= len(paths) <= 8 or len(roots) != len(paths) or not all(r.startswith("pack-") for r in roots):
        return None
    # Extra parent notices or an ambiguous sibling must force ordinary review.
    leaves = {root: {} for root in roots}
    flagged = set(audit.executable_candidates)
    for path in audit.files:
        root, _, relative = path.partition("/")
        if root not in roots or not relative:
            return None
        leaves[root][relative] = (hashlib.sha256(archive.read(path)).hexdigest(), path in flagged)
    return leaves


def matching_leaf(ticket, meta):
    """Mirror the export envelope without inferring ancestry or copying trust."""
    root = "pack-" + meta["skillId"]
    leaf = ticket.pack_files.get(root)
    if not leaf:
        return None
    prefix = meta["selectedSkillFile"][:-8]
    flags = set(meta["executableCandidates"])
    expected = {prefix + name: (sha, name in flags) for name, sha in meta["files"].items()}
    expected.update({name: (sha, False) for name, sha in meta["inheritedNotices"].items()})
    if all(name.startswith(root + "/") for name in expected):
        expected = {name[len(root)+1:]: value for name, value in expected.items()}
        prefix = prefix[len(root)+1:]
    if not prefix and not meta["inheritedNotices"] and meta["skillId"]+"/SKILL.md" in leaf:
        # A nameless single-file root gets its installed ID as a folder.
        prefix = meta["skillId"] + "/"
        expected = {prefix + name: value for name, value in expected.items()}
    if expected == leaf:
        return root + "/" + prefix + "SKILL.md"
    return None


def collection_progress(registry, ticket):
    """Report exact current and staged receipts, never infer approval from names."""
    if not ticket.labels:
        return {}
    owner = ticket.session[0]
    available = set(ticket.paths)
    matches = {}
    # Rebuild from installed versions, including after process replacement.
    # An unrelated unreadable record must not prevent preview or invalidate a save.
    try:
        with _LOCK:
            for row in registry.list(owner):
                for version in row["versions"]:
                    meta = registry._version_metadata(owner, row["skillId"], version)
                    path = meta["selectedSkillFile"]
                    exact = path in available and meta["archiveSha256"] == ticket.audit.sha256
                    if not exact and not ticket.pack_files:
                        continue
                    if receipt_origin(owner, meta) != ticket.origin:
                        continue
                    if not exact:
                        path = matching_leaf(ticket, meta)
                    if path in available:
                        if version == row["versionRef"]:
                            matches[path] = "installed" if exact else "same-files"
                        else:
                            matches.setdefault(path, "saved" if exact else "saved-files")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, SkillNotFound):
        return {}
    return matches


def preview_fields(key, ticket, registry):
    # The tab holds only the locator and opaque fingerprints. Resume
    # requires the original live session and never extends the deadline.
    paths = set(ticket.paths)
    registered = collection_progress(registry, ticket)
    labels = [dict(row, registered=registered[row["path"]]) if row["path"] in registered else row
              for row in ticket.labels if row["path"] in paths]
    result = dict(token=key, paths=ticket.paths, source=ticket.origin.label(),
                  labels=labels,
                  previewRef=ticket.preview_ref,
                  archiveRef=digest([ticket.audit.sha256, ticket.origin.label()]),
                  entries=[digest(path) for path in ticket.paths])
    if ticket.converted:
        result["converted"] = True
    if ticket.continued:
        result["continued"] = True
    return result


def approved_pins(policy, session):
    """Only numeric GitHub receipts can be resolved again. Local and starter labels cannot."""
    result = {}
    for value, epoch in policy.trusted_source_receipts(session[0], "personal"):
        match = re.fullmatch(r"github\.com/([^/#]+/[^/#]+)#([1-9][0-9]{0,19}\.[1-9][0-9]{0,19})@([a-f0-9]{40})", value)
        if not match:
            continue
        repo, ids, commit = match.groups()
        try:
            parsed = parse_skill_source("https://github.com/" + repo)
        except ValueError:
            continue
        if parsed.owner + "/" + parsed.repo != repo:
            continue
        result[digest(["trusted-import", session, value, epoch])] = Origin("github", repo, ids, commit)
    return result


def collection_roots(audit):
    """Mark ambiguous parents without hiding independently reviewable children."""
    parents = set()
    for path in audit.skill_files:
        directory = path.rpartition("/")[0]
        while directory:
            directory = directory.rpartition("/")[0]
            parents.add(directory + "/" if directory else "")
    return {path for path in audit.skill_files if path[:-8] in parents}


def candidates(data, origin, source, update):
    audit = inspect_zip(data)
    for name in audit.files:
        clean(name)
    paths = audit.skill_files
    if origin.repo:
        root = source.repo + "-" + origin.commit + "/"
        require(all(name.lower().startswith(root) for name in audit.files),
                "Unexpected repository archive root.")
        if update:
            relative = update["selectedSkillFile"].partition("/")[2]
            paths = tuple(name for name in paths if name[len(root):] == relative)
        elif source.exact_file:
            target = (source.path + "/" if source.path else "") + "SKILL.md"
            paths = tuple(name for name in paths if name[len(root):] == target)
        elif source.path:
            paths = tuple(name for name in paths if name[len(root):].startswith(source.path + "/"))
        if source.skill:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                def match(name):
                    relative = name[len(root):]
                    if "/" in relative:
                        return relative.split("/")[-2] == source.skill
                    text = archive.read(name).decode("utf-8-sig").replace("\r\n", "\n")
                    return declared(text, "name") == source.skill
                paths = tuple(name for name in paths if match(name))
    require(paths, "No matching SKILL.md found. Check the selected folder and source.")
    labels, pack_files = [], None
    if len(paths) > 1:
        parents = collection_roots(audit)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if origin.kind == "zip" and not parents:
                pack_files = pack_entries(archive, audit, paths)
            for path in paths:
                # Read only a bounded header. Descriptions never enter the manifest resolver.
                with archive.open(path) as file:
                    header = file.read(8192).decode("utf-8-sig", "replace").replace("\r\n", "\n")
                labels.append(dict(path=path, collection=path in parents, name=label(declared(header, "name"), 100),
                                   description=label(declared(header, "description"), 160)))
    return audit, paths, labels, pack_files


def label(text, limit):
    return " ".join("".join(c for c in text[:512] if c.isprintable() or c.isspace()).split())[:limit]


def declared(text, key):
    """Display hints only. Do not interpret YAML or treat claims as capabilities."""
    if not text.startswith("---\n"):
        return ""
    header, separator, _ = text[4:].partition("\n---")
    match = re.search(r"(?m)^" + key + r":[ \t]*([^\n]+)$", header) if separator else None
    return match[1].strip().strip("'\"") if match else ""


def inactive_files(payload, scripts):
    """Report archive findings without importing, evaluating or exposing script bodies."""
    kinds = {"py": "Python", "mjs": "JavaScript module", "js": "JavaScript",
             "cjs": "CommonJS", "sh": "Shell", "ps1": "PowerShell",
             "cmd": "Windows command", "bat": "Windows batch", "exe": "Windows binary"}
    return [dict(path=path, kind=kinds.get(path.lower().rpartition(".")[2], "Possible executable"),
                 size=len(payload[path]), digest=hashlib.sha256(payload[path]).hexdigest())
            for path in sorted(scripts)]


def content(name, origin, sha, payload, notices, scripts, prefix):
    text = payload["SKILL.md"].decode("utf-8-sig").replace("\r\n", "\n")
    tools = declared(text, "allowed-tools") or declared(text, "tools")
    findings = []
    if tools:
        findings.append("Declared tools · " + tools[:256])
    # Inspect bounded text samples. A match is informational and a clean
    # sample is never authority to run code, use tools or reach a service.
    sample = b"\n".join(chunk[:16384] for chunk in payload.values()).lower()
    for markers, label in [
        ((b"https://", b"http://", b"fetch(", b"curl ", b"wget "), "Links or network requests"),
        ((b"$home", b"~/", b"/etc/", b"../", b"%userprofile%"), "Paths outside the package"),
        ((b"base64", b"eval(", b"atob("), "Encoded or dynamically evaluated content"),
    ]:
        if any(value in sample for value in markers):
            findings.append(label)
    from skill_guidance import parse, launcher, instruction_file
    form = launcher(payload)
    reasons = []
    if form is False:
        reasons.append("Check the package actions. Camus supports simple forms and static text commands."
                       if any(path.startswith("commands/") for path in payload) else
                       "This skill.ui.json does not match the supported form fields.")
    if scripts:
        reasons.append("Executable files stay inactive.")
    if any(not instruction_file(path) and prefix + path not in notices for path in payload):
        reasons.append("This package includes supporting files that the instruction reader cannot load.")
    if not parse(payload):
        reasons.append("Use a nonempty SKILL.md up to 16,000 bytes with simple name, title, description or license fields.")
    plain = not reasons
    return dict(name=name, source=origin.label(), digest=sha, files=sorted(payload),
                **({"inactiveFiles": inactive_files(payload, scripts)} if scripts else {}),
                instructions=text, description=declared(text, "description")[:400],
                **({"launcher": form} if form else {}),
                notices=[dict(path=key, text=value.decode("utf-8-sig")) for key, value in sorted(notices.items())],
                compatibility="Instructions only · Enable and approve in Skills to use" if plain else
                              "Stored for review only · No Chat or Classroom runner",
                limitations=reasons,
                warnings=(["Contains possible executables. Camus keeps these files inactive."] if scripts else [])
                + findings + ["Sampled file check only. No tool access granted. External audit unavailable."])


def selected_package(registry, owner, selection):
    require(isinstance(selection, dict) and isinstance(selection.get("skillId"), str),
            "Choose an installed package.")
    row = registry.detail(owner, selection["skillId"], workspace="personal")
    origin = origin_for(registry, owner, row)
    require(origin and handle(row, origin) == selection, "Package changed. Reopen Skills.", 409)
    return row, origin


def export_review(session, row):
    return digest(["export", session, row["installationId"], row["versionRef"], row["revision"],
                   row["enablementRevision"]])


def portable(registry, session, selection):
    """Export a single active receipt, never the source archive or local registry."""
    owner = session[0]
    with _LOCK:
        row, origin = selected_package(registry, owner, selection["package"])
        require(selection["review"] == export_review(session, row), "Review installed files in this session.", 409)
        payload = registry.verified_package(owner, row["skillId"], row["versionRef"])
        inherited = {name: registry.read(owner, row["skillId"], name, inherited_notice=True,
                                         version_ref=row["versionRef"]) for name in row["inheritedNotices"]}
    prefix = row["selectedSkillFile"][:-8]
    # A nameless root originally derived its ID from the source ZIP or repo.
    # Give it a stable folder name without editing the reviewed Markdown.
    if not prefix or (origin.repo and prefix.count("/") == 1):
        header = payload["SKILL.md"].decode("utf-8-sig").replace("\r\n", "\n")
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", declared(header, "name")):
            prefix = row["skillId"] + "/"
    files = {prefix + name: body for name, body in payload.items()}
    files.update(inherited)
    flagged = {prefix + name for name in row["executableCandidates"]}
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, body in sorted(files.items()):
            clean(name)
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            # Preserve the reviewed classification. Never grant execute mode
            # just because the original had a script extension.
            item.external_attr = (0o100755 if name in flagged and not executable_name(name) else 0o100644) << 16
            archive.writestr(item, body, compress_type=zipfile.ZIP_DEFLATED)
            require(output.tell() <= MAX_ARCHIVE_BYTES, "The portable package exceeds 16 MiB.")
    data = output.getvalue()
    audit = inspect_zip(data)
    selected = prefix + "SKILL.md"
    require(audit.skill_files == (selected,) and
            set(_selected_files(audit, selected)) == {prefix + name for name in payload} and
            set(_applicable_license_files(audit, selected)) == set(inherited) |
                {prefix + name for name in payload if row["selectedSkillFile"][:-8] + name in row["reviewedLicenseFiles"]} and
            set(audit.executable_candidates).intersection(_selected_files(audit, selected)) == flagged,
            "The reviewed files could not be preserved in this package.", 409)
    return data, row


def validate_selections(selections, minimum):
    require(isinstance(selections, list) and minimum <= len(selections) <= 8,
            "Check how many packages are selected.")
    for item in selections:
        require(isinstance(item, dict) and set(item) == {"package", "review"}
                and isinstance(item["package"], dict) and isinstance(item["package"].get("skillId"), str),
                "Review every installed package first.", 409)
    names = [item["package"]["skillId"] for item in selections]
    require(len(set(names)) == len(names), "Choose each package only once.")


def portable_pack(registry, session, selections):
    """Combine independent reviewed leaves in the existing collection format."""
    validate_selections(selections, 2)
    output = io.BytesIO()
    receipts, leaves = [], {}
    expanded = count = 0
    with zipfile.ZipFile(output, "w") as archive:
        for item in sorted(selections, key=lambda selection: selection["package"]["skillId"]):
            data, row = portable(registry, session, item)
            receipts.append((item, row))
            audit = inspect_zip(data)
            expanded += audit.expanded_bytes
            count += len(audit.files)
            require(expanded <= MAX_EXPANDED_BYTES and count <= MAX_FILES, "Choose fewer or smaller packages.")
            selected, = audit.skill_files
            # Isolate inherited notices. Repacking the same leaf must not
            # accumulate wrapper directories or change its paths again.
            root = "pack-" + row["skillId"] + "/"
            if all(name.startswith(root) for name in audit.files):
                root = ""
            leaves[root + selected] = (
                {root + path for path in _selected_files(audit, selected)},
                {root + path for path in _applicable_license_files(audit, selected)},
                {root + path for path in audit.executable_candidates})
            with zipfile.ZipFile(io.BytesIO(data)) as source:
                for original in source.infolist():
                    entry = zipfile.ZipInfo(root + original.filename)
                    entry.create_system = original.create_system
                    entry.external_attr = original.external_attr
                    archive.writestr(entry, source.read(original), compress_type=zipfile.ZIP_DEFLATED)
                    require(output.tell() <= MAX_ARCHIVE_BYTES, "The skill pack exceeds 16 MiB.")
    data = output.getvalue()
    audit = inspect_zip(data)
    require(set(audit.skill_files) == set(leaves), "Check the selected skill folders.", 409)
    for selected, (files, notices, scripts) in leaves.items():
        require(set(_selected_files(audit, selected)) == files and
                set(_applicable_license_files(audit, selected)) == notices and
                set(audit.executable_candidates).intersection(files) == scripts,
                "The collection could not preserve the reviewed package.", 409)
    return data, receipts


def installed(registry, owner, selection):
    row, origin = selected_package(registry, owner, selection)
    payload = registry.verified_package(owner, row["skillId"], row["versionRef"])
    prefix = row["selectedSkillFile"][:-8]
    notices = {path: payload[path[len(prefix):]] if path.startswith(prefix) else
               registry.read(owner, row["skillId"], path, inherited_notice=True, version_ref=row["versionRef"])
               for path in row["reviewedLicenseFiles"]}
    return row, origin, content(row["skillId"], origin, row["archiveSha256"], payload, notices,
                                row["executableCandidates"], prefix)


def compare_import(registry, owner, row, incoming, notices, prefix, version, scripts):
    """Compare only this reviewed leaf. Never transplant its grants or trust."""
    from skill_guidance import launcher

    name, current = row["skillId"], row["versionRef"]
    active = registry.verified_package(owner, name, current)
    old_prefix = row["selectedSkillFile"][:-8]
    baseline = {path: active[path[len(old_prefix):]] if path.startswith(old_prefix) else
                registry.read(owner, name, path, inherited_notice=True, version_ref=current)
                for path in row["reviewedLicenseFiles"]}

    def relative(files, root):
        # The portable pack envelope scopes inherited licenses. Keep the
        # exact paths for the version hash and compare the scoped names here.
        wrapper = "pack-" + name + "/"
        trim = len(wrapper) if root.startswith(wrapper) and all(k.startswith(wrapper) for k in files) else 0
        return {key[trim:]: value for key, value in files.items()}

    def changes(before, after):
        return dict(added=sorted(after.keys() - before.keys()), removed=sorted(before.keys() - after.keys()),
                    changed=sorted(k for k in before.keys() & after.keys() if before[k] != after[k]))

    files = changes(active, incoming)
    terms = changes(relative(baseline, old_prefix), relative(notices, prefix))
    flags = sorted(set(row["executableCandidates"]) ^ set(scripts))
    result = dict(current=current, incoming=version, files=files, notices=terms, scriptChanges=flags,
                  repacked=not flags and not any(files.values()) and not any(terms.values()) and current != version)
    if "SKILL.md" in files["changed"]:
        result["instructions"] = active["SKILL.md"].decode("utf-8-sig").replace("\r\n", "\n")
    previous, proposed = launcher(active), launcher(incoming)
    if previous != proposed:
        result.update(actionsChanged=True, previousActions=previous, incomingActions=proposed)
    return result


def details(registry, owner, ticket, token, selected, comparison=None):
    require(isinstance(selected, str) and selected in ticket.paths, "Select a skill from this review.")
    audit, origin = ticket.audit, ticket.origin
    require(selected not in collection_roots(audit), "This folder contains nested skills. Open the collection and choose a child skill.")
    paths = _selected_files(audit, selected)
    licenses = _applicable_license_files(audit, selected)
    prefix = selected[:-8]
    with zipfile.ZipFile(io.BytesIO(ticket.data)) as archive:
        require(sum(archive.getinfo(name).file_size for name in licenses) <= 2 * 1024**2,
                "Notices are too large for in-app review.")
        payload = {path[len(prefix):]: archive.read(path) for path in paths}
        notices = {path: archive.read(path) for path in licenses}
    header = payload["SKILL.md"].decode("utf-8-sig").replace("\r\n", "\n")
    title = declared(header, "name")
    fallback = prefix.rstrip("/").split("/")[-1] if prefix else ""
    if origin.repo and prefix.count("/") == 1:
        fallback = origin.repo.split("/")[1]
    name = _canonical_id(title if re.fullmatch(r"[a-zA-Z0-9._-]+", title) else
                         fallback or "skill-" + audit.sha256[:12])
    scripts = {path[len(prefix):] for path in paths if path in audit.executable_candidates}
    result = content(name, origin, audit.sha256, payload, notices, scripts, prefix)
    version = "sha256:" + _content_digest(payload, {k: v for k, v in notices.items() if k not in paths})
    blocked = None
    existing = None
    try:
        existing = registry.detail(owner, name, workspace="personal")
    except SkillNotFound:
        pass
    if ticket.update:
        require(existing and existing == ticket.update, "The installation changed. Check again.", 409)
    if existing:
        current = origin_for(registry, owner, existing)
        if (not current or (origin.kind, origin.ids, origin.repo) != (current.kind, current.ids, current.repo)
                or (origin.repo and selected.partition("/")[2] != existing["selectedSkillFile"].partition("/")[2])):
            blocked = "This name belongs to a different source. No changes were made."
        elif version in existing["versions"]:
            blocked = "This version is already in Skills."
    if name == "socratic-tutor":
        blocked = "Use the built-in Socratic tutor controls for this package."
    terms = "\n".join(row["text"] for row in result["notices"])
    identifiers = set(re.findall(r"(?i)SPDX-License-Identifier:\s*([^\r\n]+)", terms + "\n" + header))
    declared_license = declared(header, "license")
    if declared_license in _PERMISSIVE_LICENSES:
        identifiers.add(declared_license)
    if (not terms.strip() or any(not row["text"].strip() for row in result["notices"])
            or not any(path.split("/")[-1].lower().startswith(("license", "licence", "copying")) for path in licenses)
            or not identifiers <= _PERMISSIVE_LICENSES
            or re.search(r"(?i)\b(?:[AL]?GPL|GNU|MPL|SSPL|BUSL|proprietary|noncommercial|unknown|unlicensed)\b",
                         terms + "\n" + declared_license)):
        blocked = "Missing or restricted license evidence. A separate review is required."
    review = digest([token, ticket.session, selected, version, existing, audit.sha256])
    if comparison is not None:
        require(existing and not blocked and comparison["review"] == review and
                isinstance(comparison["against"], str) and comparison["against"] in existing["versions"],
                "The installed versions changed. Review the package again.", 409)
    if existing and not blocked:
        base = existing
        current = existing["versionRef"]
        alternatives = [ref for ref in reversed(existing["versions"]) if ref != current]
        if alternatives:
            result["compareVersions"] = [current, *alternatives]
        if comparison and comparison["against"] != current:
            base = registry._version_metadata(owner, name, comparison["against"])
            prior = receipt_origin(owner, base)
            require(prior and (prior.kind, prior.ids, prior.repo) == (origin.kind, origin.ids, origin.repo),
                    "This saved version has a different source.", 409)
        diff = compare_import(registry, owner, base, payload, notices, prefix, version, scripts)
        if base is not existing:
            # The user selected a reference, not necessarily a common ancestor.
            # Highlight independent edits without prescribing a merge.
            reference = registry.verified_package(owner, name, base["versionRef"])
            active = registry.verified_package(owner, name, current)
            diff["divergent"] = sorted(path for path in reference.keys() | active.keys() | payload.keys()
                                       if reference.get(path) != active.get(path)
                                       and reference.get(path) != payload.get(path)
                                       and active.get(path) != payload.get(path))
        result["comparison"] = diff
    return dict(result, selected=selected, staged=bool(existing), choices=sorted(_PERMISSIVE_LICENSES),
                blocked=blocked, required=sorted(identifiers), review=review)


def register_imports(app, library, csrf, current):
    from personal_skills import instructions
    config, tickets = library.config, {}
    slots = asyncio.Semaphore(2)
    searches = asyncio.Semaphore(2)
    downloads = asyncio.Semaphore(2)

    @app.post("/gateway/skill-library/imports/{operation}")
    async def imports(operation: str, request: Request, response: Response, principal=Depends(csrf)):
        response.headers["Cache-Control"] = "private, no-store"
        require(config.continuous_frontend and operation in {"pins", "search", "preview", "resume", "details", "installed", "install", "export", "export-pack", "confirm-export"},
                "Not found", 404)
        require(principal.origin == config.authority_origin and not request.query_params, "Use Skills in General.", 403)
        owner = principal.owner_id
        session = (owner, principal.session_hash)
        registry = SkillRegistry(config.state_dir / "skills")

        policy = SkillPermissions(config.state_dir / "skill-permissions")

        def trusted(token):
            require(isinstance(token, str), "Choose a trusted version.")
            origin = approved_pins(policy, session).get(token)
            require(origin is not None, "Source approval changed. Reopen trusted versions.", 409)
            return origin

        def active():
            actor = current(request)
            require(session == (actor.owner_id, actor.session_hash), "Session changed. Reopen Skills.", 401)
            for key, entry in tuple(tickets.items()):
                if entry.expires <= time.monotonic():
                    tickets.pop(key)

        try:
            # Bound incoming bodies first. A stalled directory or GitHub download
            # must not tie up the local review, install or export slots.
            require(not slots.locked(), "Another package review is in progress. Try again shortly.", 429)
            async with slots:
                body = await instructions(request, 24 * 1024**2 if operation == "preview" else 16 * 1024)
            capacity = slots
            if operation == "search":
                capacity = searches
            elif operation == "preview" and {"source", "update", "pin"}.intersection(body):
                capacity = downloads
            require(not capacity.locked(), "Another package review is in progress. Try again shortly.", 429)
            async with capacity:
                active()
                if operation == "resume":
                    require(set(body) == {"previewRef"} and isinstance(body["previewRef"], str)
                            and re.fullmatch(r"[a-f0-9]{64}", body["previewRef"]), "Choose a package again.")
                    match = next(((key, ticket) for key, ticket in tickets.items()
                                  if ticket.session == session and ticket.update is None
                                  and ticket.preview_ref == body["previewRef"]), None)
                    require(match is not None, "Choose the same archive, folder or link to resume review.", 409)
                    key, ticket = match
                    if ticket.pin_token:
                        require(trusted(ticket.pin_token) == ticket.origin, "Review the trusted version again.", 409)
                    return preview_fields(key, ticket, registry)
                if operation == "confirm-export":
                    # The client has received the bytes. A package may have
                    # changed or disappeared during transfer.
                    require(set(body) == {"selections"}, "Review the selected packages first.", 409)
                    validate_selections(body["selections"], 1)
                    with _LOCK:
                        for item in body["selections"]:
                            latest, _ = selected_package(registry, owner, item["package"])
                            require(item["review"] == export_review(session, latest),
                                    "Package changed. Review the current version.", 409)
                    active()
                    return {"current": True}
                if operation in {"export", "export-pack"}:
                    if operation == "export-pack":
                        require(set(body) == {"selections"}, "Review the selected packages first.", 409)
                        data, receipts = await asyncio.to_thread(portable_pack, registry, session, body["selections"])
                        filename = "camus-skills.zip"
                    else:
                        require(set(body) == {"package", "review"}, "Review the installed package first.", 409)
                        data, row = await asyncio.to_thread(portable, registry, session, body)
                        receipts, filename = [(body, row)], row["skillId"] + ".skill"
                    active()
                    with _LOCK:
                        for item, row in receipts:
                            latest, _ = selected_package(registry, owner, item["package"])
                            require(latest == row, "Package changed. Review the current version.", 409)
                    return Response(data, media_type="application/zip", headers={
                        "Cache-Control":"private, no-store", "X-Content-Type-Options":"nosniff",
                        "X-Camus-Archive-SHA256": hashlib.sha256(data).hexdigest(),
                        "Content-Disposition":'attachment; filename="' + filename + '"'})
                if operation == "pins":
                    require(body == {}, "Refresh trusted versions.")
                    return [dict(token=key, repo=pin.repo, commit=pin.commit, identity=pin.ids)
                            for key, pin in approved_pins(policy, session).items()]
                if operation == "search":
                    results = await asyncio.wait_for(discover(body, getattr(library, "import_transport", None)), timeout=15)
                    active()
                    return results
                if operation == "preview":
                    source = expected = update = identity_hint = pin_token = None
                    if set(body) == {"pin"}:
                        pin_token = body["pin"]
                        expected = trusted(pin_token)
                        source = parse_skill_source("https://github.com/" + expected.repo + "/tree/" + expected.commit)
                    elif set(body) == {"update"}:
                        with _LOCK:
                            update, expected, _ = installed(registry, owner, body["update"])
                        require(expected.repo, "Review a local update from Add skill.")
                        source = parse_skill_source("https://github.com/" + expected.repo)
                    elif set(body) in ({"source"}, {"source", "identity"}):
                        source = parse_skill_source(body["source"])
                        if "identity" in body:
                            identity_hint = body["identity"]
                            require(isinstance(identity_hint, str) and re.fullmatch(r"[0-9]{1,20}\.[0-9]{1,20}", identity_hint),
                                    "Choose a search result again.")
                    if source:
                        data, origin = await asyncio.wait_for(
                            remote(source, getattr(library, "import_transport", None), expected, identity_hint), timeout=40)
                    else:
                        data, origin = await asyncio.to_thread(local, body)
                    audit, paths, labels, pack_files = await asyncio.to_thread(candidates, data, origin, source, update)
                    active()
                    if pin_token:
                        require(trusted(pin_token) == origin, "This download does not match the approved version.", 409)
                    while len(tickets) >= 12 or sum(len(t.data) for t in tickets.values()) + len(data) > 48 * 1024**2:
                        tickets.pop(next(iter(tickets)))
                    token = secrets.token_urlsafe(24)
                    tickets[token] = Ticket(session, time.monotonic() + 600, origin, data, audit, paths, update,
                                            pin_token, secrets.token_hex(32), tuple(labels), "tar" in body,
                                            pack_files=pack_files)
                    return preview_fields(token, tickets[token], registry)
                with _LOCK, policy_lock:
                    if operation == "installed":
                        row, _, info = installed(registry, owner, body)
                        info["exportReview"] = export_review(session, row)
                        local_entry = getattr(app.state, "local_trial_entry", None)
                        if local_entry and config.local_workspace and owner == config.local_subject:
                            entry = local_entry(row)
                            if entry:
                                info["localTrial"] = {"entry": entry, "enabled": row["enabled"]}
                                info["compatibility"] = "Local trial only · Confirm each run"
                                info["warnings"] = [s for s in info["warnings"] if "inactive" not in s]
                                info["limitations"] = ["Isolated text processing only. No Chat or Classroom execution."]
                        return info
                    fields = {"token", "selected"}
                    compare = operation == "details" and "against" in body
                    if compare:
                        fields.update(("against", "review"))
                    if operation == "install":
                        fields.update(("licenses", "review", "confirmed"))
                        if "continueCollection" in body:
                            require(body["continueCollection"] is True, "Choose another skill from this collection.")
                            fields.add("continueCollection")
                    require(set(body) == fields and isinstance(body["token"], str), "Review the package again.")
                    token = body["token"]
                    ticket = tickets.get(token)
                    require(ticket and ticket.session == session, "Preview expired. Choose the source again.", 409)
                    if ticket.pin_token:
                        require(trusted(ticket.pin_token) == ticket.origin, "Review the trusted version again.", 409)
                    info = details(registry, owner, ticket, token, body["selected"], body if compare else None)
                    if operation == "details":
                        return info
                    require(info["review"] == body["review"] and not info["blocked"],
                            "Package changed or unavailable. Review it again.", 409)
                    licenses = body["licenses"]
                    require(body["confirmed"] is True and isinstance(licenses, list) and licenses
                            and all(isinstance(item, str) and item in _PERMISSIVE_LICENSES for item in licenses)
                            and len(set(licenses)) == len(licenses) and set(info["required"]) <= set(licenses),
                            "Confirm the origin and all applicable licenses.")
                    remaining = ()
                    if body.get("continueCollection"):
                        parents = collection_roots(ticket.audit)
                        remaining = tuple(p for p in ticket.paths if p != info["selected"] and p not in parents)
                        require(remaining and ticket.update is None, "No other skill is available in this review.")
                    name = info["name"]
                    review = ReviewedImport(ticket.audit.sha256, info["selected"], name, name,
                        tuple(sorted(licenses)), tuple(row["path"] for row in info["notices"]),
                        ticket.origin.reviewer(owner), ticket.origin.decision(), approved=True)
                    active()
                    require(token in tickets, "Review expired. Preview this package again.", 409)
                    if info["staged"]:
                        row = registry.detail(owner, name)
                        registry.stage_update(owner, name, ticket.data, review, expected_revision=row["revision"],
                                              installation_id=row["installationId"])
                    else:
                        registry.install(owner, ticket.data, review)
                    tickets.pop(token)
                    result = dict(name=name, staged=info["staged"])
                    if remaining:
                        # Keep the original deadline, owner, source and approval checks.
                        # Consume the current token even when the archive is reused.
                        next_token = secrets.token_urlsafe(24)
                        tickets[next_token] = replace(ticket, paths=remaining, continued=True)
                        result["remaining"] = preview_fields(next_token, tickets[next_token], registry)
                    return result
        except (httpx.HTTPError, TimeoutError):
            raise HTTPException(502, "Could not reach GitHub. Try again or review a local ZIP.") from None
        except (AlreadyInstalled, RegistryConflict):
            raise HTTPException(409, "The installation changed. Review the current version again.") from None
        except (OSError, SkillNotFound):
            raise HTTPException(409, "Check available storage and refresh Skills.") from None
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, zipfile.BadZipFile):
            raise HTTPException(400, "Review failed. Check the source, paths, name and UTF-8 files.") from None
