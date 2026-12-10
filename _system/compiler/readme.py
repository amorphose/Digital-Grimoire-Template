"""Reads the groups a category's README.md sorts its pages into, for categories whose schema
asks for them with "x-readme-groups": true.

A group starts at a `###` heading or a bold full-width table row
(`<td colspan="3" align="center"><b>Distillates</b></td>`), and holds the category's pages
linked after it, in the order they first appear; a page linked twice in one group (as a
thumbnail and a title) counts once. Links with a `#heading` point into a page rather than
listing it, so they don't count. Groups with no pages are left out.

A page linked inside `<sub>...</sub>` within one table row (`<tr>` to `</tr>`), after the row's own page (like the
epithet hymns under Hymn to Dionysus in Rituals), is a variant of that page. It stays in the
group's entries, right after its page, and is also listed under it in the group's
"variants": {page id: [variant id, ...]}, which is there only when a group has some. A
variant whose row page sits in another group (a warning already) is left unnested.

Every README is read as GitHub shows it: `<!-- ... -->` comments (like the hidden examples in
a new grimoire's starter READMEs) are left out, and so are links to helper files such as
`_template.md`, which are never pages (the same rule that decides what a page is).
"""
import posixpath
import re

from body import Body, repo_path

HEADING = re.compile(r"^###\s+(.+?)\s*$")
GROUP_ROW = re.compile(r"<td[^>]*\bcolspan=\"\d+\"[^>]*>\s*<b>(.+?)</b>\s*</td>")
LINK = re.compile(r"<a\s[^>]*\bhref=\"([^\"]+)\"|\]\(([^)\s]+)\)")
ROW = re.compile(r"</?tr\b|</?sub>", re.I)  # where a table row or its small print opens or closes
TAGS = re.compile(r"<[^>]+>|[*_`]")
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)  # an unclosed comment hides the rest, as on GitHub


def visible(text):
    """A README's text without its HTML comments."""
    return COMMENT.sub("", text)


def helper(path):
    """True for a helper file or folder (a name starting with _ or .), never a page. path is
    already normalized, so a ./ or ../ in the link itself doesn't count."""
    return any(part.startswith(("_", ".")) for part in path.split("/"))


def read_groups(folder, text, pages):
    """folder: the category's folder ("alchemy"). pages: this category's page paths from the
    repo root -> entry id.

    Returns the groups, [{"name": ..., "entries": [id, ...], "variants": {id: [id, ...]}}, ...]
    in README order ("variants" only when the group has some), and the problems found: a link
    into the category that names no page, and a page in two groups.
    """
    text = visible(text)
    groups, current, problems = [], None, []
    home = {}  # entry id -> the first group it was listed in
    in_row, row_page, small = False, None, False  # inside <tr>; that row's own page; inside <sub>
    for line in text.splitlines():
        found = HEADING.match(line) or GROUP_ROW.search(line)
        if found:
            current = {"name": TAGS.sub("", found.group(1)).strip(), "entries": []}
            groups.append(current)
            in_row, row_page, small = False, None, False
            continue
        marks = sorted([(m.start(), m.group(0).lower()) for m in ROW.finditer(line)]
                       + [(m.start(), m) for m in LINK.finditer(line)], key=lambda mark: mark[0])
        for _, match in marks:
            if isinstance(match, str):
                if match in ("<tr", "</tr"):
                    in_row, row_page, small = match == "<tr", None, False
                else:
                    small = match == "<sub>"
                continue
            href = match.group(1) or match.group(2)
            if "://" in href or "#" in href or not href.endswith(".md"):
                continue
            target = posixpath.normpath(posixpath.join(folder, href))
            if posixpath.basename(target) == "README.md" or not target.startswith(folder + "/") \
                    or helper(target):
                continue  # another README, a page in another category, or a helper like _template.md
            if target not in pages:
                problems.append(f"links to {href}, which is not a page")
                continue
            if current is None:
                continue
            identifier = pages[target]
            # Only inside a table row: the first page outside <sub> is the row's own page, and a
            # page in its <sub> is a variant of it, if the row's page is in this group's entries.
            if in_row and not small and row_page is None:
                row_page = identifier
            parent = row_page if in_row and small and row_page in current["entries"] \
                and row_page != identifier else None
            if identifier in current["entries"]:
                continue
            if identifier in home:
                problems.append(f"lists {href} in both {home[identifier]} and {current['name']}")
                continue
            home[identifier] = current["name"]
            current["entries"].append(identifier)
            if parent:
                current.setdefault("variants", {}).setdefault(parent, []).append(identifier)
    return [group for group in groups if group["entries"]], problems


