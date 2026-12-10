"""Tests for readme.py: how the compiler reads a category's README (groups, collections and
whole READMEs).

Run from the top of the repo:

    python -m unittest discover -s _system/compiler/tests

starter-readmes/ holds copies of the READMEs a brand-new grimoire starts with: Alchemy and Texts
(the template branch at 26fd972), Divination, Tarot and Numerology (the branch on 2026-11-27),
Rituals (91eea51), Entities and Spells (f7971ca), and Astrology with its Signs, Planets,
Houses, Fixed Stars and Observations (the branch on 2026-12-04). test_starter.py compiles them all
together.
They list no pages, but most keep a hidden example of their index inside an HTML comment, which
must not be read as real pages, groups, collections or index items.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from readme import read_collections, read_groups, read_readme, subcategories  # noqa: E402

STARTERS = HERE / "starter-readmes"


def starter(name):
    return (STARTERS / f"{name}-README.md").read_text(encoding="utf-8")


def group_table(*rows):
    """A README index table, like Alchemy's, from (cells) rows."""
    lines = ["<table>"]
    for cells in rows:
        lines.append("  <tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    lines.append("</table>")
    return "\n".join(lines)


class StarterReadmes(unittest.TestCase):
    """The untouched starter READMEs give an empty database and no warnings."""

    def test_alchemy_starter_has_no_groups_or_warnings(self):
        groups, problems = read_groups("alchemy", starter("alchemy"), {})
        self.assertEqual(groups, [])
        self.assertEqual(problems, [])

    def test_texts_starter_has_no_collections_or_warnings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "texts").mkdir()
            (root / "texts" / "README.md").write_text(starter("texts"), encoding="utf-8")
            found, problems = read_collections("texts", root, {})
        self.assertEqual(found, {"collections": [], "standalone": []})
        self.assertEqual(problems, [])


class Groups(unittest.TestCase):
    PAGES = {"alchemy/pages/kykeon.md": "alchemy/kykeon", "alchemy/pages/vinegar.md": "alchemy/vinegar"}

    def read(self, text):
        return read_groups("alchemy", text, self.PAGES)

    def test_visible_links_are_grouped(self):
        text = "### Potions\n\n" + group_table(['<a href="pages/kykeon.md">Kykeon</a>'])
        self.assertEqual(self.read(text), ([{"name": "Potions", "entries": ["alchemy/kykeon"]}], []))

    def test_dot_slash_links_are_grouped(self):
        text = "### Potions\n\n[Kykeon](./pages/kykeon.md) · <a href=\"./pages/vinegar.md\">Vinegar</a>"
        groups, problems = self.read(text)
        self.assertEqual(groups, [{"name": "Potions", "entries": ["alchemy/kykeon", "alchemy/vinegar"]}])
        self.assertEqual(problems, [])

    def test_parent_relative_links_are_grouped(self):
        text = "### Potions\n\n[Kykeon](../alchemy/pages/kykeon.md) [Vinegar](pages/../pages/vinegar.md)"
        groups, problems = self.read(text)
        self.assertEqual(groups, [{"name": "Potions", "entries": ["alchemy/kykeon", "alchemy/vinegar"]}])
        self.assertEqual(problems, [])

    def test_commented_groups_and_links_are_ignored(self):
        text = ("### Potions\n\n[Kykeon](pages/kykeon.md)\n\n<!-- for example:\n"
                "### Waters\n\n[Vinegar](pages/vinegar.md) [Name](pages/name.md)\n-->\n")
        self.assertEqual(self.read(text), ([{"name": "Potions", "entries": ["alchemy/kykeon"]}], []))

    def test_comment_on_one_line_is_ignored(self):
        text = "### Potions\n\n[Kykeon](pages/kykeon.md) <!-- [Name](pages/name.md) --> [Vinegar](pages/vinegar.md)"
        groups, problems = self.read(text)
        self.assertEqual(groups, [{"name": "Potions", "entries": ["alchemy/kykeon", "alchemy/vinegar"]}])
        self.assertEqual(problems, [])

    def test_unclosed_comment_hides_the_rest(self):
        text = "### Potions\n\n[Kykeon](pages/kykeon.md)\n\n<!-- unfinished\n\n### Waters\n\n[Name](pages/name.md)\n"
        self.assertEqual(self.read(text), ([{"name": "Potions", "entries": ["alchemy/kykeon"]}], []))

    def test_helper_links_are_ignored(self):
        text = ("### Potions\n\nCopy [`_template.md`](_template.md) or [this](./_template.md); "
                "see [the draft](pages/_draft.md). [Kykeon](pages/kykeon.md)")
        self.assertEqual(self.read(text), ([{"name": "Potions", "entries": ["alchemy/kykeon"]}], []))

    def test_broken_visible_links_still_warn(self):
        text = "### Potions\n\n[Kykeon](pages/kykeon.md) [Lost](pages/lost.md) [Gone](./pages/gone.md)"
        groups, problems = self.read(text)
        self.assertEqual(groups, [{"name": "Potions", "entries": ["alchemy/kykeon"]}])
        self.assertEqual(problems, ["links to pages/lost.md, which is not a page",
                                    "links to ./pages/gone.md, which is not a page"])


