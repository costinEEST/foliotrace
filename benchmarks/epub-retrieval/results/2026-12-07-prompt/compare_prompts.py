"""Answer chosen benchmark questions with the old or the new whole-book prompt.

Usage:
    python -I compare_prompts.py <repo> <data-dir> <old|new> <cases> <out.json>

<cases> is a comma-separated list of: off-topic (s04-reader and s07-reader
with BM25 evidence), unsupported, partial, supported (the reader, two-section
and held-out questions). Every set except off-topic runs with BM25 and hybrid
evidence.

Both prompt texts come from the archived result files. The script checks
recomputed retrieval against the saved location summaries, then generates
answers with the selected prompt and the current benchmark evidence.
"""

import asyncio
import json
import sys
from pathlib import Path

repo, data_dir, prompt, wanted, out = sys.argv[1:]
sys.path.insert(0, repo)

from backend import answers  # noqa: E402
from backend.evaluate_epub_retrieval import (  # noqa: E402
    RememberingEmbedder,
    answer,
    bm25_retriever,
    build_epub,
    hybrid_retrievers,
    import_fixture,
    load_cases,
    measure,
    score_answer,
    scratch_library,
    unsupported,
)
from backend.hybrid import HybridRetriever, QueryEmbedder  # noqa: E402

ARTIFACTS = Path(__file__).resolve().parent
SAVED = ARTIFACTS.parent / "2026-12-07" / "run-1-retrieval.json"
PROMPTS = {"old": "old-partial.json", "new": "new-targeted.json"}
SETS = {"off-topic", "unsupported", "partial", "supported"}
sets = set(wanted.split(","))
if prompt not in PROMPTS or not sets <= SETS:
    raise SystemExit("Pass old or new and a comma-separated list of valid case sets.")
answers.INSTRUCTIONS = json.loads(
    (ARTIFACTS / PROMPTS[prompt]).read_text(encoding="utf-8")
)["instructions"]

library = scratch_library(Path(data_dir))
layout = import_fixture(library, build_epub())
cases = load_cases()
saved = json.loads(SAVED.read_text())
model = saved["settings"]["embedding_model"]
asyncio.run(QueryEmbedder(model).warm())
retriever = HybridRetriever(
    model, RememberingEmbedder(QueryEmbedder(model, timeout=60))
)
hybrid, _ = hybrid_retrievers(library, layout.book_id, retriever)
methods = {"bm25": bm25_retriever(library, layout.book_id), "hybrid": hybrid}

rows = []
for name, retrieve in methods.items():
    queries = []
    if "off-topic" in sets and "supported" not in sets and name == "bm25":
        queries += [
            q for q in cases["whole_book"] if q["id"] in {"s04-reader", "s07-reader"}
        ]
    if "supported" in sets:
        queries += [q for q in cases["whole_book"] if q["set"] != "book"]
    if "partial" in sets:
        queries += [case | {"set": "partial"} for case in cases["partial"]]
    measured = measure(queries, layout, retrieve)
    reference = {row["id"]: row["top"] for row in saved["results"][name]}
    for row in measured:
        if row.id in reference and row.top != reference[row.id]:
            raise SystemExit(f"{name} {row.id}: evidence differs from the saved run")
        claims, seconds, error = answer(row.question, row.passages)
        rows.append(
            {
                "id": row.id,
                "set": row.set,
                "method": name,
                "prompt": prompt,
                "question": row.question,
                "evidence": row.top,
                "evidence_found": row.found,
                "outcome": score_answer(claims, row.evidence),
                "claims": claims,
                "error": error,
                "seconds": round(seconds, 1),
            }
        )
        print(
            f"{prompt} {name} {row.id}: {rows[-1]['outcome']} ({seconds:.0f} s)",
            flush=True,
        )
    if "unsupported" in sets:
        saved_sections = {r["id"]: r["sections"] for r in saved["unsupported"][name]}
        for refusal in unsupported(layout, cases["unsupported"], retrieve):
            if refusal["sections"] != saved_sections[refusal["id"]]:
                raise SystemExit(
                    f"{name} {refusal['id']}: evidence differs from the saved run"
                )
            claims, seconds, error = answer(refusal["question"], refusal["evidence"])
            rows.append(
                {
                    "id": refusal["id"],
                    "set": "unsupported",
                    "method": name,
                    "prompt": prompt,
                    "question": refusal["question"],
                    "evidence": [
                        f"{p['page']} ({s})"
                        for p, s in zip(
                            refusal["evidence"], refusal["sections"], strict=True
                        )
                    ],
                    "evidence_found": None,
                    "outcome": score_answer(claims, None),
                    "claims": claims,
                    "error": error,
                    "seconds": round(seconds, 1),
                }
            )
            print(
                f"{prompt} {name} {refusal['id']}: {rows[-1]['outcome']} ({seconds:.0f} s)",
                flush=True,
            )

Path(out).write_text(
    json.dumps(
        {"prompt": prompt, "instructions": answers.INSTRUCTIONS, "answers": rows},
        indent=2,
        ensure_ascii=False,
    )
    + "\n"
)
