"""Fills in ref wherever a name on one page has a page of its own.

Names are looked up in an index built from the pages themselves, never from a hand-kept
list. A name is matched, in this order, against:

  1. a page's title;
  2. its title without a leading "The", its "Also called" names, and two category rules:
     a planet's subtitle meaning (Luna's "the Moon" gives Moon) and a house's number
     ("12th house" for The Twelfth House).

Only fields that name things are linked, and only to the kinds of page the field expects
(see FIELDS): a Tarot row links to tarot pages, Related figures to entities. A name that
still fits more than one page is reported as ambiguous and left without a ref.

Two checks follow the linking. invoked_on_both_sides() warns when an entity's Invoked in and
a rite's Offered to (or a spell's Called on) disagree. unlisted_mentions() reports texts that
name an entity in their translation but are missing from its Referenced in; that is only a
report, because a name can mean someone else (Hermes in the Corpus Hermeticum is Trismegistus).
"""
import re
from collections import defaultdict

# field name -> the only categories its names may link to
FIELDS = {
    "tarot": ["divination/tarot"],
    "symbols": ["symbols"],
    "materials": ["materials", "alchemy"], "metal": ["materials"], "stones": ["materials"],
    "plants": ["materials", "symbols"], "animals": ["symbols"], "offerings": ["materials"],
    "made_from": ["materials", "alchemy"],
    "astrology": ["astrology"], "ruler": ["astrology"], "modern_ruler": ["astrology"],
    "rules": ["astrology"], "exaltation": ["astrology"], "detriment": ["astrology"],
    "fall": ["astrology"], "joy": ["astrology"], "natural_sign": ["astrology"],
    "bodies": ["astrology"],
    "offered_to": ["entities"], "called_on": ["entities"], "attributed_to": ["entities"],
    "associated_with": ["entities"], "related_figures": ["entities"], "members": ["entities"],
    "themes": ["entities"],
    "appears_in": ["entities", "divination/tarot", "texts", "astrology/signs"],
    "used_in": ["spells", "rituals", "alchemy"],
    "invoked_in": ["rituals", "spells"], "referenced_in": ["texts"],
    "part_of": ["texts"], "related": ["texts"],
}
KINDS = {"spells": "spell", "rituals": "ritual", "alchemy": "alchemy"}


def normal(name):
    name = re.sub(r"[^\w\s'-]", " ", name.casefold().replace("’", "'"))
    return re.sub(r"\s+", " ", name).strip()


def without_the(name):
    return name[4:] if name.startswith("the ") else name


def ordinal(number):
    suffix = "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


class Index:
    def __init__(self, entries):
        """entries: {id: (folder, entry)} for every page in the grimoire."""
        self.titles = defaultdict(set)
        self.others = defaultdict(set)
        for entry_id, (folder, entry) in entries.items():
            title = normal(entry.get("title", ""))
            if not title:
                continue
            self.titles[title].add(entry_id)
            self.others[without_the(title)].add(entry_id)
            for alias in entry.get("also_called", []):
                self.others[without_the(normal(alias["name"]))].add(entry_id)
            if folder == "astrology/planets":
                for meaning in entry.get("subtitle", {}).get("meanings", []):
                    self.others[without_the(normal(meaning))].add(entry_id)
            if folder == "astrology/houses" and "number" in entry:
                self.others[f"{ordinal(entry['number'])} house"].add(entry_id)

    def find(self, name, field, own_id):
        """Returns (id, None), (None, None) when no page fits, or (None, candidates)."""
        name = normal(name)

        def preferred(found):
            return {entry_id for entry_id in found
                    if any(entry_id.startswith(category + "/") for category in FIELDS[field])}

        # Only the kind of page the field expects can be linked, so the figure Death is
        # not sent to the tarot card, nor a symbol called "Hearth" to the planet Vesta.
        titled = preferred(self.titles.get(name, set()) - {own_id})
        other = preferred((self.others.get(name, set())
                           | self.others.get(without_the(name), set())) - {own_id})
        for found in (titled, other):
            if len(found) == 1:
                return next(iter(found)), None
            if found:
                return None, sorted(found)
        return None, None


