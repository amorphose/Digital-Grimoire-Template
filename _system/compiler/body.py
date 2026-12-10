"""Turns a page's prose sections into blocks the decoder can lay out.

A section becomes {heading, level, anchor, blocks}, plus:
  personal     when the schema marks the section as the owner's own (Notes)
  range        a text part's line range, taken from the page's Contents list
  links        on a text's Contents section: the list's links in order, as {text, anchor}
  original     the original-language text (a Greek or Coptic fold-out in the section,
               or a ### Greek / ### Coptic section right after it)
  subsections  the #### headings inside it (placement notes, numerology readings)

Blocks are paragraph, list, verse, quote, table, image, note, collapsible and original. Their text
keeps its markdown (italics, bold, links); links to other pages point at entry ids
("grimoire:texts/orphic-gold-tablets/hipponion"), links within the page stay "#anchor".
"""
import html
import posixpath
import re
from pathlib import Path

from page import _TableParser, _cells

LANGUAGES = ("Greek", "Coptic", "Latin", "Hebrew", "Aramaic", "Syriac", "Demotic",
             "Egyptian", "Arabic")
SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio",
         "Sagittarius", "Capricorn", "Aquarius", "Pisces")
LIST_ITEM = re.compile(r"^(\d+\.|[-*]) +(.*)$")
LINE_NUMBER = re.compile(r"^(?:<sup>([^<]+)</sup>|(\d+[a-z]?)(?=\s))\s*")
MARKER = re.compile(r"<sup>([IVXLC]*\s?\d+(?:\.\d+)?[a-z]?)</sup>\s*")
LINK = re.compile(r"(!?)\[((?:[^\]\[]|\[[^\]]*\])*)\]\(([^)\s]+)\)")
ORDINAL = re.compile(r"(\d+)(?:st|nd|rd|th)\b")


def anchor(heading):
    """The anchor GitHub gives a heading: '1. The vision' is '1-the-vision'."""
    text = re.sub(r"<[^>]+>", "", html.unescape(heading.replace("&nbsp;", " "))).lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