# Collections ------------------------------------------------------------------------------
#
# A category whose schema says "x-collections": true (only Texts) keeps some of its pages in
# collection folders, each with its own README.md. The category's README lists the
# collections in order, each with its cover image; a collection's README has a header (title,
# tagline, traditions, labeled rows like Date or Found, and an introduction) and an
# "In this grimoire" table listing its pages in order, each with a one-line note, sometimes
# under bold full-width group rows.

CONTENTS = "In this grimoire"
COVER = re.compile(r"<a\s[^>]*\bhref=\"([^\"]+/README\.md)\"[^>]*>\s*(<img\b[^>]*>)\s*</a>\s*"
                   r"(?:<sub><sup>(\d+)</sup></sub>)?")
FOOTNOTE = re.compile(r"<sup>(\d+)</sup>\s*(.*?)\s*(?=<br\s*/?>|<sup>|$)", re.S)
ATTRIBUTE = re.compile(r'([\w-]+)="([^"]*)"')


def read_collections(folder, root, pages):
    """folder: the category's folder ("texts"). root: the repo root (a Path). pages: this
    category's page paths from the repo root -> entry id.

    Returns {"collections": [...], "standalone": [id, ...]} in the category README's order, and
    the problems found. Each collection is {id, title, summary, traditions, fields, intro,
    image, contents, body}; contents is [{"name": group or None, "entries": [{id, note}, ...]}],
    and body is the README's other sections as prose blocks, like an entry's body.
    """
    from page import Page  # here, so readme.py stays importable on its own for groups
    import items

    problems = []
    readme = root / folder / "README.md"
    text = visible(readme.read_text(encoding="utf-8-sig")) if readme.is_file() else ""
    if not text:
        problems.append(f"{folder}/README.md is missing, so collections have no order")

    # The category README: collections (links to a folder's README) and loose pages, in order.
    order, standalone = [], []
    for match in LINK.finditer(text):
        href = match.group(1) or match.group(2)
        if "://" in href or "#" in href or not href.endswith(".md"):
            continue
        target = posixpath.normpath(posixpath.join(folder, href))
        if helper(target):
            continue  # _template.md, or a helper folder like _drafts/, is never a page or a collection
        if posixpath.basename(target) == "README.md":
            home = posixpath.dirname(target)
            if posixpath.dirname(home) == folder and home not in order:
                order.append(home)
        elif target in pages:
            identifier = pages[target]
            if posixpath.dirname(target) not in {posixpath.join(folder, "pages"), folder}:
                continue  # a page inside a collection; its collection lists it
            if identifier not in standalone:
                standalone.append(identifier)
        elif target.startswith(folder + "/"):
            problems.append(f"{folder}/README.md: links to {href}, which is not a page")

    captions = {}
    footnotes = re.findall(r"<sub>((?:(?!</sub>).)*<sup>\d+</sup>(?:(?!</sub>).)*)</sub>", text, re.S)
    for block in footnotes:
        for number, caption in FOOTNOTE.findall(block):
            captions[number] = items.markdown(caption)
    covers = {}
    for href, tag, number in COVER.findall(text):
        home = posixpath.normpath(posixpath.join(folder, posixpath.dirname(href)))
        if helper(home):
            continue  # the cover of a helper folder, which is never a collection
        attributes = dict(ATTRIBUTE.findall(tag))
        if "src" not in attributes or home in covers:
            continue
        image = {"src": posixpath.normpath(posixpath.join(folder, attributes["src"]))}
        if "alt" in attributes:
            image["alt"] = items.clean(attributes["alt"])
        if number and number in captions:
            image["caption"] = captions[number]
        if not (root / image["src"]).is_file():
            problems.append(f"{folder}/README.md: the cover {attributes['src']} is missing")
        covers[home] = image

    # Every folder holding pages is a collection, listed in the README or not.
    holders = sorted({posixpath.dirname(path) for path in pages} - {folder, posixpath.join(folder, "pages")})
    for home in holders:
        if home not in order:
            problems.append(f"{home}/: a collection not listed in {folder}/README.md; it goes last")
            order.append(home)

    collections = []
    for home in order:
        source = root / home / "README.md"
        if source.is_file():
            text = visible(source.read_text(encoding="utf-8-sig"))
        else:
            problems.append(f"{home}/README.md is missing, so its collection has only its folder name "
                            "and its texts in file order")
            text = ""
        collection, found = read_collection(home, text, pages, Page, items, has_readme=bool(text), root=root)
        problems.extend(f"{home}/README.md: {problem}" for problem in found)
        if home in covers:
            collection["image"] = covers[home]
        collections.append(collection)

    for path, identifier in sorted(pages.items()):
        home = posixpath.dirname(path)
        if home in {folder, posixpath.join(folder, "pages")} and identifier not in standalone:
            problems.append(f"{path}: a standalone text not listed in {folder}/README.md; it goes last")
            standalone.append(identifier)
    return {"collections": collections, "standalone": standalone}, problems


