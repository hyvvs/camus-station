"""Build-only overlay for exact pinned stock identity templates.

No runtime hook or response filter. Inputs must match the reviewed manifest;
custom personas, configuration, transcripts and files are never traversed.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def prepare(source, manifest, brand):
    source = Path(source).resolve()
    name = brand["name"]
    if not name or any(c in name for c in "\r\n\"'{}"):
        raise ValueError("Brand is not a single safe identity label")
    homepage = brand.get("homepage", "")
    if homepage and (not homepage.startswith("https://") or not urlsplit(homepage).hostname or any(ord(c) < 33 or ord(c) > 126 or c in "\"'{}\\" for c in homepage) or "@" in homepage):
        raise ValueError("Brand homepage is not a safe HTTPS attribution URL")
    terminal_mark = brand.get("terminalMark", "")
    if any(c not in " _/\n" for c in terminal_mark) or len(terminal_mark) > 160:
        raise ValueError("Brand terminal mark is not bounded plain ASCII art")
    if manifest.get("schema") != 1:
        raise ValueError("Unknown stock identity manifest")
    prepared = {}
    for row in manifest["files"]:
        relative = Path(row["file"])
        origin = (source / relative).resolve()
        if relative.is_absolute() or not origin.is_relative_to(source) or relative.parts[0] != "deeptutor":
            raise ValueError("Identity input escapes the pinned package")
        if relative.as_posix() in prepared:
            raise ValueError("Duplicate identity input")
        text = origin.read_text(encoding="utf-8")
        if digest(text) != row["sha256"]:
            raise ValueError("Unreviewed native identity source: " + row["file"])
        for edit in row["edits"]:
            if text.count(edit["before"]) != edit["count"] or edit["count"] < 1:
                raise ValueError("Stock identity expression changed: " + row["file"])
            if "{brand_homepage}" in edit["after"] and not homepage:
                raise ValueError("Brand homepage is required for stock app attribution")
            if "{brand_terminal_mark}" in edit["after"] and not terminal_mark:
                raise ValueError("Brand terminal mark is required for stock CLI presentation")
            # Replace only the manifest's canonical-name slots. Native format
            # fields (user_label, tool variables, etc.) retain their bytes.
            text = text.replace(edit["before"], edit["after"].replace("{brand_homepage}", homepage).replace("{brand_terminal_mark}", terminal_mark).replace("{brand}", name))
        if relative.suffix == ".py":
            ast.parse(text, filename=row["file"])
        prepared[relative.as_posix()] = text
    return prepared


def overlay(source, destination, manifest, brand):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination == source or source.is_relative_to(destination) or destination.is_relative_to(source):
        raise ValueError("Use a separate fresh build overlay, never the source tree")
    prepared = prepare(source, manifest, brand)
    destination.mkdir(parents=True, exist_ok=False)
    for relative, text in prepared.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    return {"schema": 1, "name": brand["name"], "stockFiles": len(prepared),
            "sourceHashes": {r["file"]: r["sha256"] for r in manifest["files"]},
            "overlayHashes": {p: digest(s) for p, s in prepared.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--brand", required=True)
    args = parser.parse_args()
    receipt = overlay(args.source, args.out,
        json.loads(Path(args.manifest).read_text(encoding="utf-8")),
        json.loads(Path(args.brand).read_text(encoding="utf-8")))
    Path(args.out, "native-identity-receipt.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print("Prepared " + str(receipt["stockFiles"]) + " reviewed stock identity files")


if __name__ == "__main__":
    main()
