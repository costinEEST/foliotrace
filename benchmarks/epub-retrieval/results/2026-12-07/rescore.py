"""Rescore a saved --answers run with the current evidence rules.

Usage: python -I rescore.py <repo> <data-dir> <run.json> <out.json> <review.md>

Recomputes each question's evidence with the current runner (BM25, and the
app's hybrid retriever on the saved embeddings), checks its location rankings against the
saved report, rescores the saved claims with the current
score_answer, and writes every claim next to the passages it cites.
"""

import asyncio
import hashlib
import json
import sys

repo, data_dir, run_path, out_path, review_path = sys.argv[1:]
sys.path.insert(0, repo)

from pathlib import Path  # noqa: E402

from backend.evaluate_epub_retrieval import (  # noqa: E402
    RememberingEmbedder,
    bm25_retriever,
    build_epub,
    hybrid_retrievers,
    import_fixture,
    load_cases,
    measure,
    one_location,
    score_answer,
    scratch_library,
    unsupported,
)
from backend.hybrid import HybridRetriever, QueryEmbedder  # noqa: E402

run = json.loads(Path(run_path).read_text())
data = build_epub()
if hashlib.sha256(data).hexdigest() != run["settings"]["fixture_sha256"]:
    raise SystemExit("The fixture differs from the saved run.")
library = scratch_library(Path(data_dir))
layout = import_fixture(library, data)
cases = load_cases()
model = run["settings"]["embedding_model"]
retriever = HybridRetriever(
    model, RememberingEmbedder(QueryEmbedder(model, timeout=60))
)
asyncio.run(QueryEmbedder(model).warm())
hybrid, _ = hybrid_retrievers(library, layout.book_id, retriever)
methods = {"bm25": bm25_retriever(library, layout.book_id), "hybrid": hybrid}

queries = cases["whole_book"]
evidence: dict[str, dict[str, dict]] = {}
for name, retrieve in methods.items():
    measured = {row.id: row for row in measure(queries, layout, retrieve)}
    saved = {row["id"]: row for row in run["results"][name]}
    for key, row in measured.items():
        assert row.top == saved[key]["top"], (name, key, row.top, saved[key]["top"])
    refusals = {r["id"]: r for r in unsupported(layout, cases["unsupported"], retrieve)}
    for r in run["unsupported"][name]:
        assert refusals[r["id"]]["sections"] == r["sections"], (name, r["id"])
    evidence[name] = {
        **{
            key: {"passages": row.passages, "groups": row.evidence}
            for key, row in measured.items()
        },
        **{
            key: {"passages": r["evidence"], "groups": None}
            for key, r in refusals.items()
        },
    }
scoped = {
    row["id"]: row for row in one_location(library, layout, cases["one_location"])
}
for saved in run["one_location"]:
    row = scoped[saved["id"]]
    keys = ("location", "included", "keyword_rank", "passages_shown")
    if any(row[key] != saved[key] for key in keys):
        raise SystemExit(f"Scoped retrieval differs for {saved['id']}.")
evidence["one-location"] = {
    key: {"passages": row["passages"], "groups": [[row["location"]]]}
    for key, row in scoped.items()
}

rescored: dict[str, list[dict]] = {}
lines = ["# Answer review\n"]
for name, rows in run["answers"].items():
    rescored[name] = []
    lines.append(f"\n## {name}\n")
    for row in rows:
        shown = evidence[name][row["id"]]
        groups = shown["groups"]
        passages = shown["passages"]
        outcome = score_answer(row["claims"], groups)
        in_evidence = (
            None
            if groups is None
            else [any(p["page"] in group for p in passages) for group in groups]
        )
        new = row | {
            "outcome_before": row["outcome"],
            "outcome": outcome,
            "groups": groups,
            "groups_in_evidence": in_evidence,
        }
        rescored[name].append(new)
        lines.append(
            f"\n### {row['id']} [{row['set']}] {outcome}"
            f"{' (was ' + row['outcome'] + ')' if outcome != row['outcome'] else ''}\n"
        )
        lines.append(f"Q: {row['question']}\n")
        if groups is not None:
            lines.append(f"Expected locations: {groups}; in evidence: {in_evidence}\n")
        lines.append(
            "Evidence: "
            + ", ".join(
                f"#{n} loc {p['page']} ({layout.section_of[p['page']]})"
                for n, p in enumerate(passages, 1)
            )
            + "\n"
        )
        for claim in row["claims"] or []:
            lines.append(f"- CLAIM {claim['pages']}: {claim['text']}\n")
            for page in claim["pages"]:
                for p in passages:
                    if p["page"] == page:
                        lines.append(
                            f"    > loc {page} ({layout.section_of[page]}): {' '.join(p['excerpt'].split())[:700].rstrip()}\n"
                        )
        if row["error"]:
            lines.append(f"- ERROR: {row['error']}\n")

Path(out_path).write_text(
    json.dumps(run | {"answers": rescored}, indent=2, ensure_ascii=False) + "\n"
)
Path(review_path).write_text("".join(lines))
print("Rescored; retrieval matched the saved report for every question.")