class Variants(unittest.TestCase):
    """Pages linked in a row's <sub> small print, after the row's own page (Rituals' epithet hymns)."""
    PAGES = {f"rituals/pages/{name}.md": f"rituals/{name}" for name in
             ("hymn-to-zeus", "hymn-to-zeus-astrapios", "hymn-to-zeus-keraunios", "hymn-to-eros",
              "hymn-to-hermes", "hymn-to-chthonic-hermes", "hermes-chytroi")}

    def read(self, text):
        return read_groups("rituals", text, self.PAGES)

    def test_sub_links_are_variants_of_the_row_page(self):
        text = group_table(
            ['<b>Hymns</b>'],
            ['<b><a href="pages/hymn-to-zeus.md">Hymn to Zeus</a></b><br><sub><a href="pages/hymn-to-zeus-astrapios.md">'
             'Astrapios</a> · <a href="pages/hymn-to-zeus-keraunios.md">Keraunios</a></sub>', 'Zeus'],
            ['<b><a href="pages/hymn-to-eros.md">Hymn to Eros</a></b>', 'Eros'],
            ['<b><a href="pages/hymn-to-hermes.md">Hymn to Hermes</a></b><br><sub>'
             '<a href="pages/hymn-to-chthonic-hermes.md">Chthonic</a></sub>', 'Hermes'],
        ).replace("<td><b>Hymns</b></td>", '<td colspan="3" align="center"><b>Hymns</b></td>')
        groups, problems = self.read(text)
        self.assertEqual(problems, [])
        self.assertEqual(groups, [{
            "name": "Hymns",
            "entries": ["rituals/hymn-to-zeus", "rituals/hymn-to-zeus-astrapios", "rituals/hymn-to-zeus-keraunios",
                        "rituals/hymn-to-eros", "rituals/hymn-to-hermes", "rituals/hymn-to-chthonic-hermes"],
            "variants": {"rituals/hymn-to-zeus": ["rituals/hymn-to-zeus-astrapios", "rituals/hymn-to-zeus-keraunios"],
                         "rituals/hymn-to-hermes": ["rituals/hymn-to-chthonic-hermes"]},
        }])

    def test_rows_split_over_lines_keep_their_page(self):
        text = ('<table>\n<tr><td colspan="2"><b>Hymns</b></td></tr>\n<tr>\n'
                '  <td><b><a href="pages/hymn-to-hermes.md">Hymn to Hermes</a></b><br>\n'
                '  <sub><a href="pages/hymn-to-chthonic-hermes.md">Chthonic</a></sub></td>\n'
                '  <td>Hermes</td>\n</tr>\n<tr>\n'
                '  <td><b><a href="pages/hermes-chytroi.md">Chytroi</a></b></td>\n</tr>\n</table>')
        groups, _ = self.read(text)
        self.assertEqual(groups[0]["variants"], {"rituals/hymn-to-hermes": ["rituals/hymn-to-chthonic-hermes"]})
        self.assertEqual(groups[0]["entries"][-1], "rituals/hermes-chytroi")

    def test_sub_link_after_a_closed_row_is_not_a_variant(self):
        text = ('<table>\n<tr><td colspan="2"><b>Hymns</b></td></tr>\n'
                '<tr><td><a href="pages/hymn-to-hermes.md">Hymn to Hermes</a></td></tr>\n'
                '<sub><a href="pages/hymn-to-chthonic-hermes.md">Chthonic</a></sub>\n</table>')
        groups, problems = self.read(text)
        self.assertEqual(problems, [])
        self.assertEqual(groups, [{"name": "Hymns",
                                   "entries": ["rituals/hymn-to-hermes", "rituals/hymn-to-chthonic-hermes"]}])

    def test_sub_link_outside_a_table_is_not_a_variant(self):
        text = "### Hymns\n\n[Hymn to Hermes](pages/hymn-to-hermes.md)<br><sub>[Chthonic](pages/hymn-to-chthonic-hermes.md)</sub>"
        groups, problems = self.read(text)
        self.assertEqual(problems, [])
        self.assertEqual(groups, [{"name": "Hymns",
                                   "entries": ["rituals/hymn-to-hermes", "rituals/hymn-to-chthonic-hermes"]}])

    def test_variant_of_a_page_from_another_group_is_left_unnested(self):
        text = ('<table>\n<tr><td colspan="2"><b>Hymns</b></td></tr>\n'
                '<tr><td><a href="pages/hymn-to-hermes.md">Hymn to Hermes</a></td></tr>\n'
                '<tr><td colspan="2"><b>Offerings</b></td></tr>\n'
                '<tr><td><a href="pages/hymn-to-hermes.md">Hymn to Hermes</a><br>'
                '<sub><a href="pages/hymn-to-chthonic-hermes.md">Chthonic</a></sub></td></tr>\n</table>')
        groups, problems = self.read(text)
        self.assertEqual(problems, ["lists pages/hymn-to-hermes.md in both Hymns and Offerings"])
        self.assertEqual(groups, [{"name": "Hymns", "entries": ["rituals/hymn-to-hermes"]},
                                  {"name": "Offerings", "entries": ["rituals/hymn-to-chthonic-hermes"]}])

    def test_groups_without_sub_links_have_no_variants(self):
        text = "### Hymns\n\n" + group_table(['<a href="pages/hymn-to-eros.md">Eros</a>', '<sub>hymn</sub>'])
        self.assertEqual(self.read(text), ([{"name": "Hymns", "entries": ["rituals/hymn-to-eros"]}], []))


