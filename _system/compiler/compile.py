"""Builds _system/database.json from the grimoire's markdown pages.

    python _system/compiler/compile.py            build and write database.json
    python _system/compiler/compile.py --check    run every check, write nothing
    python _system/compiler/compile.py --links    also list the names that have no page yet,
                                                  and texts missing from Referenced in

Warnings never stop a build. Errors do: the existing database.json is left untouched.
"""
import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True  # keep __pycache__ folders out of the repo
sys.path.insert(0, str(Path(__file__).resolve().parent))

from check import Schemas  # noqa: E402
from extract import Extractor  # noqa: E402
from links import invoked_on_both_sides, link, unlisted_mentions  # noqa: E402
from page import Page  # noqa: E402
from readme import read_collections, read_groups, read_readme, subcategories  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / "_system" / "database.json"
DATABASE_VERSION = 6  # 2: prose in body, image paths from the repo root; 3: README groups; 4: collections;
#                      5: variants in README groups; 6: whole READMEs


def page_files(folder, schemas):
    """The entry pages of a category: its .md files, minus helpers and READMEs."""
    base = ROOT / folder
    for path in sorted(base.rglob("*.md")):
        relative = path.relative_to(ROOT)
        parts = relative.parts
        if path.name == "README.md" or any(part.startswith(("_", ".")) for part in parts):
            continue
        owner = max((other for other in schemas.categories
                     if relative.as_posix().startswith(other + "/")), key=len)
        if owner == folder:
            yield path


def entry_id(path):
    parts = [part for part in path.relative_to(ROOT).with_suffix("").parts if part != "pages"]
    return "/".join(parts)


def build():
    schemas = Schemas(ROOT)
    entries, linkables, prose_links, anchors = {}, {}, {}, {}
    warnings, errors = [], []

    for folder, schema in schemas.categories.items():
        properties = schemas.properties(folder)
        for path in page_files(folder, schemas):
            relative = path.relative_to(ROOT).as_posix()
            identity = {"id": entry_id(path), "path": relative, "folder": folder}
            if identity["id"] in entries:
                errors.append(f"{relative}: its id '{identity['id']}' is already used by "
                              f"{entries[identity['id']][1]['path']}")
                continue
            try:  # utf-8-sig also reads a file an editor saved with a byte-order mark
                extractor = Extractor(Page(path.read_text(encoding="utf-8-sig")), properties,
                                      identity, schema.get("x-prose-sections", []), ROOT)
                entry = extractor.entry()
            except Exception as problem:  # name the page instead of stopping with a traceback
                errors.append(f"{relative}: could not be read "
                              f"({type(problem).__name__}: {problem})")
                continue
            entries[identity["id"]] = (folder, entry)
            linkables[identity["id"]] = extractor.links
            if extractor.body:
                prose_links[identity["id"]] = extractor.body.links
                anchors[identity["id"]] = extractor.body.anchors()
            warnings.extend(f"{relative}: {message}" for message in extractor.warnings)

    report = link(entries, linkables)
    warnings.extend(invoked_on_both_sides(entries))
    report["unlisted"] = unlisted_mentions(entries)
    for source, field, name, candidates in report["ambiguous"]:
        warnings.append(f"{entries[source][1]['path']}: '{name}' in {field} could be "
                        f"{' or '.join(candidates)}; left unlinked")

    for source, found in prose_links.items():  # links written in the prose
        for target, fragment in found:
            where = entries[source][1]["path"]
            if target not in entries:
                warnings.append(f"{where}: a link points at '{target}', which is not an entry")
            elif fragment and target in anchors and fragment not in anchors[target]:
                warnings.append(f"{where}: a link points at '#{fragment}' on {target}, "
                                "which has no such heading")

    data = {}  # files that are already data (the natal chart), copied in as they are
    for folder in schemas.categories:
        for path in sorted((ROOT / folder).glob("*.json")):
            if not path.name.startswith("_"):
                data[f"{folder}/{path.stem}"] = (folder, json.loads(path.read_text(encoding="utf-8")))

    for identifier, (folder, entry) in sorted({**entries, **data}.items()):
        where = entry.get("path", identifier + ".json") if identifier in entries else identifier + ".json"
        errors.extend(f"{where}: {message}" for message in schemas.problems(entry, folder))

    # Categories whose schema asks for them get their README's groups, in the README's order.
    groups = {}
    for folder, schema in sorted(schemas.categories.items()):
        if not schema.get("x-readme-groups"):
            continue
        readme = ROOT / folder / "README.md"
        if not readme.is_file():
            errors.append(f"{folder}/_schema.json: asks for README groups, but {folder}/README.md is missing")
            continue
        pages = {entry["path"]: identifier for identifier, (owner, entry) in entries.items() if owner == folder}
        groups[folder], problems = read_groups(folder, readme.read_text(encoding="utf-8-sig"), pages)
        warnings.extend(f"{folder}/README.md: {problem}" for problem in problems)
        grouped = {identifier for group in groups[folder] for identifier in group["entries"]}
        for path, identifier in sorted(pages.items()):
            if identifier not in grouped:
                warnings.append(f"{path}: not in any group in {folder}/README.md")

    # Categories whose schema asks for them get their collections and standalone pages, in order.
    collections = {}
    for folder, schema in sorted(schemas.categories.items()):
        if not schema.get("x-collections"):
            continue
        pages = {entry["path"]: identifier for identifier, (owner, entry) in entries.items() if owner == folder}
        collections[folder], problems = read_collections(folder, ROOT, pages)
        warnings.extend(problems)

    # Categories whose schema asks for it get their whole README, and so does a folder with no
    # schema that holds one of them (divination/ for tarot/ and numerology/), listing its
    # subcategories in place of pages. A README comes in only once its folder holds a page, so
    # an empty grimoire's database carries no README text (a new grimoire's starter READMEs are
    # instructions for writing it, not part of it).
    readmes = {}
    parents = set()
    for folder, schema in sorted(schemas.categories.items()):
        if not schema.get("x-readme"):
            continue
        pages = {entry["path"]: identifier for identifier, (owner, entry) in entries.items() if owner == folder}
        if not pages:
            continue
        readmes[folder], problems = read_readme(folder, ROOT, pages, schemas.categories,
                                               headings=bool(schema.get("x-readme-headings")))
        warnings.extend(f"{folder}/README.md: {problem}" for problem in problems)
        parent = os.path.dirname(folder)
        if parent and parent not in schemas.categories:
            parents.add(parent)
    for parent in sorted(parents):
        children = subcategories(parent, schemas.categories)
        readmes[parent], problems = read_readme(parent, ROOT, children, schemas.categories, key="category")
        warnings.extend(f"{parent}/README.md: {problem}" for problem in problems)

    database = {"database_version": DATABASE_VERSION, "generated_at": None, "groups": groups,
                "collections": collections, "readmes": dict(sorted(readmes.items()))}
    for folder in sorted(schemas.categories):
        slot = database
        for part in folder.split("/"):
            slot = slot.setdefault(part, {})
    for identifier, (folder, entry) in sorted({**entries, **data}.items()):
        slot = database
        for part in folder.split("/"):
            slot = slot[part]
        slot[identifier[len(folder) + 1:]] = entry

    counts = {folder: sum(1 for f, _ in entries.values() if f == folder) + sum(1 for f, _ in data.values() if f == folder)
              for folder in sorted(schemas.categories)}
    return database, counts, report, warnings, errors


