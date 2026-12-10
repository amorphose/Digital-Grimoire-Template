"""Turns one page into a database entry by following the x-from hints of its schema.

There is one reader per x-from form (see x-from-grammar in _system/_defs.json). The few
fields whose shape needs more than the hint are converted by the small functions at the
bottom (family, stars, decans, dates, house numbers).
"""
import difflib
import fnmatch
import re
from datetime import datetime

from body import Body, repo_path
from items import (clean, markdown, parse_citations, parse_item, parse_items, plain,
                   split_dots)

ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth",
            "ninth", "tenth", "eleventh", "twelfth"]
SUPERSCRIPTS = "¹²³⁴⁵⁶⁷⁸⁹"


class Extractor:
    def __init__(self, page, properties, identity, prose_sections, root):
        self.page = page
        self.root = root
        self.properties = properties
        self.identity = identity          # id, path, folder, name of the file
        self.prose = prose_sections       # the schema's x-prose-sections
        self.links = []                   # (object that may get a ref, field name)
        self.warnings = []
        self.used_labels, self.used_sections = set(), set()
        self.body = None                  # the Body reader, once the prose has been read

    def entry(self):
        entry = {}
        later = [name for name, node in self.properties.items() if node.get("x-from") == "body"]
        for name, node in self.properties.items():
            if name not in later:
                value = self.read(node.get("x-from"), node, name)
                if value not in (None, "", [], {}):
                    entry[name] = value
        for name in later:  # prose is whatever no other field has read, so it goes last
            self.body = Body(self.page, self.identity, self.root, self.prose, self.used_sections)
            value = self.body.sections()
            self.warnings.extend(self.body.warnings)
            if value:
                entry[name] = value
        self._warn_about_leftovers()
        return {name: entry[name] for name in self.properties if name in entry}

    # ----- one reader per x-from form -------------------------------------------------

    def read(self, source, node, name):
        if not source:
            return None
        form, _, argument = source.partition(":")
        page = self.page
        if form == "file":
            return self.from_file(name)
        if form == "title":
            return page.title
        if form == "glyph":
            return page.glyph
        if form == "image":
            return self.image(node)
        if form == "caption":
            return markdown(page.caption) if page.caption else None
        if form == "subtitle":
            return subtitle(page.subtitle) if page.subtitle else None
        if form == "summary":
            return plain(page.summary) if page.summary else None
        if form == "traditions":
            return self.convert(page.traditions, node, name) if page.traditions else None
        if form == "sections":
            return [section.heading for section in page.sections]
        if form == "line":
            self.used_labels.add(argument)
            text = page.labels.get(argument)
            return self.convert(text, node, name) if text else None
        if form == "section":
            section = self.section(argument)
            text = section.list_text() if section else None
            return self.convert(text, node, name) if text else None
        if form == "footnote":
            section = self.section(argument)
            note = section.footnote() if section else None
            return plain(note) if note else None
        if form == "table":
            heading, _, row = argument.partition("/")
            section = self.section(heading)
            if not section:
                return None
            if row:
                return self.table_row(section, row, node, name)
            return self.table(section, node, name)
        raise ValueError(f"unknown x-from form '{source}'")

    def section(self, heading):
        self.used_sections.add(heading)
        return self.page.section(heading)

    def from_file(self, name):
        if name in ("id", "path"):
            return self.identity[name]
        if name == "collection":
            parent = self.identity["id"].rsplit("/", 1)[0]
            return parent if parent != self.identity["folder"] else None
        if name == "number":
            stem = self.identity["id"].rsplit("/", 1)[-1]
            return ORDINALS.index(stem) + 1 if stem in ORDINALS else None
        raise ValueError(f"no rule for reading '{name}' from the file path")

    def image(self, node):
        if not self.page.image:
            return None
        image = dict(self.page.image)
        image["src"] = self.repo_image(image.get("src", ""))
        if "caption" in node.get("properties", {}) and self.page.caption:
            image["caption"] = markdown(self.page.caption)
        return image

    def repo_image(self, src):
        """An image's path from the repo root, which is how the bundle maker finds it."""
        path = repo_path(self.identity["path"].rsplit("/", 1)[0], src)
        if not (self.root / path).exists():
            self.warnings.append(f"image '{src}' was not found at {path}")
        return path

    def table(self, section, node, name):
        if node.get("type") == "object":
            result = {}
            for key, sub in node.get("properties", {}).items():
                value = self.read(sub.get("x-from"), sub, key)
                if value not in (None, "", [], {}):
                    result[key] = value
            known = {sub["x-from"].split("/", 1)[1] for sub in node.get("properties", {}).values()
                     if "/" in sub.get("x-from", "")}
            parsed = section.table()
            for cells in parsed[1] if parsed else []:
                label = plain(cells[0])
                if label and not any(fnmatch.fnmatchcase(label, pattern) for pattern in known):
                    self.warnings.append(
                        f"row '{label}' in the {section.heading} table is not in the schema"
                        + did_you_mean(label, known))
            return result
        item = node.get("items", {})
        fields = item.get("properties", {})
        if "src" in fields:
            photos = gallery(section.html_table())
            for photo in photos or []:
                photo["src"] = self.repo_image(photo.get("src", ""))
            return photos
        parsed = section.table()
        if not parsed:
            return None
        header, rows = parsed
        columns = match_columns(header, fields, len(rows[0]) if rows else 0)
        notes = footnotes(section.footnote()) if any(
            sub.get("x-from", "").startswith("footnote:") for sub in fields.values()) else {}
        result = []
        for cells in rows:
            row = {}
            for column, cell in zip(columns, cells):
                if column is None or not plain(cell) or plain(cell) == "—":
                    continue
                if column == "degrees":
                    start, end = re.findall(r"\d+", cell)[:2]
                    row["start_degree"], row["end_degree"] = int(start), int(end)
                    continue
                marker = "".join(char for char in cell if char in SUPERSCRIPTS)
                if marker and marker in notes:
                    cell = cell.replace(marker, "")
                    note_field = next(key for key, sub in fields.items()
                                      if sub.get("x-from", "").startswith("footnote:"))
                    row[note_field] = notes[marker]
                if column == "name" and "members" in fields:
                    row.update(self.several_names(cell))
                    continue
                value = self.convert(cell, fields[column], column, parent=name)
                if value not in (None, "", []):
                    row[column] = value
            if row:
                row = {key: row[key] for key in fields if key in row}
                if "ref" in fields and "name" in row:
                    self.links.append((row, name))
                    self.links.extend((member, name) for member in row.get("members", []))
                result.append(row)
        return result

    def table_row(self, section, pattern, node, name):
        parsed = section.table()
        for cells in parsed[1] if parsed else []:
            if len(cells) > 1 and fnmatch.fnmatchcase(plain(cells[0]), pattern):
                return self.convert(cells[1], node, name)
        return None

    # ----- turning a piece of page text into the value the schema asks for ------------

    def convert(self, text, node, name, parent=None):
        shared = node.get("_def")
        link_as = parent or name
        if shared == "items":
            found = parse_items(text)
            self.links.extend((item, link_as) for item in found)
            return found
        if shared == "item":
            item = parse_item(text)
            if not item["name"]:
                return None
            self.links.append((item, name))
            return item
        if shared == "key_sources":
            return parse_citations(text)
        if node.get("type") == "array":
            item = node.get("items", {})
            fields = item.get("properties", {})
            if item.get("_def") == "citation":
                return parse_citations(text)
            if item.get("_def") == "linked_row":
                rows = [named_part(part) for part in split_dots(text)]
                self.links.extend((row, name) for row in rows)
                return rows
            if "relation" in fields:
                return [self.family_part(part) for part in split_dots(text)]
            if "meaning" in fields:
                return [star(part) for part in split_dots(text)]
            if fields:  # a list of names that link to pages, e.g. Used in
                rows = [{"name": plain(part)} for part in split_dots(text)]
                self.links.extend((row, name) for row in rows)
                return rows
            return [plain(part) for part in split_dots(text)]
        if node.get("type") == "integer":
            return int(plain(text))
        if node.get("format") == "date":
            return date(plain(text))
        if "markdown" in node.get("description", "").lower():
            return markdown(text)
        return plain(text)

    def several_names(self, cell):
        """A row's name, and its members when it names several things at once.

        '**Hades and Persephone**', '**Iao** · **Eloaios**' and '**A, B, C and D**' all
        work: names are divided at ·, at commas and at 'and'.
        """
        names = [part for part in map(plain, re.split(r"\s*\u00b7\s*|\s*,\s+(?:and\s+)?|\s+and\s+",
                                                      plain(cell))) if part]
        row = {"name": plain(cell)}
        if len(names) > 1:
            row["members"] = [{"name": member} for member in names]
        return row

    def family_part(self, text):
        """'daughter of **Ouranos** and **Gaia** *(Orphic)*': relation, members, qualifier."""
        part = {}
        qualifier = re.search(r"\*(\(.+?\))\*", text)
        if qualifier:
            text = text[: qualifier.start()] + text[qualifier.end():]
        names = re.findall(r"\*\*([^*]+)\*\*", text)
        part["relation"] = re.sub(r"\s+the$", "", plain(text.split("**")[0]))
        part["members"] = [{"name": plain(member)} for member in names]
        self.links.extend((member, "members") for member in part["members"])
        if qualifier:
            part["qualifier"] = clean(qualifier.group(1))
        return part

    # ----- telling the owner about things on the page that nothing reads ---------------

    def _warn_about_leftovers(self):
        for label in self.page.labels:
            if label not in self.used_labels:
                missing = self.used_labels - set(self.page.labels)
                self.warnings.append(f"header line '{label}' is not in the schema"
                                     + did_you_mean(label, missing))
        named = {entry["heading"] for entry in self.prose}
        present = {section.heading for section in self.page.sections}
        for section in self.page.sections:
            if section.heading in self.used_sections or section.heading in named:
                continue
            # A heading one slip away from one the schema reads is worth a warning even
            # where any other heading is allowed as prose: its table would be left out.
            hint = did_you_mean(section.heading, (self.used_sections | named) - present)
            if "*" not in named or hint:
                self.warnings.append(f"section '{section.heading}' is not in the schema" + hint)


