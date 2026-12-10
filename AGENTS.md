# Instructions for AI agents

This repository is a personal grimoire: a knowledge base of markdown pages in categories (alchemy, astrology, divination, entities, materials, rituals, spells, symbols, texts). The pages are the source of truth. A compiler in `_system/compiler/` reads them into `_system/database.json`, and the [Digital Grimoire Decoder](https://github.com/amorphose/Digital-Grimoire-Decoder) shows that database as interactive scenes, opening each page in its own reader. The compiler finds every fact by its exact heading, row or header line, so the layout of a page matters as much as its content.

Follow these rules whenever you add or change pages here. The rules in **Your own rules** at the end come from this grimoire's owner and win over the conventions above them. The page structure the compiler needs (the template's headings, rows and header lines, and the fields the schema requires) still applies, unless the owner asks for a change to the templates or the machinery themselves.

## Writing a page

- Start from the category's `_template.md`. Copy it to the category's `pages/` folder (`texts/<collection>/` for texts in a collection), named after the page in lowercase with hyphens: `entities/pages/hermes.md`. Follow the template's comments, then delete them.
- Keep every heading, table row label and header line exactly as the template writes them, in the same order. Don't add sections or rows of your own.
- Leave out any line, row or section that has nothing to put in it. Never write "none", "unknown", "not attested" or an empty row. The one exception is the **Notes** heading, which stays even when empty (except on text pages, where it goes when there's nothing to note).
- A field the schema requires can't be left out. Check the category's `_template.md` and its `_schema.json` (the `required` list); if you can't establish a required fact, ask the owner rather than guessing or dropping it.
- Mark modern items (ones not found in ancient sources) with ✦, as the template shows.
- Put pictures in the category's `pages/images/` folder (a texts collection keeps its own in `texts/<collection>/images/`) and link them just below the page's `# Title` line, as the template shows. Never link a picture that isn't in the repository: leave out the image line together with its caption and the layout markup that goes with it (such as the `<sub>` credit line and `<br clear="right">`), and tell the owner which picture the page needs.
- Write in the same spelling and style as the pages already here.

## Sources

- Cite real, specific sources: author, work and passage (`Hesiod, *Theogony* 404–452`). Never invent a source, an edition or a quotation. If you can't find a source for something, leave it out and say so.
- Original-language text (Greek, Coptic, Latin and so on) is optional: include it only if the owner wants it, and otherwise leave out the template's original-language columns and fold-outs. When you do include it, copy it from a published edition and name that edition. Never write it from memory or reconstruct it.
- When you quote a published translation, quote it exactly as printed and name it.

## The owner's own words

- The **Notes** section is the owner's on every page except texts. Never write in it unless the owner asks you to. A text page's Notes are short notes on the text, keyed to its line numbers, which you may write.
- The same goes for the owner's own experience: their natal chart notes, the viewings in their observations and anything written in the first person. Add to these only when asked, and only from what the owner gives you, such as their chart data or their own words. Describe what the chart shows; never invent experiences and present them as the owner's.

## Keeping pages in step

- List every new page in its category's `README.md`, following the hidden example in that README (inside `<!-- ... -->`). For a new texts collection, also write its `README.md`.
- An entity's **Invoked in** must list every ritual whose **Offered to** names it and every spell whose **Called on** names it, and the other way round. When you add one side, add the other.
- When a text names an entity that has a page, add the text to that entity's **Referenced in**.
- Link to other pages with relative links (`../../entities/pages/hermes.md`).

## Leave these alone

Unless the owner asks, don't change: `_system/database.json` and `_system/version.json` (both generated), `_system/settings.json`, `_system/template-version`, any `_schema.json` or `_template.md`, the compiler, the chart tools, or `.github/workflows/`. Never edit `astrology/charts/natal-chart.json` by hand: the chart tools make it.

## Check your work

After changing pages, run the compiler's check from the top folder of the repository:

```
pip install -r _system/compiler/requirements.txt
python _system/compiler/compile.py --check
```

Fix every error and warning it reports for the pages you touched. `python _system/compiler/compile.py --links` also lists names that have no page yet. If you can't run Python, tell the owner to check the **Check pages** action after they push.

## When you're unsure

Ask the owner before deciding something about their grimoire's content or layout, such as which tradition a page belongs to, where a page goes in a README, or whether to include a disputed attribution. Don't guess on their behalf.

## Your own rules

<!-- The owner's own preferences for this grimoire, one per line. Agents follow these over the rules above. For example:
- Write every date as "October 6, 2026".
- Give each name in its original language first.
-->
