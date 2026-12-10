"""Loads the schemas and checks finished entries against them."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource


class Schemas:
    """Every _schema.json in the repo, plus _system/_defs.json, resolved locally."""

    def __init__(self, root):
        self.root = Path(root)
        self._files = {}
        self.categories = {}  # folder (posix, relative to the repo) -> schema
        for path in sorted(self.root.rglob("_schema.json")):
            relative = path.relative_to(self.root)
            if any(part.startswith(".") for part in relative.parts):
                continue
            self.categories[relative.parent.as_posix()] = self._load(path)
        for folder in self.categories:
            self.properties(folder)  # loads every file the schemas point to
        resources = [(schema["$id"], Resource.from_contents(schema))
                     for schema in self._files.values() if "$id" in schema]
        self._registry = Registry().with_resources(resources)

    def _load(self, path):
        path = Path(path).resolve()
        if path not in self._files:
            self._files[path] = json.loads(path.read_text(encoding="utf-8"))
        return self._files[path]

    def properties(self, folder):
        """The entry's fields with every $ref followed, so inherited x-from hints show."""
        path = (self.root / folder / "_schema.json").resolve()
        schema = self._files[path]
        properties = {}
        for part in schema.get("allOf", []):
            properties.update(self._resolve(part, path).get("properties", {}))
        properties.update(self._resolve(schema, path).get("properties", {}))
        return properties

    def _resolve(self, node, path, seen=()):
        """Follow $ref (in this file or a neighbouring one) through the whole node.

        A node that came from a shared definition remembers its name under "_def". A
        definition that holds itself (a prose block inside a block) is followed once.
        """
        if isinstance(node, list):
            return [self._resolve(item, path, seen) for item in node]
        if not isinstance(node, dict):
            return node
        resolved = {}
        if "$ref" in node:
            file_part, _, pointer = node["$ref"].partition("#")
            target_path = (path.parent / file_part).resolve() if file_part else path
            if (target_path, pointer) in seen:
                return {"_def": pointer.rsplit("/", 1)[-1]}
            target = self._load(target_path)
            for key in pointer.strip("/").split("/"):
                if key:
                    target = target[key]
            resolved.update(self._resolve(target, target_path, seen + ((target_path, pointer),)))
            resolved["_def"] = pointer.rsplit("/", 1)[-1]
        for key, value in node.items():
            if key == "$ref":
                continue
            if key == "items" and "_def" in resolved:
                continue  # an added rule on a shared list (e.g. "no notes"), not a new shape
            resolved[key] = self._resolve(value, path, seen)
        return resolved

    def problems(self, entry, folder):
        """Readable messages for everything in the entry its schema does not allow."""
        schema = self.categories[folder]
        validator = Draft202012Validator(schema, registry=self._registry,
                                         format_checker=FormatChecker())
        found = sorted(validator.iter_errors(entry), key=lambda e: list(e.absolute_path))
        # When anything else is wrong, the schema also calls every field "unevaluated".
        # That is an echo of the real problem, so it is only shown when it stands alone.
        real = [error for error in found if error.validator != "unevaluatedProperties"]
        messages = []
        for error in real or found:
            messages.extend(_describe(error))
        return messages


def _describe(error):
    where = ".".join(str(part) for part in error.absolute_path) or "the entry"
    if error.validator == "required":
        missing = [name for name in error.validator_value if name not in error.instance]
        place = "" if where == "the entry" else f" in {where}"
        return [f"missing required field '{name}'{place}" for name in missing]
    if error.validator == "not" and error.validator_value == {"required": ["note"]}:
        return [f"{where}: a note (text after a dash) is not allowed on this row"]
    return [f"{where}: {error.message}"]
