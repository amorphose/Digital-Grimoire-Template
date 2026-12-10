"""Compiles a whole brand-new grimoire and checks that its database comes out empty.

Run from the top of the repo:

    python -m unittest discover -s _system/compiler/tests

The starter grimoire is built in a temporary folder from this repo's own machinery (the
_system/_defs.json, every _schema.json and _template.md) and the starter READMEs in
starter-readmes/ (copies of the template branch's). A new grimoire has no pages, so its
database must be exactly the empty shape its schemas call for (compile.empty_database), with no
entries, groups, collections or README text, and give no warnings:
the template branch's database.json is made exactly this way by the Sync template action.
"""
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
STARTERS = HERE / "starter-readmes"
sys.path.insert(0, str(HERE.parent))

import compile as compiler  # noqa: E402


def machinery(repo):
    """The files Sync template copies to a new grimoire that the compiler reads: the shared
    definitions and every category's schema and page template."""
    yield repo / "_system" / "_defs.json"
    for path in sorted(repo.rglob("_schema.json")) + sorted(repo.rglob("_template.md")):
        relative = path.relative_to(repo)
        if not any(part.startswith(".") for part in relative.parts):
            yield path


def readme_folders(categories):
    """Every folder whose README the compiler reads: categories whose schema asks for groups,
    collections or the whole README, and a folder with no schema holding one of the last."""
    folders = set()
    for folder, schema in categories.items():
        if schema.get("x-readme-groups") or schema.get("x-collections") or schema.get("x-readme"):
            folders.add(folder)
        parent = folder.rpartition("/")[0]
        if schema.get("x-readme") and parent and parent not in categories:
            folders.add(parent)
    return sorted(folders)


class StarterGrimoire(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        for path in machinery(REPO):
            target = self.root / path.relative_to(REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        categories = compiler.Schemas(self.root).categories
        for folder in readme_folders(categories):
            starter = STARTERS / f"{folder.rpartition('/')[2]}-README.md"
            self.assertTrue(starter.is_file(), f"no starter README for {folder} in starter-readmes/")
            shutil.copyfile(starter, self.root / folder / "README.md")
        self.saved_root = compiler.ROOT
        compiler.ROOT = self.root  # build() reads the grimoire from compile.ROOT

    def tearDown(self):
        compiler.ROOT = self.saved_root
        self.folder.cleanup()

    def build(self):
        with redirect_stdout(io.StringIO()):
            return compiler.build()

    def test_starter_grimoire_gives_an_empty_database_and_no_warnings(self):
        database, counts, report, warnings, errors = self.build()
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(sum(counts.values()), 0)
        self.assertEqual(database, compiler.empty_database(compiler.Schemas(self.root).categories))
        self.assertEqual(database["readmes"], {})

    def test_the_empty_database_has_every_category_and_nothing_else(self):
        """empty_database() is what the Sync template action holds the template's database to,
        so it must name every category, and give each part only its empty shape."""
        categories = compiler.Schemas(self.root).categories
        empty = compiler.empty_database(categories)
        for folder in categories:
            slot = empty
            for part in folder.split("/"):
                self.assertIn(part, slot, f"{folder} is missing")
                slot = slot[part]
            if not any(other.startswith(folder + "/") for other in categories):
                self.assertEqual(slot, {}, f"{folder} is not empty")
        self.assertTrue(all(groups == [] for groups in empty["groups"].values()))
        self.assertTrue(all(found == {"collections": [], "standalone": []}
                            for found in empty["collections"].values()))
        self.assertEqual(empty["readmes"], {})

    def test_a_first_page_brings_in_its_readme_and_its_parents(self):
        """A system's README (and its parent's) comes in with its first page; a system with no
        pages yet stays out."""
        categories = compiler.Schemas(self.root).categories
        wholes = [folder for folder, schema in categories.items() if schema.get("x-readme")]
        if not wholes:
            self.skipTest("no category asks for its whole README")
        first = wholes[0]
        pages = self.root / first / "pages"
        pages.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.root / first / "_template.md", pages / "first-page.md")
        database, *_ = self.build()
        expected = {first}
        parent = first.rpartition("/")[0]
        if parent and parent not in categories:
            expected.add(parent)
        self.assertEqual(set(database["readmes"]), expected)


if __name__ == "__main__":
    unittest.main()
