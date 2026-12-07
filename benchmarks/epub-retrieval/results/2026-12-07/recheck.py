"""Generate the three model failures again with the same evidence.

Usage: python -I recheck.py <repo> <data-dir> <out.json>
"""

import json
import sys

repo, data_dir, out = sys.argv[1:]
sys.path.insert(0, repo)
from pathlib import Path  # noqa: E402

from backend.evaluate_epub_retrieval import (  # noqa: E402
    answer,
    bm25_retriever,
    build_epub,
    import_fixture,
    load_cases,
    measure,
    one_location,
    score_answer,
    scratch_library,
)

library = scratch_library(Path(data_dir))
layout = import_fixture(library, build_epub())
cases = load_cases()
rows = {
    r.id: r
    for r in measure(
        [q for q in cases["whole_book"] if q["id"] in {"s04-reader", "s07-reader"}],
        layout,
        bm25_retriever(library, layout.book_id),
    )
}
scoped = {r["id"]: r for r in one_location(library, layout, cases["one_location"])}
results = []
for key, row in rows.items():
    claims, seconds, error = answer(row.question, row.passages)
    results.append(
        {
            "id": key,
            "method": "bm25",
            "outcome": score_answer(claims, row.evidence),
            "claims": claims,
            "seconds": round(seconds, 1),
        }
    )
row = scoped["p6"]
claims, seconds, error = answer(
    row["question"], row["passages"], page=row["location"], book_format="epub"
)
results.append(
    {
        "id": "p6",
        "method": "one-location",
        "outcome": score_answer(claims, [[row["location"]]]),
        "claims": claims,
        "seconds": round(seconds, 1),
        "phrase_in_evidence": any(
            "does not free the space" in p["excerpt"] for p in row["passages"]
        ),
    }
)
Path(out).write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
for r in results:
    print(
        r["id"],
        r["outcome"],
        [c["text"] for c in r["claims"] or []],
        r.get("phrase_in_evidence", ""),
    )
