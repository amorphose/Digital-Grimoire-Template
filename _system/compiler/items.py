"""Small text helpers: turning page markdown into plain text, and · lists into items."""
import html
import re

MODERN = "✦"  # ✦


def clean(text):
    """Tidy spacing and HTML entities, keeping markdown as written."""
    text = text.replace("&nbsp;", " ")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def plain(text):
    """Plain text: no bold, italics, links or HTML tags."""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("**", "")
    text = re.sub(r"(?<![\w*])\*(?=\S)|(?<=\S)\*(?![\w*])", "", text)
    return clean(text)


def markdown(text):
    """Markdown kept as written (italics mark titles), without wrapping HTML tags."""
    return clean(re.sub(r"</?sub>", "", text))


def split_dots(text):
    """Split 'a · b · c' into parts, leaving any · inside brackets alone."""
    parts, depth, current = [], 0, ""
    for char in text.replace("&nbsp;", " "):
        if char in "([":
            depth += 1
        elif char in ")]" and depth:
            depth -= 1
        if char == "·" and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    parts.append(current)
    return [part.strip() for part in parts if part.strip()]


def take_modern(text):
    """Remove a ✦ mark and say whether one was there."""
    if MODERN in text:
        return text.replace(MODERN, " "), True
    return text, False


def parse_item(text):
    """One item of a · list: name, *(qualifier)*, — note, and ✦ for modern."""
    text, modern = take_modern(text)
    item = {}
    qualifier = re.search(r"\*\((.+?)\)\*", text)
    if qualifier:
        text = text[: qualifier.start()] + text[qualifier.end():]
    name, dash, note = text.partition(" — ")
    item["name"] = plain(name)
    if qualifier:
        item["qualifier"] = plain(qualifier.group(1))
    if dash and plain(note):
        item["note"] = plain(note)
    if modern:
        item["modern"] = True
    return item


def parse_items(text):
    return [item for item in map(parse_item, split_dots(text)) if item["name"]]


def parse_citations(text):
    """A · list of sources, each kept as markdown."""
    citations = []
    for part in split_dots(text):
        part, modern = take_modern(part)
        citation = {"text": markdown(part)}
        if modern:
            citation["modern"] = True
        if citation["text"]:
            citations.append(citation)
    return citations