class Body:
    def __init__(self, page, identity, root, prose, used_sections):
        self.page = page
        self.identity = identity
        self.root = Path(root)
        self.folder = identity["folder"]
        self.here = posixpath.dirname(identity["path"])
        self.prose = {entry["heading"]: entry for entry in prose}
        self.used = used_sections
        self.links = []       # (target id, anchor or None) for compile.py to check
        self.images = []      # repo paths of every image the body shows
        self.warnings = []

    def anchors(self):
        """Every anchor on the page that a link can point at."""
        found = set()
        for section in self.page.sections:
            found.add(anchor(section.heading))
            for line in section.lines:
                match = re.match(r"^#{4,6} +(.+?)\s*$", line)
                if match:
                    found.add(anchor(match.group(1)))
        return found

    # ----- sections -----------------------------------------------------------------

    def sections(self):
        ranges, contents, links = self._contents()
        result = []
        for section in self.page.sections:
            heading = section.heading
            if heading in self.used:
                continue
            if heading not in self.prose and "*" not in self.prose:
                continue
            if heading in LANGUAGES and result and "original" not in result[-1]:
                original = self._original(heading, None, section.lines)
                if original:
                    del original["type"]
                    result[-1]["original"] = original
                continue
            if heading == "Contents" and contents is not None:
                lines = contents
            else:
                lines = section.lines
            entry = {"heading": heading, "level": section.level, "anchor": anchor(heading)}
            if self.prose.get(heading, {}).get("personal"):
                entry["personal"] = True
            if anchor(heading) in ranges:
                entry["range"] = ranges[anchor(heading)]
            if heading == "Contents" and links:
                entry["links"] = links
            texts = self.folder == "texts" and heading not in ("Notes", "Contents")
            blocks, subsections, originals = self._section_blocks(lines, texts)
            if blocks:
                entry["blocks"] = blocks
            if subsections:
                entry["subsections"] = subsections
            if originals:
                entry["original"] = originals[0]
            if blocks or subsections or originals or entry.get("links"):
                result.append(entry)
        return result

    def _contents(self):
        """Ranges by part anchor from the Contents list, Contents minus that list, and the
        list's links in order ({text, anchor}), so a reader can follow the page's own Contents
        (the Gospel of Thomas links 8 places, not each of its 116 parts)."""
        section = self.page.section("Contents")
        if self.folder != "texts" or section is None:
            return {}, None, []
        ranges, kept, found_links = {}, [], []
        for line in section.lines:
            item = LIST_ITEM.match(line.strip())
            links = re.findall(r"\]\(#([^)]+)\)", line)
            if links and (item or line.strip().startswith("[")):
                found = re.search(r"\)\s*·\s*([^·\[]+?)\s*$", line)
                if item and found and len(links) == 1:
                    ranges[links[0]] = found.group(1).strip()
                for match in LINK.finditer(line):
                    if not match.group(1) and match.group(3).startswith("#"):
                        found_links.append({"text": self.inline(match.group(2)), "anchor": match.group(3)[1:]})
                        self.links.append((self.identity["id"], match.group(3)[1:]))
                continue
            kept.append(line)
        return ranges, kept, found_links

    def _section_blocks(self, lines, texts):
        """Blocks before the first ####, then one subsection per #### heading."""
        top_lines, subsections = [], []
        current = top_lines
        heads = []
        for line in lines:
            match = re.match(r"^#### +(.+?)\s*$", line)
            if match:
                heads.append(match.group(1))
                current = []
                subsections.append(current)
            else:
                current.append(line)
        originals = []
        blocks = self.blocks(top_lines, texts, originals)
        subs = []
        for heading, sub_lines in zip(heads, subsections):
            sub = {"heading": html.unescape(heading), "level": 4, "anchor": anchor(heading)}
            sub.update(self._tags(sub["heading"]))
            sub_blocks = self.blocks(sub_lines, texts, originals)
            if sub_blocks:
                sub["blocks"] = sub_blocks
            subs.append(sub)
        return blocks, subs, originals

    def _tags(self, heading):
        """What a #### heading is about: a chart placement or a numerology number."""
        if self.folder == "astrology/signs":
            person = None
            text = heading
            if text.startswith("Lover's "):
                person, text = "lover", text[len("Lover's "):]
            match = re.fullmatch(r"(.+) in (\w+)", text) or re.fullmatch(r"(\w+) (Rising|Midheaven)", text)
            if match:
                if match.group(2) in ("Rising", "Midheaven"):
                    placement = {"body": match.group(2), "sign": match.group(1)}
                else:
                    placement = {"body": match.group(1), "sign": match.group(2)}
                if placement["sign"] in SIGNS:
                    if person:
                        placement["person"] = person
                    return {"placement": placement}
            self.warnings.append(f"placement heading '{heading}' was not understood")
        if self.folder == "astrology/houses":
            match = re.fullmatch(r"(.+) Ruling the (\d+)(?:st|nd|rd|th)", heading)
            if match:
                return {"placement": {"body": match.group(1), "rules": int(match.group(2))}}
            self.warnings.append(f"placement heading '{heading}' was not understood")
        if self.folder == "divination/numerology":
            match = re.search(r"—\s*(\d+)\s*$", heading)
            if match:
                return {"number": int(match.group(1))}
        return {}

    # ----- blocks ---------------------------------------------------------------------

    def blocks(self, lines, texts=False, originals=None):
        blocks, index, paragraph = [], 0, []

        def flush():
            if paragraph:
                blocks.append(self.paragraph(paragraph, texts))
                paragraph.clear()

        while index < len(lines):
            line = lines[index]
            stripped = line.strip()
            if not stripped or stripped == "---" or re.fullmatch(r"</?div[^>]*>", stripped):
                flush()
                index += 1
            elif stripped.startswith("<details"):
                flush()
                end = self._details_end(lines, index)
                block = self.details(lines[index:end + 1], texts)
                if block and block.get("type") == "original" and originals == []:
                    # The section's first original travels with it as its "original".
                    # Any other one (a second fold-out, or one nested inside another
                    # fold-out or a quote) stays where it is as an "original" block.
                    del block["type"]
                    originals.append(block)
                elif block:
                    blocks.append(block)
                index = end + 1
            elif stripped.startswith("<table"):
                flush()
                end = index
                while "</table>" not in lines[end] and end + 1 < len(lines):
                    end += 1
                blocks.append(self.html_table("\n".join(lines[index:end + 1])))
                index = end + 1
            elif stripped.startswith("|"):
                flush()
                end = index
                while end < len(lines) and lines[end].strip().startswith("|"):
                    end += 1
                blocks.append(self.table(lines[index:end]))
                index = end
            elif stripped.startswith("<img"):
                flush()
                blocks.append(self.image(stripped))
                index += 1
            elif stripped.startswith("<sub>"):
                flush()
                end = index
                while "</sub>" not in lines[end] and end + 1 < len(lines):
                    end += 1
                note = self.note(" ".join(l.strip() for l in lines[index:end + 1]))
                previous = blocks[-1] if blocks else None
                if previous and previous["type"] == "image" and "caption" not in previous:
                    previous["caption"] = note["text"]
                else:
                    blocks.append(note)
                index = end + 1
            elif stripped.startswith(">"):
                flush()
                end = index
                while end < len(lines) and lines[end].strip().startswith(">"):
                    end += 1
                blocks.extend(self.quote(lines[index:end], texts))
                index = end
            elif LIST_ITEM.match(line):
                flush()
                end = index
                items = []
                while end < len(lines):
                    current = lines[end]
                    item = LIST_ITEM.match(current)
                    if item:
                        items.append({"ordered": item.group(1)[0].isdigit(), "parts": [[item.group(2)]]})
                    elif current.startswith(("  ", "\t")) and current.strip():
                        items[-1]["parts"][-1].append(current.strip())
                    elif not current.strip():
                        following = next((l for l in lines[end + 1:] if l.strip()), "")
                        if following.startswith(("  ", "\t")) and not LIST_ITEM.match(following):
                            items[-1]["parts"].append([])
                        elif not LIST_ITEM.match(following):
                            break
                    else:
                        break
                    end += 1
                blocks.append({
                    "type": "list", "ordered": items[0]["ordered"],
                    "items": ["\n\n".join(self.inline(" ".join(part)) for part in item["parts"] if part)
                              for item in items]})
                index = end
            else:
                paragraph.append(line)
                index += 1
        flush()
        return blocks

    def paragraph(self, lines, texts):
        joined = []
        for l in lines:  # a trailing \ is a line break; other line ends are spaces
            hard = l.rstrip().endswith("\\")
            joined.append(re.sub(r"\\$", "", l.strip()) + ("\n" if hard else " "))
        text = "".join(joined).strip()
        if texts and MARKER.search(text):
            return {"type": "paragraph", "segments": self.segments(text)}
        return {"type": "paragraph", "text": self.inline(text)}

    def segments(self, text):
        """'<sup>1.1</sup> words <sup>1.5</sup> more' as [{n, text}, ...]."""
        pieces = MARKER.split(text)
        segments = []
        if pieces[0].strip():
            segments.append({"text": self.inline(pieces[0])})
        for number, words in zip(pieces[1::2], pieces[2::2]):
            segment = {"n": number.strip()}
            if self.inline(words):
                segment["text"] = self.inline(words)
            segments.append(segment)
        return segments

    def quote(self, lines, texts):
        """A > block: verse when its lines are numbered or broken with \\, else a quote."""
        inner = [re.sub(r"^\s*> ?", "", line) for line in lines]
        is_verse = any(l.rstrip().endswith("\\") or LINE_NUMBER.match(l.strip())
                       for l in inner if l.strip())
        if not is_verse:
            blocks = self.blocks(inner, texts)
            return [{"type": "quote", "blocks": blocks}] if blocks else []
        stanzas, current = [], []
        for line in inner + [""]:
            if not line.strip():
                if current:
                    stanzas.append({"type": "verse", "lines": current})
                    current = []
                continue
            text = re.sub(r"\\\s*$", "", line.strip())
            entry = {}
            number = LINE_NUMBER.match(text)
            if number:
                entry["n"] = (number.group(1) or number.group(2)).strip()
                text = text[number.end():]
            entry["text"] = self.inline(text)
            current.append(entry)
        return stanzas

    def details(self, lines, texts):
        text = "\n".join(lines)
        summary = re.search(r"<summary>(.*?)</summary>", text, re.S)
        label = re.sub(r"<[^>]+>", "", summary.group(1)).strip() if summary else ""
        label = html.unescape(label.replace("&nbsp;", " "))
        body = re.sub(r"^\s*<details>\s*", "", text)
        body = re.sub(r"<summary>.*?</summary>", "", body, count=1, flags=re.S)
        body = re.sub(r"</details>\s*$", "", body.rstrip())
        inner = body.split("\n")
        language, _, span = (part.strip() for part in label.partition("·"))
        if language in LANGUAGES:
            return self._original(language, span or None, inner, texts)
        blocks = self.blocks(inner, texts)
        block = {"type": "collapsible", "label": label}
        if label.lower() == "in my chart":
            block["chart"] = True
        if label.lower() == "calculation":
            block["calculation"] = True
        if blocks:
            block["blocks"] = blocks
        return block

    def _original(self, language, span, lines, texts=True):
        blocks = self.blocks(lines, texts)
        if not blocks:
            return None
        original = {"type": "original", "language": language}
        if span:
            original["range"] = span
        original["blocks"] = blocks
        return original

    @staticmethod
    def _details_end(lines, start):
        depth = 0
        for index in range(start, len(lines)):
            depth += lines[index].count("<details") - lines[index].count("</details>")
            if depth <= 0:
                return index
        return len(lines) - 1

    def table(self, lines):
        rows = [_cells(line) for line in lines]
        header = rows[0] if any(rows[0]) else None
        body = [row for row in rows[2:]]
        block = {"type": "table"}
        if header:
            block["header"] = [self.inline(cell) for cell in header]
        block["rows"] = [[self.inline(cell) for cell in row] for row in body]
        return block

    def html_table(self, text):
        parser = _TableParser()
        parser.feed(text)
        return {"type": "table", "rows": [[self.inline(cell) for cell in row] for row in parser.rows]}

    def image(self, tag):
        attributes = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        block = {"type": "image", "src": self.image_path(html.unescape(attributes.get("src", "")))}
        if attributes.get("alt"):
            block["alt"] = html.unescape(attributes["alt"])
        return block

    def image_path(self, src):
        path = repo_path(self.here, src)
        self.images.append(path)
        if not (self.root / path).exists():
            self.warnings.append(f"image '{src}' was not found at {path}")
        return path

    def note(self, text):
        text = re.sub(r"</?sub>", "", text).strip()
        block = {"type": "note"}
        marker = re.match(r"<sup>(\w+)</sup>\s*", text)
        if marker:
            block["marker"] = marker.group(1)
            text = text[marker.end():]
        block["text"] = self.inline(text)
        return block

    # ----- inline text ----------------------------------------------------------------

    def inline(self, text):
        text = text.replace("&nbsp;", " ")
        text = re.sub(r"</?(i|em)>", "*", text)
        text = re.sub(r"</?(b|strong)>", "**", text)
        text = re.sub(r"<br\s*/?>", "\n", text)
        text = LINK.sub(self._link, text)  # &lt; and &gt; stay as written: editors' brackets
        text = re.sub(r"[ \t]+", " ", text)
        return re.sub(r" *\n *", "\n", text).strip()

    def _link(self, match):
        bang, label, target = match.groups()
        if bang or re.match(r"^[a-z]+:", target) or target.startswith("#"):
            if target.startswith("#"):
                self.links.append((self.identity["id"], target[1:]))
            return match.group(0)
        file, _, fragment = target.partition("#")
        path = repo_path(self.here, file)
        if not path.endswith(".md") or posixpath.basename(path) == "README.md":
            return match.group(0)
        if not (self.root / path).exists():
            self.warnings.append(f"link to '{target}' points at a page that does not exist")
            return match.group(0)
        identifier = "/".join(part for part in path[:-3].split("/") if part != "pages")
        self.links.append((identifier, fragment or None))
        return f"[{label}](grimoire:{identifier}{'#' + fragment if fragment else ''})"


def repo_path(here, src):
    return posixpath.normpath(posixpath.join(here, src)) if not src.startswith("/") else src.lstrip("/")