def read_collection(home, text, pages, Page, items, has_readme=True, root=None):
    """One collection's README: its header, and its pages in the order the README lists them.
    With no README, the collection is named after its folder and holds its pages in file order."""
    page = Page(text)
    title = page.title or posixpath.basename(home).replace("-", " ").title()
    collection = {"id": home, "title": title}
    if page.summary:
        collection["summary"] = items.markdown(page.summary)
    if page.traditions:
        collection["traditions"] = [{"name": part} for part in items.split_dots(page.traditions)]
    fields = [{"label": label, "items": items.parse_items(value)} for label, value in page.labels.items() if value]
    if fields:
        collection["fields"] = fields
    intro = header_paragraphs(text)
    if intro:
        collection["intro"] = intro

    problems, contents, listed = [], [], set()
    section = page.section(CONTENTS)
    group = None
    rows = []
    if section is not None:
        table = section.table()
        rows = section.html_table() or (table[1] if table else [])
    elif has_readme:
        problems.append(f"has no '### {CONTENTS}' table, so its texts have no order")
    for row in rows:
        cells = [cell for cell in row if cell.strip()]
        if not cells:
            continue
        if len(row) == 1 or (len(cells) == 1 and not LINK.search(cells[0])):
            group = {"name": items.plain(cells[0]), "entries": []}
            contents.append(group)
            continue
        found = LINK.search(row[0])
        if not found:
            continue
        href = found.group(1) or found.group(2)
        target = posixpath.normpath(posixpath.join(home, href))
        if helper(target):
            continue  # a link to a helper like ../_template.md
        if target not in pages:
            problems.append(f"lists {href}, which is not a page")
            continue
        if posixpath.dirname(target) != home:
            problems.append(f"lists {href} under {CONTENTS}, but it belongs to another collection; left out")
            continue
        identifier = pages[target]
        if identifier in listed:
            problems.append(f"lists {href} twice")
            continue
        listed.add(identifier)
        if group is None:
            group = {"name": None, "entries": []}
            contents.append(group)
        entry = {"id": identifier}
        note = items.markdown(" ".join(row[1:])) if len(row) > 1 else ""
        if note:
            entry["note"] = note
        group["entries"].append(entry)
    contents = [part for part in contents if part["entries"]]

    for path, identifier in sorted(pages.items()):
        if posixpath.dirname(path) == home and identifier not in listed:
            if has_readme:
                problems.append(f"does not list {posixpath.basename(path)} under {CONTENTS}; it goes last")
            if not contents or contents[-1]["name"] is not None:
                contents.append({"name": None, "entries": []})
            contents[-1]["entries"].append({"id": identifier})
    collection["contents"] = contents

    # Every other section below the header (codex inventories, related texts, key sources...)
    # becomes prose, in the same blocks as an entry's body, for the open book's later pages.
    if root is not None and text:
        from body import Body
        identity = {"id": home, "path": posixpath.join(home, "README.md"), "folder": home}
        reader = Body(page, identity, root, [{"heading": "*"}], {CONTENTS})
        body = reader.sections()
        problems.extend(reader.warnings)
        if body:
            collection["body"] = body
    return collection, problems