def empty_database(categories):
    """The database a grimoire with no pages compiles to, worked out from its schemas alone:
    an empty folder for every category, an empty list of groups for each category that asks
    for README groups, empty collections for each that asks for collections, and no READMEs.
    A new grimoire's database.json must be exactly this (the Sync template action checks it)."""
    database = {"database_version": DATABASE_VERSION, "generated_at": None,
                "groups": {folder: [] for folder, schema in sorted(categories.items())
                           if schema.get("x-readme-groups")},
                "collections": {folder: {"collections": [], "standalone": []}
                                for folder, schema in sorted(categories.items()) if schema.get("x-collections")},
                "readmes": {}}
    for folder in sorted(categories):
        slot = database
        for part in folder.split("/"):
            slot = slot.setdefault(part, {})
    return database


def write(database):
    """Write database.json through a temporary file; skip if only the time would change."""
    if DATABASE.exists():
        try:
            old = json.loads(DATABASE.read_text(encoding="utf-8"))
            if {**old, "generated_at": None} == database:
                return False
        except ValueError:
            pass
    database = {**database, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    text = json.dumps(database, ensure_ascii=False, indent=2) + "\n"
    handle, temporary = tempfile.mkstemp(dir=DATABASE.parent, prefix=".database-", suffix=".json")
    with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
        file.write(text)
    os.replace(temporary, DATABASE)
    return True


def main():
    parser = argparse.ArgumentParser(description="Build database.json from the grimoire's pages.")
    parser.add_argument("--check", action="store_true", help="run every check but write nothing")
    parser.add_argument("--links", action="store_true", help="also list the names that have no page yet and texts missing from Referenced in")
    options = parser.parse_args()

    database, counts, report, warnings, errors = build()

    print("Entries")
    for folder, count in counts.items():
        print(f"  {folder:<26}{count:>4}")
    print(f"  {'total':<26}{sum(counts.values()):>4}")

    unmatched = sum(len(names) for names in report["unmatched"].values())
    print(f"\nLinks: {report['resolved']} resolved, {unmatched} names with no page yet, "
          f"{len(report['ambiguous'])} ambiguous")
    if options.links:
        for field in sorted(report["unmatched"]):
            print(f"  {field}: " + " · ".join(sorted(report["unmatched"][field])))
    unlisted = report["unlisted"]
    print(f"Texts that name an entity missing from its Referenced in: "
          f"{sum(len(titles) for titles in unlisted.values())}"
          + ("" if options.links or not unlisted else " (--links lists them)"))
    if options.links:
        for entity_id, titles in unlisted.items():
            print(f"  {entity_id}: " + " · ".join(titles))

    if warnings:
        print(f"\nWarnings ({len(warnings)})")
        for message in warnings:
            print(f"  {message}")
    if errors:
        print(f"\nErrors ({len(errors)})")
        for message in errors:
            print(f"  {message}")
        print("\ndatabase.json was not changed. Fix the pages above and run again.")
        return 1
    if options.check:
        print("\nAll checks passed. Nothing written (--check).")
    elif write(database):
        print("\nWrote database.json.")
    else:
        print("\ndatabase.json is already up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