class Collections(unittest.TestCase):
    """A small Texts folder: one collection with one text, and one standalone text."""

    COLLECTION = ("# Orphic Gold Tablets\n\n*Leaves for the dead*\n\n---\n\n### In this grimoire\n\n"
                  "| Text | Note |\n|---|---|\n| [Hipponion](hipponion.md) | The oldest |\n")
    PAGES = {"texts/orphic-gold-tablets/hipponion.md": "texts/orphic-gold-tablets/hipponion",
             "texts/pages/hymn.md": "texts/hymn"}

    def read(self, readme, collection=COLLECTION, cover=True):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            home = root / "texts" / "orphic-gold-tablets"
            (home / "images").mkdir(parents=True)
            (root / "texts" / "pages").mkdir()
            if cover:
                (home / "images" / "cover.png").write_bytes(b"png")
            (home / "README.md").write_text(collection, encoding="utf-8")
            (root / "texts" / "README.md").write_text(readme, encoding="utf-8")
            return read_collections("texts", root, self.PAGES)

    def test_visible_collection_and_cover_are_read(self):
        readme = ('<a href="orphic-gold-tablets/README.md"><img src="orphic-gold-tablets/images/cover.png" '
                  'alt="A tablet"></a>\n\n[Hymn](pages/hymn.md)\n')
        found, problems = self.read(readme)
        self.assertEqual(problems, [])
        [collection] = found["collections"]
        self.assertEqual(collection["id"], "texts/orphic-gold-tablets")
        self.assertEqual(collection["title"], "Orphic Gold Tablets")
        self.assertEqual(collection["image"], {"src": "texts/orphic-gold-tablets/images/cover.png", "alt": "A tablet"})
        self.assertEqual(collection["contents"], [{"name": None, "entries": [
            {"id": "texts/orphic-gold-tablets/hipponion", "note": "The oldest"}]}])
        self.assertEqual(found["standalone"], ["texts/hymn"])

    def test_dot_slash_links_are_read(self):
        readme = ('<a href="./orphic-gold-tablets/README.md"><img src="./orphic-gold-tablets/images/cover.png" '
                  'alt="A tablet"></a>\n\n[Hymn](./pages/hymn.md)\n')
        found, problems = self.read(readme)
        self.assertEqual(problems, [])
        self.assertEqual([c["id"] for c in found["collections"]], ["texts/orphic-gold-tablets"])
        self.assertEqual(found["collections"][0]["image"]["src"], "texts/orphic-gold-tablets/images/cover.png")
        self.assertEqual(found["standalone"], ["texts/hymn"])

    def test_parent_relative_links_are_read(self):
        readme = ('<a href="../texts/orphic-gold-tablets/README.md"><img src="../texts/orphic-gold-tablets/images/cover.png" '
                  'alt="A tablet"></a>\n\n[Hymn](../texts/pages/hymn.md)\n')
        collection = self.COLLECTION.replace("(hipponion.md)", "(../orphic-gold-tablets/hipponion.md)")
        found, problems = self.read(readme, collection=collection)
        self.assertEqual(problems, [])
        [read] = found["collections"]
        self.assertEqual(read["id"], "texts/orphic-gold-tablets")
        self.assertEqual(read["image"]["src"], "texts/orphic-gold-tablets/images/cover.png")
        self.assertEqual(read["contents"][0]["entries"][0]["id"], "texts/orphic-gold-tablets/hipponion")
        self.assertEqual(found["standalone"], ["texts/hymn"])

    def test_commented_collection_and_cover_are_ignored(self):
        readme = ('[Gold tablets](orphic-gold-tablets/README.md) [Hymn](pages/hymn.md)\n\n<!-- for example:\n'
                  '<a href="collection-name/README.md"><img src="collection-name/images/cover.png" alt="x"></a>\n'
                  '<a href="orphic-gold-tablets/README.md"><img src="orphic-gold-tablets/images/old.png" alt="x"></a>\n'
                  '-->\n')
        found, problems = self.read(readme)
        self.assertEqual(problems, [])
        self.assertEqual([c["id"] for c in found["collections"]], ["texts/orphic-gold-tablets"])
        self.assertNotIn("image", found["collections"][0])

    def test_unclosed_comment_hides_the_rest(self):
        readme = ('[Gold tablets](orphic-gold-tablets/README.md) [Hymn](pages/hymn.md)\n\n<!-- unfinished\n'
                  '<a href="collection-name/README.md"><img src="collection-name/images/cover.png" alt="x"></a>\n')
        found, problems = self.read(readme)
        self.assertEqual(problems, [])
        self.assertEqual([c["id"] for c in found["collections"]], ["texts/orphic-gold-tablets"])

    def test_comments_in_a_collection_readme_are_ignored(self):
        collection = self.COLLECTION.replace("*Leaves for the dead*\n", "*Leaves for the dead*\n\nGold leaves.\n\n"
                                             "<!--\nA hidden note to self.\n-->\n")
        found, problems = self.read("[Gold tablets](orphic-gold-tablets/README.md) [Hymn](pages/hymn.md)\n",
                                    collection=collection)
        self.assertEqual(problems, [])
        self.assertEqual(found["collections"][0]["intro"], ["Gold leaves."])

    def test_helper_links_are_ignored(self):
        readme = ("Copy [`_template.md`](_template.md) or [this](./_template.md) for each text.\n\n"
                  "[Gold tablets](orphic-gold-tablets/README.md) [Hymn](pages/hymn.md)\n")
        found, problems = self.read(readme)
        self.assertEqual(problems, [])
        self.assertEqual(found["standalone"], ["texts/hymn"])

    def test_helper_folders_are_not_collections(self):
        readme = ('<a href="_drafts/README.md"><img src="_drafts/images/cover.png" alt="x"></a>\n'
                  '[Drafting notes](./_drafts/README.md)\n\n'
                  '[Gold tablets](orphic-gold-tablets/README.md) [Hymn](pages/hymn.md)\n')
        found, problems = self.read(readme)
        self.assertEqual(problems, [])
        self.assertEqual([c["id"] for c in found["collections"]], ["texts/orphic-gold-tablets"])

    def test_helper_links_in_a_collection_readme_are_ignored(self):
        collection = self.COLLECTION + "| [How to add a text](../_template.md) | copy it |\n"
        found, problems = self.read("[Gold tablets](orphic-gold-tablets/README.md) [Hymn](pages/hymn.md)\n",
                                    collection=collection)
        self.assertEqual(problems, [])
        self.assertEqual(found["collections"][0]["contents"], [{"name": None, "entries": [
            {"id": "texts/orphic-gold-tablets/hipponion", "note": "The oldest"}]}])

    def test_broken_links_in_a_collection_readme_still_warn(self):
        collection = self.COLLECTION + "| [Thurii](thurii.md) | not yet |\n"
        found, problems = self.read("[Gold tablets](orphic-gold-tablets/README.md) [Hymn](pages/hymn.md)\n",
                                    collection=collection)
        self.assertEqual(problems, ["texts/orphic-gold-tablets/README.md: lists thurii.md, which is not a page"])

    def test_broken_visible_links_and_covers_still_warn(self):
        readme = ('<a href="orphic-gold-tablets/README.md"><img src="orphic-gold-tablets/images/cover.png" '
                  'alt="A tablet"></a>\n\n[Hymn](pages/hymn.md) [Lost](pages/lost.md)\n')
        found, problems = self.read(readme, cover=False)
        self.assertEqual(problems, ["texts/README.md: links to pages/lost.md, which is not a page",
                                    "texts/README.md: the cover orphic-gold-tablets/images/cover.png is missing"])


