"""Reads one markdown page into its parts, without knowing anything about schemas.

The header is everything above the first --- divider; the body is everything below it.
"""
import html
import re
from html.parser import HTMLParser

TEXT_SELECTOR = "︎"
HEADING = re.compile(r"^(#{2,3}) +(.+?)\s*$")
LABEL = re.compile(r"\*\*([^*]+)\*\*")


class Section:
    """One ## or ### section of the body."""

    def __init__(self, heading, level):
        self.heading = heading
        self.level = level
        self.lines = []

    def table(self):
        """The first pipe table as (header cells, rows); header is None when it is blank."""
        rows = []
        for line in self.lines:
            stripped = line.strip()
            if stripped.startswith("|"):
                rows.append(_cells(stripped))
            elif rows:
                break
        if len(rows) < 2:
            return None
        header = rows[0] if any(cell for cell in rows[0]) else None
        return header, rows[2:]

    def html_table(self):
        """The rows of an HTML <table>, each cell as its inner HTML."""
        text = "\n".join(self.lines)
        match = re.search(r"<table.*?</table>", text, re.S)
        if not match:
            return None
        parser = _TableParser()
        parser.feed(match.group(0))
        return parser.rows

    def footnote(self):
        """The first <sub> line in the section."""
        match = re.search(r"<sub>(.*?)</sub>", "\n".join(self.lines), re.S)
        return match.group(1).strip() if match else None

    def list_text(self):
        """The first paragraph of ordinary text (the · list of a list section)."""
        paragraph = []
        for line in self.lines:
            stripped = line.strip()
            if not stripped:
                if paragraph:
                    break
                continue
            if stripped.startswith(("|", "<", "#", ">", "- ")) or stripped == "---":
                if paragraph:
                    break
                continue
            paragraph.append(stripped)
        return " ".join(paragraph)


class Page:
    def __init__(self, text):
        lines = text.replace("\r\n", "\n").split("\n")
        divider = next((i for i, line in enumerate(lines) if line.strip() == "---"), len(lines))
        self.title = self.glyph = self.subtitle = self.summary = None
        self.traditions = self.caption = self.image = None
        self.labels = {}  # header label -> its text, in page order
        self._read_header(lines[:divider])
        self.sections = self._read_body(lines[divider + 1:])

    def section(self, heading):
        for section in self.sections:
            if section.heading == heading:
                return section
        return None

    def _read_header(self, lines):
        text = "\n".join(lines).replace("&nbsp;", " ")
        image = re.search(r"<img\b[^>]*>", text)
        if image:
            attributes = dict(re.findall(r'([\w-]+)="([^"]*)"', image.group(0)))
            self.image = {key: html.unescape(attributes[key]) for key in ("src", "alt") if key in attributes}
        caption = re.search(r"<sub>(.*?)</sub>", text, re.S)
        if caption:
            self.caption = caption.group(1).strip()
        for line in re.split(r"\n|<br\s*/?>", text):
            line = line.strip()
            if line.startswith("# "):
                self._read_title(line[2:].strip())
            elif line.startswith("### "):
                self.subtitle = line[4:].strip()
            elif line.startswith("**"):
                self._read_bold_line(line)
            elif re.fullmatch(r"\*[^*].*[^*]\*", line):
                self.traditions = line[1:-1]

    def _read_title(self, text):
        text = text.replace(TEXT_SELECTOR, "").strip()
        words = text.split()
        if len(words) > 1 and not any(char.isalnum() for char in words[-1]):
            self.glyph = words[-1]
            text = " ".join(words[:-1])
        self.title = text

    def _read_bold_line(self, line):
        whole = re.fullmatch(r"\*\*([^*]+)\*\*", line)
        if whole:
            self.summary = whole.group(1).strip()
            return
        # One or more "**Label** text" parts, separated by · when they share a line.
        starts = [match for match in LABEL.finditer(line)
                  if match.start() == 0 or re.search(r"·\s*$", line[: match.start()])]
        for index, match in enumerate(starts):
            end = starts[index + 1].start() if index + 1 < len(starts) else len(line)
            value = re.sub(r"\s*·\s*$", "", line[match.end(): end]).strip()
            self.labels[match.group(1).strip()] = value

    def _read_body(self, lines):
        sections, current, fenced = [], None, False
        for line in lines:
            if line.strip().startswith("```"):
                fenced = not fenced
            match = None if fenced else HEADING.match(line)
            if match:
                current = Section(_heading_text(match.group(2)), len(match.group(1)))
                sections.append(current)
            elif current is not None:
                current.lines.append(line)
        return sections


def _heading_text(text):
    text = re.sub(r"<[^>]+>", "", text.replace("&nbsp;", " "))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _cells(row):
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [cell.replace("\\|", "|").strip() for cell in re.split(r"(?<!\\)\|", row)]


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.rows, self._cell = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self._cell = ""
        elif self._cell is not None:
            self._cell += self.get_starttag_text()

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self.rows[-1].append(self._cell.strip())
            self._cell = None
        elif self._cell is not None:
            self._cell += f"</{tag}>"

    def handle_data(self, data):
        if self._cell is not None:
            self._cell += data

    def handle_entityref(self, name):
        if self._cell is not None:
            self._cell += f"&{name};"

    def handle_charref(self, name):
        if self._cell is not None:
            self._cell += f"&#{name};"
