# Getting started

How to make this grimoire your own, from your first page to opening it in the decoder.

**Contents** &nbsp; [Your copy](#your-copy) · [Name your grimoire](#name-your-grimoire) · [Write a page](#write-a-page) · [List it](#list-it) · [Texts](#texts) · [Your natal chart](#your-natal-chart) · [The actions](#the-actions) · [Open it in the decoder](#open-it-in-the-decoder) · [On your own computer](#on-your-own-computer) · [Working with an AI agent](#working-with-an-ai-agent) · [Updating your grimoire](#updating-your-grimoire)

---

### Your copy

Choose **Use this template** > **Create a new repository** at the top of the template's page on GitHub. Your copy is a separate repository that belongs to you: nothing you write in it goes back to the template, and nothing in the template changes it later unless you bring it over (see [Updating your grimoire](#updating-your-grimoire)).

Make it **private**: a grimoire is personal research, and everything works the same. GitHub counts the time actions spend running in private repositories against your account's monthly allowance; these actions take a minute or two each, well within a free account's allowance for ordinary use.

### Name your grimoire

Open [`_system/settings.json`](_system/settings.json) and change `"title"` to your grimoire's name. The decoder writes it above the open book on its home scene, and your `.grim` file is named after it.

Your GitHub username is used as the grimoire's owner. The first time you run **Package grimoire**, an `"id"` is added to this file: leave it as it is, since it's how the decoder knows a newer `.grim` is the same grimoire.

### Write a page

Every category has a `_template.md`, a blank page to copy. Astrology and Divination have theirs inside their subcategories (`astrology/signs/`, `divination/tarot/` and so on): choose the one for the kind of page you're making.

1. Copy it into that category's `pages/` folder and rename it after the page, in lowercase with hyphens: `entities/pages/hermes.md`, `materials/pages/frankincense.md`.
2. Fill it in. The comments in the template (`<!-- ... -->`, hidden when GitHub shows the page) say what goes where; delete them once the page is done.
3. Leave out any line, row or section you have nothing for, rather than writing "none" or "unknown". Keep the **Notes** heading, even when it's empty: it's your own space. (On text pages, Notes are brief notes on the text instead.)
4. Put the page's pictures in `pages/images/`. Pictures of objects look best cut out on a transparent background.

The page's layout matters: the compiler reads the header lines, table rows and section headings to find each fact, so keep them as the template has them. If a heading or row is misspelled, **Check pages** warns you and usually suggests the right one.

Pages can link to each other with ordinary relative links, such as `[Hermes](../../entities/pages/hermes.md)` from a ritual page. Names in fields like a ritual's **Offered to** or an entity's **Related figures** are linked for you whenever a page with that name exists.

### List it

Add each new page to its category's `README.md`. Don't skip this: in Alchemy, Rituals and Texts, a page or collection the README doesn't list is a warning, and Package grimoire won't run until it's fixed. Every README holds a hidden example of its index (in a `<!-- ... -->` comment): copy that layout, fill it in and put it where it should show. The decoder uses some README indexes too: the Alchemy and Rituals scenes show their pages in the README's groups, and Texts shows its collections in the README's order.

### Texts

Texts are gathered into collections: a folder such as `texts/collection-name/`, with a short `README.md` saying what the collection is, one page per text copied from `texts/_template.md`, and the collection's pictures in its own `images/` folder. A text that belongs to no collection goes in `texts/pages/`. The [Texts README](texts/README.md) has the details.

### Your natal chart

Your chart isn't a page: it's a data file, `astrology/charts/natal-chart.json`, made by the [chart tools](_system/chart-tools/README.md) from a free [Cafe Astrology](https://astro.cafeastrology.com/natal.php) birth chart report (saved as a PDF). The same tools draw its wheel and aspect grid. They run on your own computer (see [below](#on-your-own-computer)).

Your notes on each placement go on the sign and house pages, under headings like `#### Sun in Cancer` or `#### Mars Ruling the 10th`, as the [sign](astrology/signs/_template.md) and [house](astrology/houses/_template.md) templates show. The decoder gathers them into its view of your chart. The [Astrology README](astrology/README.md) shows where the chart, its pictures and your placement tables go.

### The actions

Three actions do the work on GitHub, so you don't need anything installed. Find them under your copy's **Actions** tab.

| | |
|---|---|
| **Check pages** | Runs by itself on every push to `main` and changes nothing. A red X means a page has an error or a warning: open the run to read the report. |
| **Rebuild database** | Run it by hand (**Run workflow**) to bring `_system/database.json` up to date with your pages. It commits the new database to `main`. |
| **Package grimoire** | Run it by hand to make your `.grim` file. Its box **Rebuild and commit database.json first** is ticked by default, so it brings the database up to date too. The file waits under the run's **Artifacts** for a week. |

Rebuild database and Package grimoire both refuse to run while any page has an error or a warning, so fix what Check pages reports first. Never edit `database.json` by hand: it's always made from your pages.

### Open it in the decoder

Download the decoder from its [latest release](https://github.com/amorphose/Digital-Grimoire-Decoder/releases/latest), unzip it anywhere, run **Digital Grimoire.exe** and choose your `.grim` on its launcher. It runs on Windows 10 and 11, and nothing is installed. The app isn't code-signed yet, so Windows may warn you the first time you open it: the decoder's [Get it](https://github.com/amorphose/Digital-Grimoire-Decoder#get-it) section says what to expect.

Each `.grim` has a version number. Adding or removing pages raises the first number (1.3 becomes 2.0). Changing a page or its pictures, a README's index, or the title or theme in `settings.json` raises the second (2.0 becomes 2.1). If nothing changed, the version stays the same. The decoder opens older `.grim` files too, so a grimoire you packaged long ago still opens in a newer decoder.

Three version numbers are in play, and they needn't match:

| | Example | What it counts |
|---|:---:|---|
| **Decoder** | 1.0.0 | the app on your computer |
| **Template** | 1.0.0 | the template your copy's machinery came from, in `_system/template-version` |
| **Your grimoire** | 2.4 | each `.grim` you package, as its contents change |

A `.grim` holds everything in your grimoire, including your Notes and your natal chart, with its pictures. The decoder never sends it anywhere, but anyone you give the file to can read all of it.

### On your own computer

Everything the actions do also runs on your own computer, with Python 3.9 or later. From the top folder of your copy:

```
pip install -r _system/compiler/requirements.txt
python _system/compiler/compile.py --check
python _system/compiler/compile.py
python _system/compiler/bundle.py
```

The first installs what the compiler needs (once). Then, in order: check every page without writing anything, rebuild `database.json`, and make the `.grim` in `_system/`. The [compiler's README](_system/compiler/README.md) explains each one, and the chart tools have their own setup in the [chart tools README](_system/chart-tools/README.md).

After making a `.grim` on your computer, commit `_system/version.json`, so the next one counts its version from this one, and `_system/settings.json` if it changed: the first `.grim` adds your grimoire's `id` there, and losing it would make the decoder treat your next `.grim` as a different grimoire.

### Working with an AI agent

An AI coding agent can write pages for you. [`AGENTS.md`](AGENTS.md) holds the rules it should follow: which template to copy, what to leave out, how to cite sources, and to leave your Notes alone. Many agents read it on their own when they work in your copy. Using Claude Code? It reads `CLAUDE.md` instead: make a `CLAUDE.md` with the single line `@AGENTS.md` and it follows the same rules.

Then ask in plain words, for example:

- *Write an entity page for Hecate, and add her to the material and symbol pages that already name her.*
- *Add the Orphic Hymn to Hecate as a ritual page, with the Greek.*
- *Start a texts collection for the Corpus Hermeticum and add its first treatise.*
- *Write the placement notes on my sign pages from my natal chart, using only what the chart shows.*
- *Run the compiler's check and fix every warning.*

Read what it writes before you keep it. Agents can get facts wrong and can invent sources, so check every citation against the edition it names. Your own preferences, such as traditions you follow or practices you avoid, go in the **Your own rules** section at the end of `AGENTS.md`.

### Updating your grimoire

Your copy doesn't change when the template does. [`_system/template-version`](_system/template-version) says which template your copy came from; each newer one is listed on the template's **Releases** page with what changed and whether you need it. To hear about new ones, choose **Watch** > **Custom** > **Releases** on the template's page.

To update:

1. Read the new release's notes: what changed, and whether you need it.
2. Make sure everything in your copy is committed, so you can go back if something goes wrong.
3. Copy these from the newer template into your copy, replacing what's there:
   - `_system/compiler/`, `_system/chart-tools/`, `_system/_defs.json` and `_system/.gitignore`
   - `.gitattributes` and the three files in `.github/workflows/`
   - every category's `_schema.json` and `_template.md`
   - `GETTING-STARTED.md`, `LICENSE` and `THIRD-PARTY-NOTICES.md`

   Bring over changes to `AGENTS.md` by hand, so you keep your own rules.
4. Let **Check pages** run, and fix anything it reports; the release notes say what to change.
5. Run **Package grimoire** with **Rebuild and commit database.json first** ticked.
6. Open the new `.grim` in the decoder and look it over.
7. Last, copy `_system/template-version` too, so it records an update that worked.

Never copy over your pages, their pictures, the category READMEs, `_system/settings.json`, `_system/version.json` or `_system/database.json`: the first five are yours, and the database is always rebuilt from your own pages.