# Whole READMEs ----------------------------------------------------------------------------

REPO = HERE.parents[2]
CATEGORIES = {"divination/tarot": {}, "divination/numerology": {}, "astrology/signs": {}}


class WholeReadmes(unittest.TestCase):
    """read_readme: a README's header, index and every other part, in order."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def read(self, text, pages=("fool", "magician"), home="divination/tarot", images=(), headings=False):
        """Write a README (None: no README) and its pages, then read it."""
        base = self.root / home
        (base / "pages" / "images").mkdir(parents=True, exist_ok=True)
        if text is not None:
            (base / "README.md").write_text(text, encoding="utf-8")
        targets = {}
        for name in pages:
            (base / "pages" / f"{name}.md").write_text(f"# {name}\n", encoding="utf-8")
            targets[f"{home}/pages/{name}.md"] = f"{home}/{name}"
        for name in images:
            (base / "pages" / "images" / name).write_bytes(b"")
        return read_readme(home, self.root, targets, CATEGORIES, headings=headings)

    def entries(self, readme):
        return [item for group in readme["contents"] for item in group["entries"]]

    # --- the index ---

    def test_pipe_table_gives_one_item_per_row_with_each_cell_as_written(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| | | |\n|---|---|---|\n"
            "| **[The Fool](pages/fool.md)** | the start | a leap |\n"
            "| **[The Magician](pages/magician.md)** | the will | *as above* |\n")
        self.assertEqual(problems, [])
        self.assertEqual(readme["index"], "rows")
        self.assertNotIn("columns", readme)
        self.assertEqual(self.entries(readme), [
            {"id": "divination/tarot/fool",
             "text": ["**[The Fool](grimoire:divination/tarot/fool)**", "the start", "a leap"]},
            {"id": "divination/tarot/magician",
             "text": ["**[The Magician](grimoire:divination/tarot/magician)**", "the will", "*as above*"]}])

    def test_column_headings_are_kept_and_empty_cells_line_up_with_them(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| Card | Means | Reversed |\n|---|---|---|\n"
            "| [The Fool](pages/fool.md) | the start | |\n| [The Magician](pages/magician.md) | the will | trickery |\n")
        self.assertEqual(problems, [])
        self.assertEqual(readme["columns"], ["Card", "Means", "Reversed"])
        self.assertEqual(self.entries(readme)[0]["text"],
                         ["[The Fool](grimoire:divination/tarot/fool)", "the start", ""])

    def test_html_header_row_of_th_cells_gives_columns(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n<table>\n<tr><th>Card</th><th>Means</th></tr>\n"
            '<tr><td><a href="pages/fool.md">The Fool</a></td><td>the start</td></tr>\n'
            '<tr><td><a href="pages/magician.md">The Magician</a></td><td>the will</td></tr>\n</table>\n')
        self.assertEqual(problems, [])
        self.assertEqual(readme["columns"], ["Card", "Means"])
        self.assertEqual(readme["index"], "rows")

    def test_picture_grid_gives_one_item_per_cell_and_skips_blank_cells(self):
        cell = ('<td align="center">\n  <b>{n}</b><br>\n  <a href="pages/{p}.md"><img src="pages/images/{p}.jpg" '
                'width="120" alt="{t}, a card"></a><br>\n  <a href="pages/{p}.md">{t}</a>\n</td>')
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n<div align=\"center\">\n\n<table>\n  <tr>\n<td></td>\n"
            + cell.format(n="0", p="fool", t="The Fool") + "\n" + cell.format(n="I", p="magician", t="The Magician")
            + "\n<td></td>\n  </tr>\n</table>\n\n<sub>Images from a deck.</sub>\n\n</div>\n",
            images=("fool.jpg", "magician.jpg"))
        self.assertEqual(problems, [])
        self.assertEqual(readme["index"], "grid")
        self.assertEqual(self.entries(readme), [
            {"id": "divination/tarot/fool",
             "image": {"src": "divination/tarot/pages/images/fool.jpg", "alt": "The Fool, a card"},
             "text": ["**0**", "[The Fool](grimoire:divination/tarot/fool)"]},
            {"id": "divination/tarot/magician",
             "image": {"src": "divination/tarot/pages/images/magician.jpg", "alt": "The Magician, a card"},
             "text": ["**I**", "[The Magician](grimoire:divination/tarot/magician)"]}])
        self.assertEqual(readme["body"][0]["blocks"],
                         [{"type": "contents"}, {"type": "note", "text": "Images from a deck."}])

    def test_a_name_cell_beside_its_picture_cell_is_one_item(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n<table>\n<tr>\n"
            '<td><b><a href="pages/fool.md">The Fool</a></b></td>'
            '<td><a href="pages/fool.md"><img src="pages/images/fool.jpg" alt="Fool"></a></td>\n'
            '<td><b><a href="pages/magician.md">The Magician</a></b></td>'
            '<td><a href="pages/magician.md"><img src="pages/images/magician.jpg" alt="Magician"></a></td>\n'
            "</tr>\n</table>\n", images=("fool.jpg", "magician.jpg"))
        self.assertEqual(problems, [])
        self.assertEqual(readme["index"], "grid")
        self.assertEqual([(item["id"], item["text"], item["image"]["alt"]) for item in self.entries(readme)], [
            ("divination/tarot/fool", ["**[The Fool](grimoire:divination/tarot/fool)**"], "Fool"),
            ("divination/tarot/magician", ["**[The Magician](grimoire:divination/tarot/magician)**"], "Magician")])

    def test_heading_tags_in_a_cell_read_as_bold_lines(self):
        readme, problems = self.read(
            "# Houses\n\n---\n\n### In this grimoire\n\n<table>\n<tr>\n"
            '<td><h1></h1>\n<h1><a href="pages/fool.md">I</a></h1>\n<a href="pages/fool.md">First</a></td>\n'
            '<td><h1></h1>\n<h1><a href="pages/magician.md">II</a></h1>\n<a href="pages/magician.md">Second</a></td>\n'
            "</tr>\n</table>\n")
        self.assertEqual(problems, [])
        self.assertEqual(self.entries(readme)[0]["text"],
                         ["**[I](grimoire:divination/tarot/fool)**", "[First](grimoire:divination/tarot/fool)"])

    def test_bold_full_width_row_starts_a_named_group(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n<table>\n"
            '<tr><td colspan="2" align="center"><b>Beginnings</b></td></tr>\n'
            '<tr><td><a href="pages/fool.md">The Fool</a></td><td>the start</td></tr>\n'
            '<tr><td colspan="2" align="center"><b>Powers</b></td></tr>\n'
            '<tr><td><a href="pages/magician.md">The Magician</a></td><td>the will</td></tr>\n</table>\n')
        self.assertEqual(problems, [])
        self.assertEqual([(group["name"], [item["id"] for item in group["entries"]]) for group in readme["contents"]],
                         [("Beginnings", ["divination/tarot/fool"]), ("Powers", ["divination/tarot/magician"])])

    def test_a_plain_single_cell_row_warns_and_is_not_taken_for_a_group(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n<table>\n"
            "<tr><td>A meaningful standalone note.</td></tr>\n"
            '<tr><td><a href="pages/fool.md">The Fool</a></td><td>the start</td></tr>\n'
            '<tr><td><a href="pages/magician.md">The Magician</a></td><td>the will</td></tr>\n</table>\n')
        self.assertEqual(problems, ["the index row 'A meaningful standalone note.' links no page, so it is not carried"])
        self.assertEqual([group["name"] for group in readme["contents"]], [None])

    def test_a_group_row_with_no_pages_after_it_warns(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | the start |\n| [The Magician](pages/magician.md) | the will |\n"
            "| **Coming later** | |\n")
        self.assertEqual(problems, ["the group 'Coming later' lists no pages, so it is not carried"])

    def test_index_problems_warn_and_nothing_is_dropped_silently(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | the start |\n| [The Fool again](pages/fool.md) | twice |\n"
            "| [The Tower](pages/tower.md) | not written yet |\n| A loose row | with no page |\n")
        self.assertEqual(problems, [
            "lists divination/tarot/fool twice; it stays in the first place",
            "links to pages/tower.md, which is not a page",
            "the index row 'A loose row with no page' links no page, so it is not carried",
            "does not list pages/magician.md; it goes last"])
        self.assertEqual([item["id"] for item in self.entries(readme)],
                         ["divination/tarot/fool", "divination/tarot/magician"])

    def test_no_index_table_gives_pages_in_file_order_with_a_warning(self):
        readme, problems = self.read("# Tarot\n\nCards.\n\n---\n\n### About\n\nSome words.\n")
        self.assertEqual(problems, ["has no index table (### In this grimoire), so its pages come in file order"])
        self.assertNotIn("index", readme)
        self.assertEqual(self.entries(readme), [{"id": "divination/tarot/fool"}, {"id": "divination/tarot/magician"}])

    def test_a_page_linked_under_the_index_goes_last_without_a_warning(self):
        # Like the Planets README, whose grid leaves Eris out and names her in a line under it.
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | the start |\n\n"
            "The card [The Magician](pages/magician.md) also has a page.\n")
        self.assertEqual(problems, [])
        self.assertEqual(self.entries(readme)[-1], {"id": "divination/tarot/magician"})
        self.assertIn("[The Magician](grimoire:divination/tarot/magician)",
                      readme["body"][0]["blocks"][1]["text"])

    def test_a_page_linked_only_in_another_section_still_warns(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | the start |\n\n"
            "### Notes\n\nSee [The Magician](pages/magician.md).\n")
        self.assertEqual(problems, ["does not list pages/magician.md; it goes last"])

    def test_a_page_linked_only_in_another_table_under_the_index_still_warns(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | the start |\n\n"
            "| Also | |\n|---|---|\n| [The Magician](pages/magician.md) | the will |\n")
        self.assertEqual(problems, ["does not list pages/magician.md; it goes last"])

    def test_a_page_linked_only_in_a_code_example_under_the_index_still_warns(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | the start |\n\n"
            "```\nThe card [The Magician](pages/magician.md) also has a page.\n```\n")
        self.assertIn("does not list pages/magician.md; it goes last", problems)

    def test_a_parent_with_no_index_table_gives_folder_order_without_a_warning(self):
        # Like the Astrology README, which links its subcategories in a "See more" line.
        (self.root / "divination").mkdir(parents=True, exist_ok=True)
        (self.root / "divination" / "README.md").write_text(
            "# Divination\n\n**See more** &nbsp; [Tarot](tarot/) · [Numerology](numerology/)\n\n"
            "Systems.\n\n---\n\n### About\n\nSome words.\n", encoding="utf-8")
        readme, problems = read_readme("divination", self.root, subcategories("divination", CATEGORIES),
                                       CATEGORIES, key="category")
        self.assertEqual(problems, [])
        self.assertNotIn("index", readme)
        self.assertEqual(self.entries(readme), [{"category": "divination/numerology"},
                                                {"category": "divination/tarot"}])

    def test_missing_readme_is_named_after_its_folder(self):
        readme, problems = self.read(None)
        self.assertEqual(problems, ["divination/tarot/README.md is missing, so its pages come in file order"])
        self.assertEqual(readme["title"], "Tarot")
        self.assertEqual(len(self.entries(readme)), 2)

    # --- header and body: nothing lost, nothing reordered ---

    def test_every_part_is_kept_in_readme_order(self):
        readme, problems = self.read(
            "# Tarot\n\n*Golden Dawn*\n\nThe cards.\n\n---\n\nA word before any heading.\n\n"
            "### How to read\n\nShuffle first.\n\n### In this grimoire\n\nPick one.\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | the start |\n| [The Magician](pages/magician.md) | the will |\n\n"
            "<sub>All cards.</sub>\n\n### Key sources\n\n- Book T\n")
        self.assertEqual(problems, [])
        self.assertEqual(readme["traditions"], [{"name": "Golden Dawn"}])
        self.assertEqual(readme["intro"], ["The cards."])
        self.assertEqual([(section.get("heading"), [block["type"] for block in section["blocks"]])
                          for section in readme["body"]],
                         [(None, ["paragraph"]), ("How to read", ["paragraph"]),
                          ("In this grimoire", ["paragraph", "contents", "note"]), ("Key sources", ["list"])])

    def test_a_header_image_is_kept_and_other_header_lines_warn(self):
        readme, problems = self.read(
            '# Tarot\n\n<img src="pages/images/wheel.jpg" width="300" alt="A wheel">\n<sub>A wheel, 1889.</sub>\n\n'
            "- a list in the header\n\n---\n\n### In this grimoire\n\n| | |\n|---|---|\n"
            "| [The Fool](pages/fool.md) | x |\n| [The Magician](pages/magician.md) | y |\n", images=("wheel.jpg",))
        self.assertEqual(readme["image"], {"src": "divination/tarot/pages/images/wheel.jpg", "alt": "A wheel",
                                           "caption": "A wheel, 1889."})
        self.assertEqual(problems, ["the header line '- a list in the header' is not carried (only the title, "
                                    "tagline, traditions, labeled rows, paragraphs and one image are)"])

    def test_hidden_examples_and_helper_links(self):
        readme, problems = self.read(
            "# Tarot\n\n---\n\n### In this grimoire\n\n*No pages yet. Copy [`_template.md`](_template.md).*\n\n"
            "<!-- | [The Fool](pages/fool.md) | an example | -->\n", pages=())
        self.assertEqual(problems, [])
        self.assertEqual(readme["contents"], [])
        self.assertEqual(readme["body"][0]["blocks"],
                         [{"type": "paragraph", "text": "*No pages yet. Copy `_template.md`.*"}])

    # --- a parent folder ---

    def test_parent_lists_its_subcategories_with_pictures_and_small_print(self):
        (self.root / "divination" / "tarot" / "images").mkdir(parents=True)
        (self.root / "divination" / "tarot" / "images" / "wheel.jpg").write_bytes(b"")
        (self.root / "divination" / "README.md").write_text(
            "# Divination\n\nSystems.\n\n---\n\n### Systems\n\n<table>\n  <tr>\n"
            '    <td><a href="tarot/README.md"><img src="tarot/images/wheel.jpg" width="140" alt="A wheel"></a></td>\n'
            '    <td><b><a href="tarot/README.md">Tarot</a></b><br>\n      Guidance from the cards<br>\n'
            "      <sub>A wheel, from Papus.</sub></td>\n  </tr>\n  <tr>\n"
            '    <td><b><a href="numerology/README.md">Numerology</a></b><br>Numbers</td>\n  </tr>\n</table>\n',
            encoding="utf-8")
        readme, problems = read_readme("divination", self.root, subcategories("divination", CATEGORIES),
                                       CATEGORIES, key="category")
        self.assertEqual(problems, [])
        self.assertEqual(readme["index"], "rows")
        self.assertEqual(readme["contents"][0]["entries"], [
            {"category": "divination/tarot", "image": {"src": "divination/tarot/images/wheel.jpg", "alt": "A wheel"},
             "text": ["**[Tarot](grimoire:divination/tarot)**\nGuidance from the cards"],
             "notes": ["A wheel, from Papus."]},
            {"category": "divination/numerology", "text": ["**[Numerology](grimoire:divination/numerology)**\nNumbers"]}])

    def test_a_parent_lists_every_subcategory_flagged_or_not(self):
        categories = {"divination/tarot": {"x-readme": True}, "divination/numerology": {},
                      "astrology/signs": {"x-readme": True}}
        self.assertEqual(subcategories("divination", categories),
                         {"divination/numerology/README.md": "divination/numerology",
                          "divination/tarot/README.md": "divination/tarot"})

    # --- the real READMEs ---

    # --- an index split under headings ---

    SPLIT = ("# Entities\n\nGods, grouped.\n\n---\n\n### Greek\n\n<table>\n<tr>\n"
             '<td><b><a href="pages/fool.md">The Fool</a></b></td>'
             '<td><a href="pages/fool.md"><img src="pages/images/fool.jpg" alt="Fool"></a></td>\n'
             "</tr>\n</table>\n\n<sub>Greek pictures.</sub>\n\n---\n\n### Gnostic\n\n<table>\n<tr>\n"
             '<td><b><a href="pages/magician.md">The Magician</a></b></td>'
             '<td><a href="pages/magician.md"><img src="pages/images/other.jpg" alt="Magician"></a></td>\n'
             '<td><b><a href="pages/star.md">The Star</a></b></td>'
             '<td><a href="pages/star.md"><img src="pages/images/star.jpg" alt="Star"></a></td>\n'
             "</tr>\n</table>\n\n### Key sources\n\n- Hesiod\n")

    def split(self, text, pages=("fool", "magician", "star"), headings=True):
        return self.read(text, pages=pages, images=("fool.jpg", "other.jpg", "star.jpg"), headings=headings)

    def test_tables_under_headings_are_one_index_with_a_group_per_heading(self):
        readme, problems = self.split(self.SPLIT)
        self.assertEqual(problems, [])
        self.assertEqual(readme["index"], "grid")
        self.assertEqual([(group["name"], [item["id"].rpartition("/")[2] for item in group["entries"]])
                          for group in readme["contents"]],
                         [("Greek", ["fool"]), ("Gnostic", ["magician", "star"])])
        # each item keeps the README's own picture, not its page's
        self.assertEqual(readme["contents"][1]["entries"][0]["image"]["src"],
                         "divination/tarot/pages/images/other.jpg")

    def test_each_split_table_leaves_a_contents_block_naming_its_group(self):
        readme, _ = self.split(self.SPLIT)
        self.assertEqual([(section.get("heading"), section["blocks"]) for section in readme["body"]][:2], [
            ("Greek", [{"type": "contents", "group": "Greek"}, {"type": "note", "text": "Greek pictures."}]),
            ("Gnostic", [{"type": "contents", "group": "Gnostic"}])])
        self.assertEqual(readme["body"][2]["heading"], "Key sources")

    def test_a_page_under_two_headings_stays_in_the_first(self):
        text = self.SPLIT.replace("pages/star.md", "pages/fool.md")
        readme, problems = self.split(text, pages=("fool", "magician"))
        self.assertEqual([[item["id"].rpartition("/")[2] for item in group["entries"]]
                          for group in readme["contents"]], [["fool"], ["magician"]])
        self.assertEqual(problems, ["lists divination/tarot/fool twice; it stays in the first place"])

    def test_one_table_under_one_heading_is_still_a_group_named_after_it(self):
        """A grimoire with one tradition so far keeps its name, for the decoder's dividers."""
        text = self.SPLIT.split("---\n\n### Gnostic")[0]
        readme, problems = self.split(text, pages=("fool",))
        self.assertEqual(problems, [])
        self.assertEqual([(group["name"], len(group["entries"])) for group in readme["contents"]], [("Greek", 1)])
        self.assertEqual(readme["body"][0]["blocks"][0], {"type": "contents", "group": "Greek"})

    def test_without_the_schema_flag_only_the_first_table_is_the_index(self):
        readme, problems = self.split(self.SPLIT, headings=False)
        self.assertEqual([(group["name"], [item["id"].rpartition("/")[2] for item in group["entries"]])
                          for group in readme["contents"]], [(None, ["fool", "magician", "star"])])
        self.assertEqual(problems, ["does not list pages/magician.md; it goes last",
                                    "does not list pages/star.md; it goes last"])
        self.assertEqual(readme["body"][0]["blocks"][0], {"type": "contents"})
        self.assertEqual(readme["body"][1]["blocks"][0]["type"], "table")

    def test_an_index_above_every_heading_is_not_split(self):
        text = ("# Spells\n\n---\n\n| Spell |\n|---|\n| [The Fool](pages/fool.md) |\n\n"
                "### More\n\n| Spell |\n|---|\n| [The Magician](pages/magician.md) |\n")
        readme, problems = self.read(text, headings=True)
        self.assertEqual(readme["contents"][0]["name"], None)
        self.assertEqual(problems, ["does not list pages/magician.md; it goes last"])

    def test_in_this_grimoire_is_still_the_only_index_when_there_is_one(self):
        text = self.SPLIT.replace("### Greek", "### In this grimoire")
        readme, problems = self.split(text)
        self.assertEqual([item["id"].rpartition("/")[2] for item in self.entries(readme)],
                         ["fool", "magician", "star"])
        self.assertEqual(readme["contents"][0]["name"], None)
        self.assertIn("does not list pages/magician.md; it goes last", problems)

    def test_a_table_that_links_no_page_is_not_part_of_the_index(self):
        text = self.SPLIT.replace("### Key sources\n\n- Hesiod\n",
                                  "### Key sources\n\n| Book | Year |\n|---|---|\n| Theogony | 700 BC |\n")
        readme, problems = self.split(text)
        self.assertEqual(problems, [])
        self.assertEqual([group["name"] for group in readme["contents"]], ["Greek", "Gnostic"])
        self.assertEqual(readme["body"][2]["blocks"][0]["type"], "table")

    def test_split_tables_with_different_column_headings_warn(self):
        text = (self.SPLIT.replace("### Greek\n\n<table>\n", "### Greek\n\n<table>\n<tr><th>Name</th><th>Picture</th></tr>\n"))
        readme, problems = self.split(text)
        self.assertEqual(readme["columns"], ["Name", "Picture"])
        self.assertEqual(problems, ["the table under 'Gnostic' has other column headings than the first, "
                                    "so only the first table's are carried"])

    def test_starter_entities_and_spells_readmes_have_no_items_or_warnings(self):
        for home in ("entities", "spells"):
            readme, problems = self.read(starter(home), pages=(), home=home, headings=home == "entities")
            self.assertEqual((home, problems), (home, []))
            self.assertEqual(readme["contents"], [])

    def test_this_grimoires_entities_and_spells_readmes_read_cleanly(self):
        """Entities' tables under their tradition headings, and Spells' one table, read without
        warnings and list every page once, in README order."""
        for home in ("entities", "spells"):
            if not (REPO / home / "pages").is_dir():
                continue
            pages = {path.relative_to(REPO).as_posix(): f"{home}/{path.stem}"
                     for path in sorted((REPO / home / "pages").glob("*.md"))}
            schema = json.loads((REPO / home / "_schema.json").read_text(encoding="utf-8"))
            readme, problems = read_readme(home, REPO, pages, {**CATEGORIES, "entities": {}, "spells": {}},
                                           headings=bool(schema.get("x-readme-headings")))
            self.assertEqual((home, problems), (home, []))
            self.assertEqual((home, sorted(item["id"] for item in self.entries(readme))),
                             (home, sorted(pages.values())))

    def test_starter_divination_readmes_have_no_items_or_warnings(self):
        for home, name in (("divination/tarot", "tarot"), ("divination/numerology", "numerology")):
            readme, problems = self.read(starter(name), pages=(), home=home)
            self.assertEqual((home, problems), (home, []))
            self.assertEqual(readme["contents"], [])
        (self.root / "divination" / "README.md").write_text(starter("divination"), encoding="utf-8")
        readme, problems = read_readme("divination", self.root, subcategories("divination", CATEGORIES),
                                       CATEGORIES, key="category")
        self.assertEqual(problems, [])
        self.assertEqual([item["category"] for item in readme["contents"][0]["entries"]],
                         ["divination/tarot", "divination/numerology"])

    def test_this_grimoires_divination_readmes_read_cleanly(self):
        """Whatever this grimoire holds (a full library, or a new grimoire's empty starters), its
        Divination READMEs read without warnings and list every page once."""
        homes = [home for home in CATEGORIES if home.startswith("divination/") and (REPO / home).is_dir()]
        if not homes:
            self.skipTest("this grimoire has no Divination systems")
        for home in homes:
            pages = {path.relative_to(REPO).as_posix(): f"{home}/{path.stem}"
                     for path in sorted((REPO / home).rglob("*.md"))
                     if path.name != "README.md" and not path.name.startswith(("_", "."))}
            readme, problems = read_readme(home, REPO, pages, CATEGORIES)
            self.assertEqual((home, problems), (home, []))
            listed = [item["id"] for item in self.entries(readme)]
            self.assertEqual((home, sorted(listed)), (home, sorted(pages.values())))
        readme, problems = read_readme("divination", REPO, subcategories("divination", CATEGORIES),
                                       CATEGORIES, key="category")
        self.assertEqual(problems, [])
        self.assertEqual(sorted(item["category"] for item in self.entries(readme)), sorted(homes))

if __name__ == "__main__":
    unittest.main()
