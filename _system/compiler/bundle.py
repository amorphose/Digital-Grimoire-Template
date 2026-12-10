"""Makes a .grim file: the bundle the decoder opens.

    python _system/compiler/bundle.py                 make the bundle in _system/
    python _system/compiler/bundle.py --out PATH      save it in another folder, or as another file

It is named after the title in _system/settings.json ("Digital Grimoire" gives
digital-grimoire.grim), so a new bundle replaces the last one.

A .grim file is a plain ZIP holding:

    manifest.json     what the bundle is (title, owner, theme, id, when it was made)
    database.json     the database, rebuilt first if any page has changed
    <image paths>     every image the database points to, at the same path it gives

Nothing else goes in: no pages, no READMEs, no images the database does not use.
Errors in the pages stop it, as they stop a build, and no bundle is written.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True  # keep __pycache__ folders out of the repo
sys.path.insert(0, str(Path(__file__).resolve().parent))

import compile as compiler  # noqa: E402

ROOT = compiler.ROOT
SETTINGS = ROOT / "_system" / "settings.json"
RECORD = ROOT / "_system" / "version.json"  # what the last bundle held
BUNDLE_VERSION = 1  # goes up whenever the bundle's layout or manifest changes
SUFFIX = ".grim"


def settings():
    """The grimoire's title, owner and theme. The owner is the repo's GitHub username unless
    the file names one. The id is made on the first run and then kept."""
    values = json.loads(SETTINGS.read_text(encoding="utf-8"))
    if not values.get("id"):
        values["id"] = str(uuid.uuid4())
        with open(SETTINGS, "w", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(values, ensure_ascii=False, indent=2) + "\n")
        print(f"Gave the grimoire its id ({values['id']}) in {SETTINGS.relative_to(ROOT).as_posix()}. "
              "Commit that file once, so every bundle keeps the same id.")
    if not values.get("ownerName"):
        values["ownerName"] = github_owner()
    return values


def github_owner():
    """The GitHub username that owns the repo: from GitHub itself in an action, else from git."""
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER")
    if not owner:
        address = (git("remote", "get-url", "origin") or "").strip()
        # https://github.com/owner/repo(.git) or git@github.com:owner/repo(.git)
        match = re.search(r"github\.com[/:]([^/]+)/[^/]+?(?:\.git)?/?$", address)
        owner = match.group(1) if match else ""
    if not owner:
        sys.exit("Could not tell whose grimoire this is: the repo has no GitHub address. "
                 f'Add "ownerName" to {SETTINGS.relative_to(ROOT).as_posix()} and run again.')
    return owner


def git(*arguments):
    """Run git in the repo and return what it printed, or None if git is not there to ask."""
    try:
        return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def fingerprints(database, categories):
    """A short fingerprint of each entry: its data plus the bytes of every image it uses.

    Any change that would reach the bundle changes the fingerprint: an edited page, a
    swapped image, or a compiler change that alters what the database holds.
    """
    found = {}
    for folder in categories:
        slot = database
        for part in folder.split("/"):
            slot = slot.get(part, {})
        for name, entry in slot.items():
            if f"{folder}/{name}" in categories:  # a category inside this one, not an entry
                continue
            digest = hashlib.sha256(json.dumps(entry, ensure_ascii=False, sort_keys=True).encode("utf-8"))
            for path in sorted(image_paths(entry)):
                digest.update((ROOT / path).read_bytes())
            found[f"{folder}/{name}"] = digest.hexdigest()[:16]
    return dict(sorted(found.items()))


def groups_fingerprint(database):
    """A short fingerprint of what the database takes from READMEs (groups, collections, whole
    READMEs and their order, and the bytes of their images), so regrouping or reordering a
    README, editing a collection's header or a README's text, or swapping an image counts."""
    readmes = {"groups": database.get("groups", {}), "collections": database.get("collections", {})}
    if database.get("readmes"):  # added only when there are some, so older fingerprints still match
        readmes["readmes"] = database["readmes"]
    digest = hashlib.sha256(json.dumps(readmes, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    pictured = image_paths(readmes["collections"]) | image_paths(readmes.get("readmes", {}))
    for path in sorted(pictured):  # a recolored cover counts too
        if (ROOT / path).is_file():
            digest.update((ROOT / path).read_bytes())
    return digest.hexdigest()[:16]


def version(current, chosen, groups):
    """This bundle's version, from what changed since the last bundle was made.

    A page added or deleted raises the first number and sets the second back to 0
    (1.3 becomes 2.0). Pages only edited, a README's groups, collections or their order changed, or a changed
    setting (title, owner, theme), raise the second (2.0 becomes 2.1). Nothing changed keeps the same number. The
    first bundle is 1.0, and so is the first bundle under a new id, because a new id
    means a different grimoire, not a newer copy of the old one.
    """
    try:
        last = json.loads(RECORD.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return "1.0", "the first bundle"
    if last.get("settings", {}).get("id") != chosen["id"]:
        return "1.0", "the first bundle of a grimoire with a new id"
    major, minor = (int(part) for part in last["version"].split("."))
    before = last["entries"]
    added, deleted = current.keys() - before.keys(), before.keys() - current.keys()
    edited = [name for name in current.keys() & before.keys() if current[name] != before[name]]
    if added or deleted:
        return f"{major + 1}.0", f"{len(added)} added, {len(deleted)} deleted, {len(edited)} edited"
    changed = sorted(key for key in chosen if chosen[key] != last.get("settings", {}).get(key))
    regrouped = last.get("groups") != groups
    if edited or changed or regrouped:
        said = [f"{len(edited)} edited"] if edited else []
        said += ["README groups, collections or whole READMEs changed"] if regrouped else []
        said += [f"{key} changed" for key in changed]
        return f"{major}.{minor + 1}", ", ".join(said)
    return last["version"], "nothing changed since the last bundle"


def remember(number, current, chosen, groups, created):
    """Save this bundle's version, settings and fingerprints, so the next bundle can compare."""
    record = {"version": number, "made": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "settings": chosen, "groups": groups, "entries": current}
    try:
        old = json.loads(RECORD.read_text(encoding="utf-8"))
        if old["version"] == number and old.get("settings") == chosen \
                and old.get("groups") == groups and old["entries"] == current:
            return False  # same bundle as last time: leave the record alone
    except FileNotFoundError:
        pass
    with open(RECORD, "w", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return True


def file_name(title):
    """The title as a file name: "Digital Grimoire" gives digital-grimoire.grim."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return (slug or "grimoire") + SUFFIX


def image_paths(value):
    """Every image path in the database: header images, galleries and image blocks in the prose."""
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "src" and isinstance(item, str):
                found.add(item)
            else:
                found |= image_paths(item)
    elif isinstance(value, list):
        for item in value:
            found |= image_paths(item)
    return found


def make(out, values, created):
    """Rebuild the database if needed, then write the bundle. Returns 0 on success."""
    database, counts, _, warnings, errors = compiler.build()
    if errors:
        print(f"Errors ({len(errors)})")
        for message in errors:
            print(f"  {message}")
        print("\nNo bundle was made. Fix the pages above and run again.")
        return 1
    if warnings:
        print(f"Warnings ({len(warnings)}): run compile.py --check to see them. "
              "The bundle is still made.\n")

    if compiler.write(database):
        print("database.json was behind the pages, so it was rebuilt first.")
    else:
        print("database.json is up to date with the pages.")
    text = compiler.DATABASE.read_text(encoding="utf-8")

    images = sorted(image_paths(json.loads(text)))
    problems = []
    for path in images:
        file = (ROOT / path).resolve()
        if Path(path).is_absolute() or ROOT.resolve() not in file.parents:
            problems.append(f"{path}: not a path inside the repo")
        elif not file.is_file():
            problems.append(f"{path}: the image file is missing")
    if problems:
        print(f"\nErrors ({len(problems)})")
        for message in problems:
            print(f"  {message}")
        print("\nNo bundle was made. Every image the database names has to exist.")
        return 1

    current = fingerprints(json.loads(text), set(compiler.Schemas(ROOT).categories))
    chosen = {key: values[key] for key in ("id", "title", "ownerName", "defaultTheme")}
    groups = groups_fingerprint(json.loads(text))
    number, changes = version(current, chosen, groups)
    manifest = {
        "schemaVersion": BUNDLE_VERSION,
        "id": values["id"],
        "title": values["title"],
        "ownerName": values["ownerName"],
        "version": number,
        "defaultTheme": values["defaultTheme"],
        "createdAt": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "database": {"file": "database.json", "format": "json",
                     "version": database["database_version"]},
        "entries": sum(counts.values()),
        "images": len(images),
    }

    # Written to a temporary file first, so a failed run never leaves half a bundle behind.
    out.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=out.parent, prefix=".bundle-", suffix=SUFFIX)
    os.close(handle)
    try:
        with zipfile.ZipFile(temporary, "w") as bundle:
            # The manifest goes first, so a decoder can read it without unpacking the rest.
            bundle.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                            compress_type=zipfile.ZIP_DEFLATED)
            bundle.writestr("database.json", text, compress_type=zipfile.ZIP_DEFLATED)
            for path in images:  # images are already compressed; storing them is faster
                bundle.write(ROOT / path, path, compress_type=zipfile.ZIP_STORED)
        os.replace(temporary, out)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)

    size = out.stat().st_size / 1_000_000
    if remember(number, current, chosen, groups, created):
        print(f"\nRecorded version {number} in {RECORD.relative_to(ROOT).as_posix()} ({changes}). "
              "Commit that file, so the next bundle counts on from here.")
    else:
        print(f"\nVersion {number} again: {changes}.")
    print(f"Made {out.name}, version {number}: {manifest['entries']} entries, {len(images)} images, {size:.1f} MB.")
    print(f"Saved at {out}")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Make a .grim bundle for the decoder.")
    parser.add_argument("--out", type=Path,
                        help="where to save it: a folder, or a full file path "
                             "(default: _system/, named after the title)")
    options = parser.parse_args()

    values = settings()
    created = datetime.now(timezone.utc)
    out = options.out or ROOT / "_system"
    if out.is_dir():
        out = out / file_name(values["title"])
    elif out.suffix != SUFFIX:
        out = out.with_name(out.name + SUFFIX)
    return make(out.resolve(), values, created)


if __name__ == "__main__":
    sys.exit(main())
