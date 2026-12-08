"""Compare two whole-book prompts on identical passages, scoring answers on
relevance, claim support and citation coverage separately.

Usage:
    python -I answer_quality.py freeze <repo> <data-dir> <evidence.json>
    python -I answer_quality.py answer <repo> <evidence.json> <old|new> <out.json>
    python -I answer_quality.py report <repo> <evidence.json> <old.json> \
        <new.json> <annotations.json> <review.md> <scores.json>

freeze retrieves the held-out answer cases and the known controls from
cases.json with BM25 and hybrid retrieval, checks the controls' evidence
against the archived runs, and saves every passage the model will see.
answer reads only that file, so both prompts answer from byte-identical
passages. The old prompt is the production prompt, checked against
backend/answers.py; the new one is the candidate archived on 7 December.
report scores both and writes the claims next to the passages they cite.
Claims without an annotation are listed in <review.md> and appended to
<annotations.json> as drafts to review.
"""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parent
PROMPTS = ARTIFACTS.parent / "2026-12-07-prompt"
RETRIEVAL = ARTIFACTS.parent / "2026-12-07" / "run-1-retrieval.json"
ARCHIVED = {"old": PROMPTS / "old-partial.json", "new": PROMPTS / "new-targeted.json"}
AXES = ("behaviour", "relevance", "support", "coverage")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def queries(cases: dict) -> list[dict]:
    """Known controls first, then the held-out answer cases."""
    known = {case["id"]: case for case in cases["whole_book"]}
    known |= {case["id"]: case | {"set": "partial"} for case in cases["partial"]}
    controls = [known[key] | {"group": "control"} for key in cases["answer_controls"]]
    held_out = [
        case | {"set": case["kind"], "group": "held-out"}
        for case in cases["answer_held_out"]
    ]
    return controls + held_out