# ----- converters for particular shapes ------------------------------------------------

def subtitle(text):
    """'Ἑρμῆς · *"he of the cairn" or "the interpreter"*': original words, then meanings."""
    original, _, rest = clean(text).partition(" · ")
    result = {"original": plain(original)}
    meanings = re.findall(r'["“]([^"”]+)["”]', rest)
    if not meanings and plain(rest):
        meanings = [plain(rest)]
    if meanings:
        result["meanings"] = meanings
    if len(meanings) > 1:
        between = re.split(r'["“][^"”]+["”]', rest)[1]
        result["meanings_are"] = "alternatives" if "or" in between else "together"
    return result


def match_columns(header, fields, width):
    """Say which field each table column fills: by its heading, else in schema order."""
    free = [key for key, sub in fields.items()
            if key not in ("ref", "members") and "x-from" not in sub]
    titles = [snake(plain(cell)) for cell in header] if header else [""] * width
    columns = []
    for title in titles:
        if title in free:
            columns.append(title)
        elif title == "degrees" and "start_degree" in free:
            columns.append("degrees")
        else:
            columns.append(None)
    taken = set(columns) | ({"start_degree", "end_degree"} if "degrees" in columns else set())
    spare = [key for key in free if key not in taken]
    return [column if column else (spare.pop(0) if spare else None) for column in columns]