def header_paragraphs(text):
    """The plain paragraphs of a README's header (above the first ---): its introduction."""
    import items
    lines = text.replace("\r\n", "\n").split("\n")
    end = next((i for i, line in enumerate(lines) if line.strip() == "---"), len(lines))
    paragraphs, current = [], []
    for line in lines[:end] + [""]:
        stripped = line.strip()
        plain_line = stripped and not stripped.startswith(("#", "**", "<", "|", ">", "- ")) \
            and not re.fullmatch(r"\*[^*].*[^*]\*", stripped)
        if plain_line:
            current.append(stripped)
        elif current:
            paragraphs.append(items.markdown(" ".join(current)))
            current = []
    return paragraphs


# Whole READMEs ----------------------------------------------------------------------------
#
# A category whose schema says "x-readme": true gets its whole README.md: its header, its
# index (the pages in its "In this grimoire" table, each with its picture and its wording as
# written) and every other part of it as prose, in README order. A folder with no schema that
# holds such a category (like divination/, whose systems are tarot/ and numerology/) gets its
# README read the same way, its index listing its subcategories instead of pages.

IMAGE_TAG = re.compile(r"<img\b[^>]*>")
HTML_LINK = re.compile(r"<a\s[^>]*\bhref=\"([^\"]*)\"[^>]*>(.*?)</a>", re.S)
PLACE = "\x00contents\x00"  # stands where the index table was, until it becomes a "contents" block
BOLD_CELL = re.compile(r"<b>.*</b>|<strong>.*</strong>|\*\*.*\*\*", re.S)  # a group row: one wholly bold cell
HEADER_LEFTOVER = ("|", "- ", "* ", "> ", "<table", "<ul", "<ol", "<details", "<pre")


