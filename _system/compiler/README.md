# Compiler

Reads the grimoire's markdown pages and writes `_system/database.json`. The pages stay the source of truth; the database is generated and never edited by hand. Not part of the grimoire's content.

```
python _system/compiler/compile.py            build and write database.json
python _system/compiler/compile.py --check    run every check, write nothing
python _system/compiler/compile.py --links    also list the names that have no page yet, and texts missing from Referenced in
python _system/compiler/bundle.py             make a .grim bundle for the decoder
python -m unittest discover -s _system/compiler/tests    run the compiler's tests
```

## What a build does

1. **Find.** Every folder with a `_schema.json` is a category, and its `.md` files are the entries. `README.md` files, files starting with `_` and hidden folders (like `charts/.others/`) are skipped. An entry's id is its path without `.md` or a `pages/` folder: `entities/pages/hermes.md` is `entities/hermes`.
2. **Read.** For each page, follow the schema's `x-from` hints (the grammar is in `_system/_defs.json`) to take the facts, then copy the prose sections into `body` (see below). Image paths are rewritten from the repo root.
3. **Link.** Fill in `ref` wherever a name has a page of its own.
4. **Check.** Validate every entry against its schema.
5. **Write.** Replace `database.json`, with entries in a fixed order. If nothing but the time would change, the file is left alone.

A `.json` file in a category folder (the natal chart) is already data, so it is checked against its schema and copied in as it is.

## README groups

A category whose schema says `"x-readme-groups": true` (Alchemy and Rituals) also gets the groups its `README.md` sorts its pages into, for the decoder to show in place of the README. They go in the database's top-level `groups`, by category, in the README's order:

```
"groups": {"alchemy": [{"name": "Elixirs and Potions", "entries": ["alchemy/aurum-potabile", "alchemy/kykeon"]}, ...]}
```

A group starts at a `###` heading or a bold full-width table row (`<td colspan="3" align="center"><b>Distillates</b></td>`), and holds the category's pages linked after it; a page linked twice in a row counts once, and links to a `#heading` don't count. A page of the category that sits in no group is a warning, and so are a README link to a page of the category that doesn't exist and a page listed in two groups (it stays in the first). `database_version` is 3 since groups came in.

A page linked inside `<sub>...</sub>` in a table row (between `<tr>` and `</tr>`), after the row's own page, is a variant of that page, like the epithet hymns under Hymn to Dionysus in Rituals. It stays in the group's `entries`, right after its page, and is also listed under that page in the group's `variants`, which is there only when the group has some. `database_version` is 5 since variants came in:

```
{"name": "Hymns", "entries": [..., "rituals/hymn-to-dionysus", "rituals/hymn-to-dionysus-amphietes", ...],
 "variants": {"rituals/hymn-to-dionysus": ["rituals/hymn-to-dionysus-amphietes", ...], ...}}
```