def did_you_mean(text, known):
    """' (did you mean 'Correspondences'?)' when a known name is a near miss, else ''."""
    close = difflib.get_close_matches(text, [name for name in known if "*" not in name],
                                      n=1, cutoff=0.8)
    return f" (did you mean '{close[0]}'?)" if close else ""


def snake(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower().replace("'", "")).strip("_")


def footnotes(text):
    """'¹ First note.<br>² Second note.' as {'¹': 'First note.', ...}."""
    notes = {}
    for part in re.split(r"<br\s*/?>", text or ""):
        part = part.strip()
        marker = "".join(char for char in part[:3] if char in SUPERSCRIPTS)
        if marker:
            notes[marker] = plain(part[len(marker):])
    return notes


def named_part(text):
    """'[Name](page.md), how it relates' as a name and a description."""
    link = re.match(r"\s*\[([^\]]+)\]\([^)]*\)\s*,?\s*(.*)", text)
    if link:
        name, description = link.group(1), link.group(2)
    else:
        name, _, description = text.rpartition(", ")
        if not name:
            name, description = text, ""
    row = {"name": plain(name)}
    if plain(description):
        row["description"] = plain(description)
    return row


def star(text):
    """'Praesepe, *"the Manger"*, the faint cluster': name, meaning, description."""
    meaning = re.search(r'\*"(.+?)"\*', text)
    if meaning:
        name, description = text[: meaning.start()], text[meaning.end():]
    else:
        name, _, description = text.partition(", ")
    result = {"name": plain(name).rstrip(",").strip()}
    if meaning:
        result["meaning"] = plain(meaning.group(1))
    description = plain(description).lstrip(",").strip()
    if description:
        result["description"] = description
    return result


def gallery(rows):
    """Photos in an HTML table: a row of <img> cells, then a row of <sub> captions."""
    if not rows:
        return None
    photos = []
    for index, row in enumerate(rows):
        for column, cell in enumerate(row):
            image = re.search(r"<img\b[^>]*>", cell)
            if not image:
                continue
            attributes = dict(re.findall(r'([\w-]+)="([^"]*)"', image.group(0)))
            photo = {key: clean(attributes[key]) for key in ("src", "alt") if key in attributes}
            below = rows[index + 1][column] if index + 1 < len(rows) and column < len(rows[index + 1]) else ""
            caption = re.search(r"<sub>(.*?)</sub>", below, re.S)
            if caption:
                photo["caption"] = markdown(caption.group(1))
            photos.append(photo)
    return photos


def date(text):
    """'October 6, 2026' as '2026-10-06'. Anything else is left for the check to report."""
    try:
        return datetime.strptime(text, "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError:
        return text
