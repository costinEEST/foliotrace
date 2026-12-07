"""Put the old and new prompt's answers side by side.

Usage: python -I compare_report.py <results-dir> <review.md>

Old answers: the rescored baseline run (supported and unsupported questions)
and old-partial.json. New answers: new-targeted.json and new-supported.json.
Writes outcome counts and, for every question, both answers with the text
each claim cites, for reviewing relevance and support by hand.
"""

import json
import sys
from collections import Counter
from pathlib import Path

results, review = Path(sys.argv[1]), Path(sys.argv[2])
baseline = json.loads(
    (results.parent / "2026-12-07" / "run-2-answers-rescored.json").read_text()
)


def load(name: str) -> list[dict]:
    path = results / name
    return json.loads(path.read_text(encoding="utf-8"))["answers"]


answers: dict[tuple[str, str, str], dict] = {}
for method in ("bm25", "hybrid"):
    for row in baseline["answers"][method]:
        answers["old", method, row["id"]] = row
for name, prompt in (
    ("old-partial.json", "old"),
    ("new-targeted.json", "new"),
    ("new-supported.json", "new"),
):
    for row in load(name):
        answers[prompt, row["method"], row["id"]] = row

lines = ["# Old and new whole-book prompt\n\n## Outcomes\n\n"]
lines.append("| Prompt | Method | Set | Outcomes |\n| --- | --- | --- | --- |\n")
groups: dict[tuple[str, str, str], Counter] = {}
for (prompt, method, _), row in answers.items():
    groups.setdefault((prompt, method, row["set"]), Counter())[row["outcome"]] += 1
for key in sorted(groups):
    counts = ", ".join(f"{k} {v}" for k, v in sorted(groups[key].items()))
    lines.append(f"| {key[0]} | {key[1]} | {key[2]} | {counts} |\n")


def describe(row: dict | None) -> str:
    if row is None:
        return "  (not run)\n"
    text = [f"  {row['outcome']}\n"]
    for claim in row["claims"] or []:
        text.append(f"  - CLAIM {claim['pages']}: {claim['text']}\n")
        for page, anchors in claim.get("page_highlights", {}).items():
            cited = " ".join(" ".join(anchors).split())[:500].rstrip()
            text.append(f"    > cites {page}: {cited}\n")
    return "".join(text)


lines.append("\n## Answers\n")
keys = sorted({(method, key) for _, method, key in answers})
for method, key in keys:
    old = answers.get(("old", method, key))
    new = answers.get(("new", method, key))
    row = new or old
    assert row is not None
    changed = (
        old is None
        or new is None
        or old["outcome"] != new["outcome"]
        or [c["text"] for c in old["claims"] or []]
        != [c["text"] for c in new["claims"] or []]
    )
    lines.append(
        f"\n### {method} {key} [{row['set']}]{' (changed)' if changed else ''}\n"
        f"Q: {row['question']}\n\nOld:\n{describe(old)}\nNew:\n{describe(new)}"
    )
review.write_text("".join(lines))
print(f"Wrote {review}")
