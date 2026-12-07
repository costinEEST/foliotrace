"""The one place EPUB content leaves the server.

Import already converts XHTML into allowlisted blocks (see backend.epub), but
stored rows are only trusted as far as this module checks them. Every
location is rebuilt from scratch on the way out: only known block types,
fields and marks survive, links must name a location in the same book,
external URLs must be http, https or mailto, and images must be resources
this book owns. Anything else is dropped, never passed through.
"""

import re
from collections.abc import Mapping

from backend.epub import external_url

MARKS = {"em", "strong", "code", "sup", "sub"}
RESOURCE_ID = re.compile(r"r[1-9][0-9]{0,6}")
MAX_DEPTH = 64
MAX_LABEL = 16
MAX_BLOCK_INDEX = 1_000_000
MAX_LIST_START = 1_000_000


# Some books put the image's file name in alt, which tells a screen reader
# nothing; such an image is treated as having no description.
FILE_NAME_ALT = re.compile(r"[\w.-]+\.(?:png|jpe?g|gif|webp|svg|bmp|tiff?)", re.I)


def clean_alt(value: object) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    return "" if FILE_NAME_ALT.fullmatch(text) else text


def is_int(value: object, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


class ContentCleaner:
    """Rebuild stored blocks for one book, remembering the images used."""

    def __init__(self, locations: int, resources: Mapping[str, object]) -> None:
        self.locations = locations
        self.resources = resources
        self.used: set[str] = set()

    def resource(self, value: object) -> str | None:
        if (
            isinstance(value, str)
            and RESOURCE_ID.fullmatch(value)
            and value in self.resources
        ):
            self.used.add(value)
            return value
        return None

    def blocks(self, value: object, depth: int = 0) -> list[dict]:
        if not isinstance(value, list) or depth > MAX_DEPTH:
            return []
        return [
            block for item in value if (block := self.block(item, depth)) is not None
        ]

    def block(self, value: object, depth: int) -> dict | None:
        if not isinstance(value, dict):
            return None
        kind = value.get("type")
        if not isinstance(kind, str):
            return None
        if kind in {"heading", "paragraph"}:
            content = self.runs(value.get("content"))
            if not content:
                return None
            if kind == "paragraph":
                return {"type": "paragraph", "content": content}
            level = value.get("level")
            return {
                "type": "heading",
                "level": level if is_int(level, 1, 6) else 2,
                "content": content,
            }
        if kind == "code":
            text = value.get("text")
            return (
                {"type": "code", "text": text}
                if isinstance(text, str) and text
                else None
            )
        if kind == "list":
            raw_items = value.get("items")
            if not isinstance(raw_items, list):
                return None
            items = [self.blocks(item, depth + 1) for item in raw_items]
            if not items:
                return None
            block: dict = {
                "type": "list",
                "ordered": value.get("ordered") is True,
                "items": items,
            }
            start = value.get("start")
            if block["ordered"]:
                block["start"] = (
                    start if is_int(start, -MAX_LIST_START, MAX_LIST_START) else 1
                )
            labels = value.get("labels")
            if (
                isinstance(labels, list)
                and len(labels) == len(items)
                and all(
                    isinstance(label, str) and 0 < len(label) <= MAX_LABEL
                    for label in labels
                )
            ):
                block["labels"] = labels
            return block
        if kind in {"quote", "figure"}:
            children = self.blocks(value.get("blocks"), depth + 1)
            caption = self.runs(value.get("caption")) if kind == "figure" else []
            if not children and not caption:
                return None
            block = {"type": kind, "blocks": children}
            if caption:
                block["caption"] = caption
            return block
        if kind == "table":
            rows = []
            raw_rows = value.get("rows")
            for raw_row in raw_rows if isinstance(raw_rows, list) else []:
                cells = [
                    {
                        "header": cell.get("header") is True,
                        "content": self.runs(cell.get("content")),
                    }
                    for cell in (raw_row if isinstance(raw_row, list) else [])
                    if isinstance(cell, dict)
                ]
                if cells:
                    rows.append(cells)
            if not rows:
                return None
            block = {"type": "table", "rows": rows}
            if caption := self.runs(value.get("caption")):
                block["caption"] = caption
            return block
        if kind == "image":
            resource = self.resource(value.get("resource"))
            if resource is None:
                return None
            return {
                "type": "image",
                "resource": resource,
                "alt": clean_alt(value.get("alt")),
            }
        if kind == "rule":
            return {"type": "rule"}
        return None

    def runs(self, value: object) -> list[dict]:
        if not isinstance(value, list):
            return []
        runs: list[dict] = []
        for raw in value:
            if not isinstance(raw, dict):
                continue
            if raw.get("break") is True:
                runs.append({"break": True})
            elif "image" in raw:
                if resource := self.resource(raw["image"]):
                    runs.append({"image": resource, "alt": clean_alt(raw.get("alt"))})
            elif isinstance(text := raw.get("text"), str) and text:
                run: dict = {"text": text}
                marks = raw.get("marks")
                if isinstance(marks, list) and (
                    kept := sorted(
                        {
                            mark
                            for mark in marks
                            if isinstance(mark, str) and mark in MARKS
                        }
                    )
                ):
                    run["marks"] = kept
                link = raw.get("link")
                url = raw.get("url")
                if (
                    isinstance(link, dict)
                    and is_int(link.get("location"), 1, self.locations)
                    and is_int(link.get("block"), 0, MAX_BLOCK_INDEX)
                ):
                    run["link"] = {"location": link["location"], "block": link["block"]}
                elif isinstance(url, str) and (safe := external_url(url)):
                    run["url"] = safe
                runs.append(run)
        return runs