def read_readme(home, root, targets, categories, key="id", headings=False):
    """One README, whole. home: its folder ("divination/tarot"). root: the repo root (a Path).
    targets: the repo paths its index may link -> their ids: the category's pages (key "id"),
    or, for a parent folder, its subcategories' READMEs (key "category"). categories: every
    category folder, so a link to a category's README can point at that category. headings:
    the category's schema says "x-readme-headings": true, so an index set out under headings
    is split under them, one group per heading (see below).

    Returns {id, title, summary, traditions, fields, intro, image, index, columns, contents,
    body} (only what the README has) and the problems found.
    """
    from page import HEADING, Page
    import items

    problems = []
    source = root / home / "README.md"
    text = visible(source.read_text(encoding="utf-8-sig")) if source.is_file() else ""
    if not text:
        problems.append(f"{home}/README.md is missing, so its {'pages' if key == 'id' else 'parts'} "
                        "come in file order")
    page = Page(text)
    readme = {"id": home, "title": page.title or posixpath.basename(home).replace("-", " ").title()}
    if page.summary:
        readme["summary"] = items.markdown(page.summary)
    if page.traditions:
        readme["traditions"] = [{"name": part} for part in items.split_dots(page.traditions)]
    fields = [{"label": label, "items": items.parse_items(value)} for label, value in page.labels.items() if value]
    if fields:
        readme["fields"] = fields
    intro = header_paragraphs(text)
    if intro:
        readme["intro"] = intro

    identity = {"id": home, "path": posixpath.join(home, "README.md"), "folder": home}
    body = ReadmeBody(page, identity, root, [{"heading": "*"}], set(), categories)
    if page.image and page.image.get("src"):
        image = {"src": body.image_path(page.image["src"])}
        if page.image.get("alt"):
            image["alt"] = items.clean(page.image["alt"])
        if page.caption:
            image["caption"] = body.inline(re.sub(r"</?sub>", "", page.caption))
        readme["image"] = image

    lines = text.replace("\r\n", "\n").split("\n")
    divider = next((i for i, line in enumerate(lines) if line.strip() == "---"), len(lines))
    for line in lines[:divider]:
        if line.strip().startswith(HEADER_LEFTOVER):
            problems.append(f"the header line '{line.strip()[:40]}' is not carried (only the title, "
                            "tagline, traditions, labeled rows, paragraphs and one image are)")
    end = next((i for i in range(divider + 1, len(lines)) if HEADING.match(lines[i])), len(lines))
    lead = lines[divider + 1:end]  # anything between the header and the first heading

    # The index: the first table in "In this grimoire", or else the first table anywhere that
    # links one of the targets. It is read, then a "contents" block takes its place in the prose.
    places = [page.section(CONTENTS)] if page.section(CONTENTS) is not None else []
    places += [None] + [section for section in page.sections if section not in places]
    found = None
    for place in places:
        span_lines = lead if place is None else place.lines
        for start, stop, kind in table_spans(span_lines):
            rows, columns = table_rows(span_lines[start:stop], kind)
            if place is not None and place.heading == CONTENTS or any(
                    cell_targets(cell, home, targets) for row in rows for cell in row):
                found = (place, start, stop, rows, columns, kind)
                break
        if found:
            break

    # An index split under headings, for a schema with "x-readme-headings": true (Entities'
    # traditions): with no "In this grimoire" section, when the first index table sits in a
    # section, it and the first table linking pages in every other section at its level are the
    # index, each a group named after its heading, even when there is only one.
    split = []
    if headings and found and found[0] is not None and page.section(CONTENTS) is None:
        for section in page.sections:
            if section.level != found[0].level:
                continue
            for start, stop, kind in table_spans(section.lines):
                rows, columns = table_rows(section.lines[start:stop], kind)
                if any(cell_targets(cell, home, targets) for row in rows for cell in row):
                    split.append((section, start, stop, rows, columns, kind))
                    break

    contents, listed = [], []
    if split:
        rows, columns = [], split[0][4]
        for number, (place, start, stop, part_rows, part_columns, kind) in enumerate(split):
            if part_columns != columns:
                problems.append(f"the table under '{place.heading}' has other column headings than "
                                "the first, so only the first table's are carried")
            place.lines = place.lines[:start] + ["", PLACE + str(number), ""] + place.lines[stop:]
            rows.append([f"<b>{place.heading}</b>"])  # a group row named after the heading
            rows.extend(part_rows)
        found = True
        grid = any(len({tuple(cell_targets(cell, home, targets)[:1]) for cell in row
                        if cell_targets(cell, home, targets)}) > 1 for row in rows)
        readme["index"] = "grid" if grid else "rows"
        if columns:
            readme["columns"] = [body.inline(cell) for cell in columns]
        contents, listed = read_index(rows, grid, bool(columns), home, targets, key, body, problems)
        names = [items_plain(f"<b>{place.heading}</b>") for place, *_ in split]
    elif found:
        place, start, stop, rows, columns, kind = found
        span_lines = lead if place is None else place.lines
        replaced = span_lines[:start] + ["", PLACE, ""] + span_lines[stop:]
        if place is None:
            lead = replaced
        else:
            place.lines = replaced
        grid = any(len({tuple(cell_targets(cell, home, targets)[:1]) for cell in row
                        if cell_targets(cell, home, targets)}) > 1 for row in rows)
        readme["index"] = "grid" if grid else "rows"
        if columns:
            readme["columns"] = [body.inline(cell) for cell in columns]
        contents, listed = read_index(rows, grid, bool(columns), home, targets, key, body, problems)
    elif targets and text and key == "id":
        # A parent folder may link its subcategories some other way (Astrology's "See more"
        # line), so with no index table they come in folder order without a warning.
        problems.append(f"has no index table (### {CONTENTS}), so its pages come in file order")

    # A page linked in the index's own section but outside its table (Planets' line about Eris
    # under the grid) is left out of the index on purpose: it still goes last, with no warning.
    mentioned = set()
    if found:
        for place in [part[0] for part in split] if split else [found[0]]:
            for line in prose_lines(lead if place is None else place.lines):
                for _, target in _hrefs(line, home):
                    if target in targets:
                        mentioned.add(targets[target])

    for path, identifier in sorted(targets.items()):
        if identifier not in listed:
            if found and identifier not in mentioned:
                problems.append(f"does not list {posixpath.relpath(path, home)}; it goes last")
            if not contents or contents[-1]["name"] is not None:
                contents.append({"name": None, "entries": []})
            contents[-1]["entries"].append({key: identifier})
            listed.append(identifier)
    readme["contents"] = [group for group in contents if group["entries"]]

    sections = []
    lead_blocks = body.blocks(lead)
    if lead_blocks:
        sections.append({"level": 3, "blocks": lead_blocks})
    sections += body.sections()
    for section in sections:
        mark_contents(section, names if split else None)
    if sections:
        readme["body"] = sections
    problems.extend(body.warnings)
    return readme, problems