def freeze(repo: str, data_dir: str, out: str) -> None:
    import asyncio

    from backend.evaluate_epub_retrieval import (
        RememberingEmbedder,
        bm25_retriever,
        build_epub,
        hybrid_retrievers,
        import_fixture,
        load_cases,
        measure,
        scratch_library,
    )
    from backend.hybrid import HybridRetriever, QueryEmbedder

    library = scratch_library(Path(data_dir))
    data = build_epub()
    layout = import_fixture(library, data)
    cases = load_cases()
    saved = json.loads(RETRIEVAL.read_text(encoding="utf-8"))
    model = saved["settings"]["embedding_model"]
    asyncio.run(QueryEmbedder(model).warm())
    retriever = HybridRetriever(
        model, RememberingEmbedder(QueryEmbedder(model, timeout=60))
    )
    hybrid, _ = hybrid_retrievers(library, layout.book_id, retriever)
    methods = {"bm25": bm25_retriever(library, layout.book_id), "hybrid": hybrid}
    # The controls must see the passages they saw when they became controls.
    reference = {
        name: {row["id"]: row["top"] for row in saved["results"][name]}
        for name in methods
    }
    for row in json.loads(ARCHIVED["old"].read_text(encoding="utf-8"))["answers"]:
        reference[row["method"]][row["id"]] = row["evidence"]
    entries = []
    for name, retrieve in methods.items():
        wanted = queries(cases)
        for query, row in zip(wanted, measure(wanted, layout, retrieve), strict=True):
            expected = reference[name].get(row.id)
            if query["group"] == "control" and row.top != expected:
                raise SystemExit(f"{name} {row.id}: evidence differs from the archive")
            entries.append(
                {
                    "id": row.id,
                    "set": row.set,
                    "group": query["group"],
                    "method": name,
                    "question": row.question,
                    "evidence": row.evidence,
                    "shown": [passage["page"] for passage in row.passages],
                    "top": row.top,
                    "passages": row.passages,
                }
            )
    Path(out).write_text(
        json.dumps(
            {
                "fixture_sha256": hashlib.sha256(data).hexdigest(),
                "cases_sha256": sha256(
                    Path(repo) / "benchmarks/epub-retrieval/cases.json"
                ),
                "embedding_model": model,
                "entries": entries,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Froze {len(entries)} retrievals to {out}")


def answer(evidence_path: str, prompt: str, out: str) -> None:
    from backend import answers
    from backend.evaluate_epub_retrieval import answer as generate

    instructions = json.loads(ARCHIVED[prompt].read_text(encoding="utf-8"))[
        "instructions"
    ]
    if prompt == "old" and instructions != answers.INSTRUCTIONS:
        raise SystemExit("The archived old prompt no longer matches production.")
    # Only this process uses the candidate; backend/answers.py is untouched.
    answers.INSTRUCTIONS = instructions
    frozen_bytes = Path(evidence_path).read_bytes()
    frozen = json.loads(frozen_bytes)
    rows = []
    for entry in frozen["entries"]:
        claims, seconds, error = generate(entry["question"], entry["passages"])
        rows.append(
            {
                "id": entry["id"],
                "method": entry["method"],
                "claims": claims,
                "error": error,
                "seconds": round(seconds, 1),
            }
        )
        print(
            f"{prompt} {entry['method']} {entry['id']}: "
            f"{'error' if claims is None else len(claims)} claims ({seconds:.0f} s)",
            flush=True,
        )
    Path(out).write_text(
        json.dumps(
            {
                "prompt": prompt,
                "instructions": instructions,
                "answer_model": answers.ollama_model(),
                "evidence_sha256": hashlib.sha256(frozen_bytes).hexdigest(),
                "answers": rows,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def passes(axis: str, score: dict) -> bool | None:
    """Whether one axis is acceptable; None when it does not apply or is unknown."""
    value = score[axis]
    if value in {"error", "unreviewed"}:
        return None if value == "unreviewed" else False
    if axis == "behaviour":
        return value == "met"
    if axis == "relevance":
        return value in {"relevant", "abstained"}
    if axis == "support":
        return value in {"supported", "abstained"}
    # Citation coverage only applies when the answer was expected.
    if score["expected"] != "answer":
        return None
    return value == "cited"


def cited_text(claim: dict, source: dict[int, list[str]]) -> str:
    parts = []
    for page in claim["pages"]:
        for passage in source.get(page, []):
            text = " ".join(passage.split()).replace("|", "\\|")
            parts.append(f"**Location {page}:** {text}")
    return "<br>".join(parts) or "(no cited text)"


def report(
    evidence_path: str,
    old_path: str,
    new_path: str,
    annotations_path: str,
    review_path: str,
    scores_path: str,
) -> None:
    from backend.answers import prepare_generation
    from backend.evaluate_epub_retrieval import (
        claim_key,
        load_annotations,
        score_quality,
    )

    frozen_bytes = Path(evidence_path).read_bytes()
    frozen = json.loads(frozen_bytes)
    digest = hashlib.sha256(frozen_bytes).hexdigest()
    keys = {(entry["method"], entry["id"]) for entry in frozen["entries"]}
    if len(keys) != len(frozen["entries"]):
        raise SystemExit("The frozen evidence contains duplicate cases.")
    runs = {}
    models = set()
    for prompt, path in (("old", old_path), ("new", new_path)):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data["evidence_sha256"] != digest:
            raise SystemExit(f"{path} was answered from different passages")
        instructions = json.loads(ARCHIVED[prompt].read_text(encoding="utf-8"))[
            "instructions"
        ]
        if data["prompt"] != prompt or data["instructions"] != instructions:
            raise SystemExit(f"{path} does not contain the expected {prompt} prompt.")
        rows = {(row["method"], row["id"]): row for row in data["answers"]}
        if len(rows) != len(data["answers"]) or rows.keys() != keys:
            raise SystemExit(f"{path} does not contain exactly the frozen cases.")
        models.add(data["answer_model"])
        runs[prompt] = rows
    if len(models) != 1:
        raise SystemExit("The answer files were generated with different models.")

    annotation_file = Path(annotations_path)
    if not annotation_file.exists():
        annotation_file.write_text('{"schema_version": 1, "claims": []}\n')
    annotations = load_annotations(annotation_file)
    scores = []
    pending: dict[str, dict] = {}
    sources = {}
    for entry in frozen["entries"]:
        row = {key: entry[key] for key in ("id", "set", "group", "method", "question")}
        _, payload, _ = prepare_generation(entry["question"], entry["passages"])
        source: dict[int, list[str]] = {}
        for passage, submitted in zip(
            entry["passages"], payload["passages"], strict=True
        ):
            source.setdefault(passage["page"], []).append(submitted["text"])
        sources[entry["method"], entry["id"]] = source
        for prompt in ("old", "new"):
            answered = runs[prompt][entry["method"], entry["id"]]
            score = score_quality(
                entry["id"],
                answered["claims"],
                entry["evidence"],
                entry["shown"],
                annotations,
                source,
            )
            row[prompt] = score | {"answer": answered["claims"]}
            for claim in answered["claims"] or []:
                key = claim_key(entry["id"], claim, source)
                if key not in annotations and key not in pending:
                    pending[key] = {
                        "key": key,
                        "case": entry["id"],
                        "claim": claim["text"],
                        "pages": claim["pages"],
                        "relevance": "TODO",
                        "support": "TODO",
                        "note": "",
                        "review": "todo",
                    }
        scores.append(row)
    if pending:
        data = json.loads(annotation_file.read_text(encoding="utf-8"))
        existing = {entry["key"] for entry in data["claims"]}
        data["claims"] += [
            entry for key, entry in pending.items() if key not in existing
        ]
        annotation_file.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(
            f"{len(pending)} claims have no annotation; TODO entries are in "
            f"{annotation_file}. Annotate them and run report again."
        )

    lines = ["# Answer quality: production and candidate prompts\n"]
    lines.append(
        f"\nBoth prompts answered from `{Path(evidence_path).name}` "
        f"(sha256 `{digest[:12]}`). Behaviour follows the rule recorded in "
        "`cases.json` before the runs: answer when a supported location is "
        "shown, otherwise abstain. Coverage applies only where an answer was "
        "expected.\n"
    )
    drafts = sum(row[p]["draft"] for row in scores for p in ("old", "new"))
    if drafts or pending:
        lines.append(
            f"\n**{drafts} claim scores rest on draft annotations"
            + (f" and {len(pending)} claims are unannotated" if pending else "")
            + "; relevance and support are provisional until a person reviews "
            "them in `annotations.json`.**\n"
        )
    lines.append(
        "\n## Scores\n\n| Group | Method | Prompt | Axis | Pass | Fail | n/a |\n"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- |\n")
    for group in ("control", "held-out"):
        for method in ("bm25", "hybrid"):
            rows = [r for r in scores if r["group"] == group and r["method"] == method]
            for prompt in ("old", "new"):
                for axis in AXES:
                    counts = Counter(passes(axis, row[prompt]) for row in rows)
                    lines.append(
                        f"| {group} | {method} | {prompt} | {axis} | {counts[True]} "
                        f"| {counts[False]} | {counts[None]} |\n"
                    )
    lines.append("\n## Fixed and introduced by the candidate\n\n")
    lines.append(
        "| Case | Method | Axis | Old | New | Change |\n| --- | --- | --- | --- | --- | --- |\n"
    )
    for row in scores:
        for axis in AXES:
            before, after = passes(axis, row["old"]), passes(axis, row["new"])
            if before is False and after is True:
                change = "fixed"
            elif before is True and after is False:
                change = "introduced"
            elif (
                before is False
                and after is False
                and row["old"][axis] != row["new"][axis]
            ):
                change = "still failing, changed"
            else:
                continue
            lines.append(
                f"| {row['id']} | {row['method']} | {axis} | {row['old'][axis]} "
                f"| {row['new'][axis]} | {change} |\n"
            )
    lines.append("\n## Answers\n")
    for row in scores:
        lines.append(
            f"\n### {row['id']} ({row['set']}, {row['method']})\n\n"
            f"Q: {row['question']}\n\nExpected: {row['old']['expected']}\n\n"
            "| Prompt | Behaviour | Relevance | Support | Coverage |\n"
            "| --- | --- | --- | --- | --- |\n"
        )
        for prompt in ("old", "new"):
            s = row[prompt]
            lines.append(
                f"| {prompt} | {s['behaviour']} | {s['relevance']} | {s['support']} "
                f"| {s['coverage']} |\n"
            )
        for prompt in ("old", "new"):
            claims = row[prompt]["answer"]
            if not claims:
                lines.append(
                    f"\n{prompt}: {'error' if claims is None else 'abstained'}\n"
                )
                continue
            lines.append(
                f"\n{prompt}:\n\n| Claim | Relevance | Support | Cited passage |\n"
                "| --- | --- | --- | --- |\n"
            )
            for claim, scored in zip(claims, row[prompt]["claims"], strict=True):
                note = scored["annotation"] or {}
                support = note.get("support", "unreviewed")
                if note.get("note"):
                    support += f": {note['note']}"
                if note.get("review") == "draft":
                    support += " *(draft)*"
                lines.append(
                    f"| {claim['text']} | {note.get('relevance', 'unreviewed')} "
                    f"| {support} | {cited_text(claim, sources[row['method'], row['id']])} |\n"
                )
    Path(review_path).write_text("".join(lines), encoding="utf-8")
    Path(scores_path).write_text(
        json.dumps(
            [
                {
                    key: value
                    if key not in ("old", "new")
                    else {k: v for k, v in value.items() if k != "answer"}
                    for key, value in row.items()
                }
                for row in scores
            ],
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {review_path} and {scores_path}")


def main() -> None:
    command, repo, *rest = sys.argv[1:]
    sys.path.insert(0, repo)
    if command == "freeze":
        freeze(repo, *rest)
    elif command == "answer":
        answer(*rest)
    elif command == "report":
        report(*rest)
    else:
        raise SystemExit("Use freeze, answer or report.")


if __name__ == "__main__":
    main()