READMEs are read as GitHub shows them: anything inside `<!-- ... -->` is left out (a new grimoire's starter READMEs keep a hidden example of their index there), and links to helper files and folders (a name starting with `_` or `.`, like `_template.md` or `_drafts/`) are neither pages, collections nor warnings. This holds for collection READMEs too.

## Collections

A category whose schema says `"x-collections": true` (only Texts) keeps some pages in collection folders, each with its own `README.md`. The decoder shows these in place of the READMEs, so they go in the database's top-level `collections`, by category:

```
"collections": {"texts": {
  "collections": [{"id": "texts/corpus-hermeticum", "title": "Corpus Hermeticum",
                   "summary": "Teachings of Hermes Trismegistus ...", "traditions": [{"name": "Hermetic"}],
                   "fields": [{"label": "Date", "items": [...]}, ...], "intro": ["Seventeen treatises ..."],
                   "image": {"src": "texts/corpus-hermeticum/images/laurentianus-cover.png", "alt": "...", "caption": "..."},
                   "contents": [{"name": null, "entries": [{"id": "texts/corpus-hermeticum/i-poimandres", "note": "Mind, as Poimandres, ..."}, ...]}],
                   "body": [{"heading": "Treatises", "level": 3, "anchor": "treatises", "blocks": [...]}, ...]},
                  ...],
  "standalone": ["texts/...", ...]}}
```

- **Order.** Collections and standalone pages (in the category folder or its `pages/` folder) come in the order the category README links them. One the README doesn't link goes last, with a warning.
- **Header.** Everything above a collection README's first `---`: title, the bold tagline (`summary`), the italic traditions, every bold-labeled row in page order (`fields`, since collections have different rows), and the plain paragraphs (`intro`).
- **Cover.** The image linked to the collection in the category README, with its numbered footnote as the caption. It goes in the bundle like any other image the database names.
- **Contents.** The pages in the collection README's `### In this grimoire` table, in order, each with the table's one-line note. A bold full-width row starts a named group (the Nag Hammadi Library's *Gnostic* and *Hermetic*); without one, the group's name is `null`. A page the table leaves out goes last, with a warning. A link to a page that doesn't exist, or to another collection's page, is a warning and is left out, so a text belongs to one collection only.
- **The rest.** Every other `###` section of a collection README (the codex inventories, the treatise table, related texts, key sources) goes into the collection's `body`, as prose blocks exactly like an entry's body, for the open book's later pages.
- **No README.** A folder of texts with no `README.md` still becomes a collection, named after its folder, with its texts in file order and a warning, so its texts can still be reached.

The number of texts in a collection isn't stored, since the decoder can count the entries. `database_version` is 4 since collections came in.

## Whole READMEs

A category whose schema says `"x-readme": true` (Tarot, Numerology, Entities, Spells, Materials, Symbols, and Astrology's Signs, Planets, Houses, Fixed Stars and Observations so far) gets its whole `README.md` in the database's top-level `readmes`, by id, so the decoder can show it in place of the README with nothing left out. A folder with no schema that holds such a category (`divination/`, `astrology/`) gets its README too; its index lists its subcategories instead of pages, which is where a decoder finds their order and taglines:

```
"readmes": {
  "divination": {"id": "divination", "title": "Divination", "intro": [...], "index": "rows",
                 "contents": [{"name": null, "entries": [{"category": "divination/tarot",
                   "image": {"src": "divination/tarot/pages/images/papus-wheel.jpg", "alt": "..."},
                   "text": ["**[Tarot](grimoire:divination/tarot)**\nGuidance drawn from the cards, ..."],
                   "notes": ["The tarot set against the zodiac ..."]}, ...]}],
                 "body": [{"heading": "Systems", "level": 3, "anchor": "systems", "blocks": [{"type": "contents"}]}]},
  "divination/tarot": {"id": "divination/tarot", "title": "Tarot", "intro": [...], "index": "grid",
                       "contents": [{"name": null, "entries": [{"id": "divination/tarot/fool",
                         "image": {"src": "divination/tarot/pages/images/fool-rws.jpg", "alt": "..."},
                         "text": ["**0**", "[The Fool](grimoire:divination/tarot/fool)"]}, ...]}],
                       "body": [{"heading": "In this grimoire", ..., "blocks": [{"type": "contents"}, {"type": "note", "text": "Images from ..."}]}]},
  "divination/numerology": {..., "index": "rows", "contents": [{"name": null, "entries": [{"id": "divination/numerology/life-path",
                              "text": ["**[Life Path](grimoire:divination/numerology/life-path)**", "from the date of birth", "the road you are born to walk"]}, ...]}],
                            "body": [{"heading": "In this grimoire", ...}, {"heading": "The numbers", ...}, {"heading": "Reducing a number", ...}]}}
```

- **Header.** Read like a collection's: title, tagline (`summary`), traditions, labeled rows (`fields`), plain paragraphs (`intro`), and one image with its `<sub>` caption. Any other line above the first `---` (a table, a list, a quote) is a warning, because it isn't carried.
- **Index.** The first table in `### In this grimoire`, or else the first table anywhere in the README that links a page (for a parent folder, a subcategory's README). A schema that also says `"x-readme-headings": true` (Entities and Materials) has its index split under headings: with no `### In this grimoire`, when that first table sits under a heading, it and the first table linking pages under every other heading at the same level (*Greek*, *Gnostic*; *Beverages*, *Foods* and so on) are the index, each a group named after its heading, in README order, even when there is only one heading so far. Column headings come from the first table; one with other headings is a warning. Without the flag, only the first table is the index. A pipe table or an HTML table. `index` says how it is written: `rows` for one item per row, `grid` when a row links several different pages, so each cell is one item (side-by-side cells linking the same page, like a name next to its picture, are one item). It describes the README, not how to show it. `columns` holds the table's headings when its header row isn't blank.
- **Items.** `contents` is `[{name, entries}]`, where a bold full-width row starts a named group and `name` is otherwise `null` (or, in an index split under headings, its heading). Each item has its `id` (or `category`), its first picture as `image`, and its wording as written in `text`: one string per cell for a row (empty cells kept when there are `columns`, so they line up), one per line for a grid cell. A line that is wholly `<sub>` goes in `notes`. A heading tag in a cell, like the Houses numerals, reads as bold on its own line.
- **Body.** Everything below the header, in order, as prose sections like an entry's body. Text above the first heading is a section with no heading. A `{"type": "contents"}` block stands where the index table was, so the README's order is kept, and the small print around the table stays where it was. In an index split under headings, each table's block names its group: `{"type": "contents", "group": "Gnostic"}`.
- **Links.** A link to a page becomes its entry id, as in prose. A link to a category's README points at the category (`grimoire:divination/tarot`). A link to a helper like `_template.md` keeps only its words.
- **Warnings.** A page (or subcategory) the index leaves out goes last; a link to one that doesn't exist is left out; one listed twice stays in its first place; a row or cell that links nothing isn't carried. A README that is missing, or has no index table, gives its pages in file order. Each of these is a warning, with two exceptions. A page the README links in the running text of the index's own section (not in another table or a code example), like the Planets line under the grid that names Eris, is left out on purpose: it still goes last, quietly. A parent folder's README with no index table gives its subcategories in folder order, quietly, since it may link them another way, like Astrology's *See more* line.
- **Only with pages.** A README comes in only once its category has at least one page, and a parent folder's only once one of its systems does. A brand-new grimoire's starter READMEs are instructions for writing it ("No pages yet. Copy `_template.md`..."), not part of it, so its `readmes` stays `{}`.

`database_version` is 6 since whole READMEs came in.

## Prose

The sections a schema lists under `x-prose-sections` (Lore, Method, Hymn, Notes, every part of a long text, and so on) go into each entry's `body`, in page order. Empty sections are left out. Each section is broken into blocks: paragraph, list, verse, quote, table, image, note (a `<sub>` line), collapsible (a `<details>` fold-out) and original. Text inside a block keeps its markdown; a link to another page is rewritten to its entry id (`grimoire:astrology/signs/taurus#mars-in-taurus`), and a link within the page stays `#anchor`. The full shape is `$defs/body` in `_system/_defs.json`. `database_version` became 2 when prose and repo-root image paths came in (3 with README groups, 4 with collections, 5 with variants in groups, 6 with whole READMEs); it goes up whenever the database's shape or meaning changes, so the decoder can tell which kind it is reading.

- **Line numbers.** Numbered verse (`> 1 Hestia, queen,`) becomes lines with `n`. Prose with codex or section markers (`<sup>1.5</sup>`) becomes segments, each starting at its marker. A marker in the middle of a verse line stays in the text as `<sup>`.
- **Originals.** The first Greek or Coptic fold-out inside a section, or a `### Greek` / `### Coptic` section right after one, becomes that section's `original`, so translation and original travel together. Any other original-language fold-out (a second one, or one inside another fold-out or a quote) stays where it is as an `original` block, so nothing is dropped.
- **Contents.** A text's Contents list is not copied as prose; each part gets its `range` from it instead, and the Contents section keeps the list's links in order as `links` (`{text, anchor}`), so a reader can follow the page's own Contents: the Gospel of Thomas links 8 places (Prologue, 1–20 and so on, Colophon), not each of its 116 parts. Any note under the list is kept.
- **Personal.** A section the schema marks `personal` (Notes) carries `personal: true`, so a public build can leave it out.
- **Chart notes.** `####` placement headings become subsections with `placement`: `Sun in Cancer` gives `{body: Sun, sign: Cancer}`, `Lover's Moon in Aquarius` adds `person: lover`, and `Mars Ruling the 10th` gives `{body: Mars, rules: 10}`. "In my chart" fold-outs carry `chart: true` and numerology "Calculation" fold-outs `calculation: true`, with the number on the subsection. A decoder can gather all of them into one view of the natal chart.

## Bundles

`bundle.py` makes the file the decoder opens. It is named after the grimoire's title (`Digital Grimoire` gives `digital-grimoire.grim`) and saved in `_system/`, replacing the last one; `--out PATH` saves it in another folder or as another file. A `.grim` file is a plain ZIP with three things in it:

- `manifest.json`: what the bundle is. `schemaVersion` (the bundle's layout, now 1), `id`, `title`, `ownerName`, `defaultTheme`, `createdAt`, `database` (`file`, `format`, and its `database_version`), and how many entries and images it holds.
- `database.json`: the same file as `_system/database.json`. If any page has changed since the last build, the database is rebuilt first, just as `compile.py` would.
- Every image the database points to (header images, galleries, images in the prose, and the pictures in whole READMEs), stored at the path the database gives, so `entities/pages/images/hermes.jpg` in the database is `entities/pages/images/hermes.jpg` in the bundle. Images the database doesn't name, like the frontispieces of READMEs it doesn't read, stay out.

Each bundle has a version in its manifest, counted from the bundle before it. If any entry was added or deleted since then, the first number goes up and the second goes back to 0 (1.3 becomes 2.0); if entries were only changed, a README's groups, collections, whole text or their order changed, or the title, owner or theme in `settings.json` changed, the second goes up (2.0 becomes 2.1); if nothing changed, the version stays the same. The first bundle is 1.0, and so is the first one after the `id` changes, since a new id means a different grimoire rather than an update. An entry counts as changed when anything the bundle holds for it changes: its page, its images, or what the compiler makes of it. To remember the last bundle, `bundle.py` keeps `_system/version.json`: the last version, the settings it was made with, a short fingerprint of what came from READMEs (groups, collections and whole READMEs), and one of every entry. The Package grimoire action commits it for you; after making a bundle on your own computer, commit it yourself, or the next one will count from the older record.

The title, default theme and `id` come from `_system/settings.json`. The `id` is made on the first run and never changes after that (commit the file once), so a decoder can tell that a newer bundle is the same grimoire. The owner is the GitHub username that owns the repo, read from the repo's address (or from GitHub, in the action); an `ownerName` in `settings.json` overrides it. An error in a page, or an image the database names that is missing, stops it and no bundle is written. Bundles are about 75 MB and `_system/.gitignore` tells git to ignore `*.grim`, so one is never committed.

## Warnings and errors

**Warnings** are printed and the database is still written: a header line, table row or section the schema does not mention, a name that could be two different pages, an image file that is missing, a link in the prose to a page or heading that does not exist, a placement heading the compiler cannot read, or an entity's Invoked in that disagrees with a rite's Offered to or a spell's Called on (each side must name the other). When a heading, row or header label is one slip away from one the schema reads, the warning asks "did you mean…?", because what sits under a misspelled heading is left out of the database.

**Errors** are printed with the page's path, and the existing `database.json` is left untouched: two pages with the same id, a missing required field, a value the schema does not allow, or a page the compiler could not read at all. Fix the page and run again.

## How names are linked

Only fields that name things get a `ref`, and each field links only to the kinds of page it expects: a Tarot row to tarot pages, Related figures to entities. The list is `FIELDS` in `links.py`; adding a field or a category there is how a new kind of link starts working. Within those pages, a name is matched against titles first, then against a title without its leading "The", a page's "Also called" names, a planet's subtitle meaning (Luna's *"the Moon"* gives Moon) and a house's number ("12th house"). A row that names several things ("Hades and Persephone") links each one. There is no hand-kept alias list and no guessing: a name that fits two pages is reported and left unlinked. Links are worked out afresh on every build, so a new page is linked from everywhere as soon as it exists.

### Invoked in and Referenced in

An entity page lists the rites and spells that call on it (Invoked in) and the texts that name it (Referenced in). Both are kept by hand. Invoked in must agree with the other side: if the Hymn to Nyx is offered to Nyx, Nyx's Invoked in must list it, and the other way round, or the build warns. Referenced in is only reported on: the build counts the texts whose translation names an entity (by its title or an "Also called" name) but are missing from its Referenced in, and `--links` lists them. They are not warnings, since a name can mean someone else, like Hermes in the Corpus Hermeticum, who is Hermes Trismegistus.

## The files

- `compile.py` runs the steps above and prints the report.
- `page.py` reads one page into its parts: title, image, header lines, and each `##` or `###` section with its table, list or footnote.
- `extract.py` has one reader for each `x-from` form, and the converters a few fields need (`twelfth` to 12, "October 6, 2026" to 2026-10-06, decan degrees, family lines, stars).
- `body.py` turns prose sections into blocks.
- `readme.py` reads a README's groups, a category's collections, and whole READMEs.
- `items.py` turns `a · b ✦ *(Latin)*` lists into items, and markdown into plain text.
- `links.py` fills in `ref`.
- `check.py` loads the schemas and validates entries.
- `bundle.py` makes a `.grim` bundle (see Bundles above).
- `tests/` holds the compiler's tests, using only Python's own `unittest`. They cover how READMEs are read, and compile a whole brand-new grimoire (this repo's schemas with the starter READMEs copied in `tests/starter-readmes/`) to check that its database comes out empty, with no warnings. `empty_database()` in `compile.py` works out that empty shape from the schemas alone (every category, its empty groups or collections, no READMEs), and the Sync template action refuses a template database that is anything else. Run them with `python -B -m unittest discover -s _system/compiler/tests`.

## On GitHub

Three actions in `.github/workflows/` run the compiler without Python on your own computer.

- **Check pages** runs on every push to main and commits nothing. A red X means a page has an error or a warning; open the run to see the report. A green run also says whether `database.json` is behind the pages.
- **Rebuild database** runs only when started from the Actions tab (Rebuild database > Run workflow), and always on main. It runs the same checks first and stops on any error or warning. Then it builds `database.json` and commits it to main if it changed, so a wave of new pages can go in first and be rebuilt once.
- **Package grimoire** runs only when started from the Actions tab (Package grimoire > Run workflow), and always on main. It runs the same checks, then makes a `.grim` bundle and offers it as a download under Artifacts on the run's page for a week, as the `.grim` file itself. The bundle is never committed. Its box "Rebuild and commit database.json first" is ticked by default, so the run also does what Rebuild database does: if `database.json` was behind the pages, the rebuilt one is committed to main with the bundle, so when a run with the box ticked succeeds, the bundle never holds a database main doesn't have. Untick it to rebuild `database.json` only inside the run, without committing it. The bundle is offered for download only once its commits have reached main, so a run whose push fails leaves no bundle behind. Rebuild database and Package grimoire never run at the same time: a second one waits for the first to finish. Besides that, the only things it commits are the version record, `_system/version.json`, when the version changed, and `_system/settings.json` the one time it makes a new id.

## Setup

- Python 3.9+ with `pip install -r _system/compiler/requirements.txt`