def link(entries, linkables):
    """Set ref on every linkable object that names a page. Returns a report dict.

    linkables: {id: [(object, field name), ...]} as collected while reading the pages.
    """
    index = Index(entries)
    report = {"resolved": 0, "unmatched": defaultdict(set), "ambiguous": []}
    for entry_id, objects in linkables.items():
        for target, field in objects:
            if field not in FIELDS:
                continue
            found, candidates = index.find(target["name"], field, entry_id)
            if found:
                target["ref"] = found
                target.pop("members", None)  # the whole name has a page of its own
                for key in ("description", "kind"):  # keep ref beside the name
                    if key in target:
                        target[key] = target.pop(key)
                report["resolved"] += 1
                if field in ("used_in", "invoked_in"):
                    target["kind"] = KINDS.get(found.split("/")[0])
                    if target["kind"] is None:
                        del target["kind"]
            elif candidates:
                report["ambiguous"].append((entry_id, field, target["name"], candidates))
            elif "members" not in target:
                report["unmatched"][field].add(target["name"])
    return report


# fields on rites and spells that name the entity they are for
INVOKING = {"rituals": "offered_to", "spells": "called_on"}
LABELS = {"offered_to": "Offered to", "called_on": "Called on"}


def invoked_on_both_sides(entries):
    """Warnings where Invoked in and Offered to / Called on do not name each other."""
    warnings = []
    for entity_id, (folder, entity) in entries.items():
        if folder != "entities":
            continue
        listed = {item["ref"] for item in entity.get("invoked_in", []) if item.get("ref")}
        for rite_id in sorted(listed):
            rite_folder, rite = entries[rite_id]
            names = {item.get("ref") for item in rite.get(INVOKING[rite_folder], [])}
            if entity_id not in names:
                warnings.append(f"{entity['path']}: '{rite['title']}' is in Invoked in, but its "
                                f"{LABELS[INVOKING[rite_folder]]} does not name {entity['title']}")
    for rite_id, (folder, rite) in entries.items():
        if folder not in INVOKING:
            continue
        for item in rite.get(INVOKING[folder], []):
            entity_id = item.get("ref")
            if not entity_id or not entity_id.startswith("entities/"):
                continue
            entity = entries[entity_id][1]
            if rite_id not in {i.get("ref") for i in entity.get("invoked_in", [])}:
                warnings.append(f"{entity['path']}: Invoked in is missing '{rite['title']}', "
                                f"whose {LABELS[INVOKING[folder]]} names {entity['title']}")
    return warnings


SKIPPED_KEYS = {"original", "anchor", "type", "language", "range", "src", "n"}


def translation_text(blocks, found):
    """Every piece of text in a text's body except original-language passages."""
    if isinstance(blocks, dict):
        if blocks.get("type") == "original":  # a second original-language passage, kept in place
            return
        for key, value in blocks.items():
            if key not in SKIPPED_KEYS:
                translation_text(value, found)
    elif isinstance(blocks, list):
        for value in blocks:
            translation_text(value, found)
    elif isinstance(blocks, str):
        found.append(blocks)


def unlisted_mentions(entries):
    """{entity id: [text titles]} for texts that name the entity but are not in Referenced in.

    Only the translation counts: the Notes and Sources a text page adds are left out, and so
    is the original-language text. A name is the entity's title or an Also called name, matched
    as a whole word with its capital letter."""
    texts = {}
    for text_id, (folder, text) in entries.items():
        if text_id.startswith("texts/"):
            found = []
            for section in text.get("body", []):
                if section.get("heading") != "Notes":
                    translation_text(section, found)
            texts[text_id] = (text["title"], " ".join(found))
    report = {}
    for entity_id, (folder, entity) in sorted(entries.items()):
        if folder != "entities":
            continue
        names = [entity["title"]] + [alias["name"] for alias in entity.get("also_called", [])]
        pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(name) for name in names) + r")(?!\w)")
        listed = {item.get("ref") for item in entity.get("referenced_in", [])}
        missing = sorted(title for text_id, (title, words) in texts.items()
                         if text_id not in listed and pattern.search(words))
        if missing:
            report[entity_id] = missing
    return report