def subcategories(parent, categories):
    """A parent folder's index targets: the README of every category directly inside it,
    whether or not that category asks for its own README, so a link to one is never mistaken
    for a broken link. ({"divination/tarot/README.md": "divination/tarot", ...})"""
    return {f"{folder}/README.md": folder for folder in sorted(categories)
            if posixpath.dirname(folder) == parent}


def read_index(rows, grid, keep_empty, home, targets, key, body, problems):
    """The index table's items, in order: one per row, or one per cell in a grid (a table whose
    rows link several different pages). Returns the groups and the ids listed."""
    contents, listed, group = [], [], None
    for row in rows:
        cells = [cell for cell in row if cell.strip()]
        if not cells:
            continue
        if len(cells) == 1 and not LINK.search(cells[0]) and BOLD_CELL.fullmatch(cells[0].strip()):
            group = {"name": items_plain(cells[0]), "entries": []}
            contents.append(group)
            continue
        pieces = grid_pieces(cells, home, targets) if grid else [row]
        for piece in pieces:
            hits = [hit for cell in piece for hit in cell_targets(cell, home, targets)]
            missing = [href for cell in piece for href in cell_missing(cell, home, targets)]
            for href in missing:
                problems.append(f"links to {href}, which is not a "
                                f"{'page' if key == 'id' else 'subcategory'}")
            if not hits:
                if not missing and any(strip_tags(cell) for cell in piece):
                    problems.append(f"the index {'cell' if grid else 'row'} "
                                    f"'{strip_tags(' '.join(piece))[:40]}' links no "
                                    f"{'page' if key == 'id' else 'subcategory'}, so it is not carried")
                continue
            identifier = hits[0]
            if identifier in listed:
                problems.append(f"lists {identifier} twice; it stays in the first place")
                continue
            listed.append(identifier)
            item = {key: identifier}
            texts, notes = [], []
            for cell in piece:
                image, lines, small = cell_content(cell, body)
                if image and "image" not in item:
                    item["image"] = image
                if grid:
                    texts.extend(lines)
                elif lines or keep_empty:
                    texts.append("\n".join(lines))
                notes.extend(small)
            if texts:
                item["text"] = texts
            if notes:
                item["notes"] = notes
            if group is None:
                group = {"name": None, "entries": []}
                contents.append(group)
            group["entries"].append(item)
    for part in contents:
        if not part["entries"]:
            problems.append(f"the group '{part['name']}' lists no {'pages' if key == 'id' else 'subcategories'}, "
                            "so it is not carried")
    return contents, listed


class ReadmeBody(Body):
    """A README's prose, read like an entry's body, with two more link rules: a link to a
    category's README points at the category ("grimoire:divination/tarot"), and a link to a
    helper file like _template.md keeps only its words, since a helper is never a page."""

    def __init__(self, page, identity, root, prose, used, categories):
        super().__init__(page, identity, root, prose, used)
        self.categories = set(categories)

    def _link(self, match):
        bang, label, target = match.groups()
        if not bang and not re.match(r"^[a-z]+:", target) and not target.startswith("#"):
            path = repo_path(self.here, target.partition("#")[0])
            if posixpath.basename(path) == "README.md" and posixpath.dirname(path) in self.categories:
                return f"[{label}](grimoire:{posixpath.dirname(path)})"
            if helper(path):
                return label
        return super()._link(match)


def grid_pieces(cells, home, targets):
    """A grid row's items: each cell, or a run of side-by-side cells that link the same page
    (a name cell next to its picture cell, as in the Entities README), together."""
    pieces, last = [], None
    for cell in cells:
        first = cell_targets(cell, home, targets)[:1]
        if pieces and first and first == last:
            pieces[-1].append(cell)
        else:
            pieces.append([cell])
        last = first
    return pieces


def prose_lines(lines):
    """These lines without their tables and fenced code blocks: only the running text."""
    fenced, kept = False, []
    for line in lines:
        if line.strip().startswith(("```", "~~~")):
            fenced = not fenced
            kept.append("")
        else:
            kept.append("" if fenced else line)
    for start, stop, _ in table_spans(kept):
        kept[start:stop] = [""] * (stop - start)
    return kept


