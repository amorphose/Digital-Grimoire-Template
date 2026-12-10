# Digital Grimoire

A personal book of knowledge, kept as plain pages: gods and powers, astrology, texts, materials and symbols, and the rites, spells and recipes that use them. Every page is readable here as it is. The compiler turns them into a database, and the bundle maker packs that database and its pictures into a single `.grim` file that the [Digital Grimoire Decoder](https://github.com/amorphose/Digital-Grimoire-Decoder) opens as a magical scene you can explore.

This repository is a blank grimoire. Make your own copy and fill it with your own research.

---

### Start here

1. **Make your copy.** Choose **Use this template** > **Create a new repository** at the top of this page. Make it **private**: a grimoire is personal research, and everything works the same. Then give your grimoire its title in [`_system/settings.json`](_system/settings.json).
2. **Write a page.** Copy a category's `_template.md` into its `pages/` folder, rename it, fill it in, and list it in that category's README.
3. **Get the app.** Download the decoder from its [latest release](https://github.com/amorphose/Digital-Grimoire-Decoder/releases/latest) (Windows 10 or 11). It isn't code-signed yet, so Windows may warn you the first time: see [Get it](https://github.com/amorphose/Digital-Grimoire-Decoder#get-it).
4. **Make your `.grim`.** Run **Package grimoire** from your copy's **Actions** tab and download the file it makes.
5. **Open it** in the decoder.

The [Getting started guide](GETTING-STARTED.md) walks through each step, and covers your natal chart, the actions, working on your own computer, using an AI agent, and updating to a newer template.

---

### Contents

<div align="center">

<table>
  <tr>
    <td colspan="2" align="center"><b>Knowledge</b></td>
  </tr>
  <tr>
    <td><b><a href="astrology/README.md">Astrology</a></b></td>
    <td>Western tropical astrology, read through your own natal chart</td>
  </tr>
  <tr>
    <td><b><a href="entities/README.md">Entities</a></b></td>
    <td>Gods, powers and legendary figures</td>
  </tr>
  <tr>
    <td><b><a href="materials/README.md">Materials</a></b></td>
    <td>Ingredients for offerings, rituals and recipes</td>
  </tr>
  <tr>
    <td><b><a href="symbols/README.md">Symbols</a></b></td>
    <td>Objects, animals and signs linked to the figures in this grimoire</td>
  </tr>
  <tr>
    <td><b><a href="texts/README.md">Texts</a></b></td>
    <td>Primary sources in translation, optionally accompanied by the original</td>
  </tr>
  <tr>
    <td colspan="2" align="center"><b>Practice</b></td>
  </tr>
  <tr>
    <td><b><a href="alchemy/README.md">Alchemy</a></b></td>
    <td>Recipes of the Art: elixirs, waters, transmutations and colors</td>
  </tr>
  <tr>
    <td><b><a href="divination/README.md">Divination</a></b></td>
    <td>Systems for reading what is hidden and what is to come</td>
  </tr>
  <tr>
    <td><b><a href="rituals/README.md">Rituals</a></b></td>
    <td>Rites of worship for the powers in this grimoire</td>
  </tr>
  <tr>
    <td><b><a href="spells/README.md">Spells</a></b></td>
    <td>Workings that ask the powers for a result</td>
  </tr>
</table>

</div>

---

### Folders

| | |
|---|---|
| `pages/` | the pages of a category, one file each, with their pictures in `pages/images/` |
| `_template.md` | a blank page for that category, to copy |
| `_schema.json` | what the compiler reads from that category's pages (no need to edit) |
| `_system/` | the compiler, the bundle maker, the chart tools, your settings and the template's version |
| `GETTING-STARTED.md` | the full guide |
| `AGENTS.md` | the rules an AI agent follows when it writes pages for you |

---

### License

The template's tools are licensed under the [AGPL-3.0](LICENSE); third-party materials retain their own terms ([notices](THIRD-PARTY-NOTICES.md)). Your independently authored pages, pictures and notes are not subject to the AGPL simply because you use these tools or package them into a `.grim` file.

Copyright © 2026 Shane R. Bianchini.