def table_spans(lines):
    """Where each table in these lines starts and stops: (start, stop, "html" or "pipe")."""
    spans, index = [], 0
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("<table"):
            stop = index
            while "</table>" not in lines[stop] and stop + 1 < len(lines):
                stop += 1
            spans.append((index, stop + 1, "html"))
            index = stop + 1
        elif stripped.startswith("|"):
            stop = index
            while stop < len(lines) and lines[stop].strip().startswith("|"):
                stop += 1
            spans.append((index, stop, "pipe"))
            index = stop
        else:
            index += 1
    return spans


def table_rows(lines, kind):
    """A table's rows of cells (inner HTML or markdown), and its column headings if it has any:
    a pipe table's header row when it isn't blank, or an HTML table's first row of <th> cells."""
    from page import _TableParser, _cells
    if kind == "pipe":
        rows = [_cells(line) for line in lines]
        header = rows[0] if rows else []
        return rows[2:], (header if any(cell.strip() for cell in header) else None)
    text = "\n".join(lines)
    parser = _TableParser()
    parser.feed(text)
    rows = parser.rows
    first = re.search(r"<tr\b.*?</tr>", text, re.S)
    if rows and first and "<th" in first.group(0) and "<td" not in first.group(0):
        return rows[1:], rows[0]
    return rows, None


def _hrefs(cell, home):
    for match in LINK.finditer(cell):
        href = match.group(1) or match.group(2)
        if "://" in href or "#" in href or not href.endswith(".md"):
            continue
        yield href, posixpath.normpath(posixpath.join(home, href))


def cell_targets(cell, home, targets):
    """The ids of the targets a cell links, in order, each once."""
    found = []
    for _, target in _hrefs(cell, home):
        if target in targets and targets[target] not in found:
            found.append(targets[target])
    return found


def cell_missing(cell, home, targets):
    """Links in a cell into this folder that name no target (and aren't helpers)."""
    for href, target in _hrefs(cell, home):
        if target.startswith(home + "/") and target not in targets and not helper(target) \
                and not (posixpath.basename(target) == "README.md" and posixpath.dirname(target) == home):
            yield href


def cell_content(cell, body):
    """One cell as (image, lines, notes): its first picture, its lines of text as markdown
    (split at <br> in HTML), and the lines that are wholly small print (<sub>)."""
    def unwrap(match):
        inner = match.group(2).strip()
        if IMAGE_TAG.fullmatch(inner):
            return inner  # a link around a picture only: the item links its page already
        return f"[{match.group(2)}]({match.group(1)})"
    cell = HTML_LINK.sub(unwrap, cell)
    image = None
    tag = IMAGE_TAG.search(cell)
    if tag:
        block = body.image(tag.group(0))
        image = {key: block[key] for key in ("src", "alt") if key in block}
        cell = cell.replace(tag.group(0), "", 1)
    # A heading tag in a cell (the Houses README's big numerals) reads as bold, on a line of its own.
    cell = re.sub(r"<(h[1-6])\b[^>]*>(.*?)</\1>",
                  lambda match: f"<br>**{match.group(2).strip()}**<br>" if match.group(2).strip() else "<br>",
                  cell, flags=re.S)
    lines, notes = [], []
    for part in re.split(r"<br\s*/?>|</?(?:p|div)\b[^>]*>", cell):
        part = re.sub(r"\s+", " ", part).strip()
        if not part:
            continue
        small = re.fullmatch(r"<sub>(.*)</sub>", part, re.S)
        if small:
            notes.append(body.inline(small.group(1)))
        else:
            lines.append(body.inline(part))
    return image, [line for line in lines if line], [note for note in notes if note]


def strip_tags(text):
    return re.sub(r"\s+", " ", TAGS.sub("", text)).strip()


def items_plain(text):
    import items
    return items.plain(text)


def mark_contents(section, names=None):
    """Turn the placeholder paragraph back into a "contents" block, wherever it landed. With
    names (an index split under headings), each table's placeholder becomes a "contents" block
    naming its group: {"type": "contents", "group": "Gnostic"}."""
    def block_for(block):
        if block.get("type") != "paragraph" or not str(block.get("text", "")).startswith(PLACE):
            return block
        number = block["text"][len(PLACE):]
        if names is not None and number.isdigit() and int(number) < len(names):
            return {"type": "contents", "group": names[int(number)]}
        return {"type": "contents"} if number == "" else block
    for holder in [section] + section.get("subsections", []):
        if "blocks" in holder:
            holder["blocks"] = [block_for(block) for block in holder["blocks"]]
