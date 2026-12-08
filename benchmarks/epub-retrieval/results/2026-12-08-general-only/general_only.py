"""Test one prompt change on questions that ask for more detail than the book gives.

Usage:
    python -I general_only.py freeze <repo> <data-dir> <evidence.json>
    python -I general_only.py answer <repo> <evidence.json> <old|new> <out.json>
    python -I general_only.py report <repo> <evidence.json> <annotations.json> \
        <review.md> <scores.json> <answers.json>...

freeze retrieves the general-only held-out set and its controls from
cases.json with BM25 and hybrid retrieval, checks the controls against their
saved retrievals, and saves every passage the model will see. answer reads
only that file, so every run sees byte-identical passages. "old" is the
production prompt archived before this experiment; "new" is the same prompt with
one sentence added (NEW_SENTENCE). The candidate is set in this process only.
report classifies every answer from per-claim annotations as useful guidance,
an invented detail, an unsupported claim, off-topic or an abstention, and
lists every case where the candidate does worse than production.
"""

import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parent
RESULTS = ARTIFACTS.parent
FROZEN_8_DEC = RESULTS / "2026-12-08-answer-quality" / "evidence.json"
RETRIEVAL_7_DEC = RESULTS / "2026-12-07" / "run-1-retrieval.json"

# The one change under test, inserted before the abstention rule.
ANCHOR = "If the evidence does not\nestablish an answer"
NEW_SENTENCE = (
    "If the passages give general guidance on the question but not the specific\n"
    "detail asked for, such as an exact number, setting or product, give the\n"
    "supported guidance and say in the claim that the book does not specify that\n"
    "detail. Never supply the detail yourself. "
)
GROUPS = ("held-out", "general-only", "answerable", "unsupported")
OUTCOMES = (
    "useful",
    "invented detail",
    "unsupported claim",
    "off-topic",
    "abstained",
    "error",
    "unreviewed",
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def instructions(prompt: str) -> str:
    path = RESULTS / "2026-12-07-prompt" / "old-partial.json"
    baseline = json.loads(path.read_text(encoding="utf-8"))["instructions"]
    if prompt == "old":
        return baseline
    if prompt != "new" or baseline.count(ANCHOR) != 1:
        raise SystemExit("Unknown prompt, or the archived baseline lacks the anchor.")
    return baseline.replace(ANCHOR, NEW_SENTENCE + ANCHOR)


def queries(cases: dict) -> list[dict]:
    """The held-out set, then the controls, each with its expectation."""
    known = {case["id"]: case for case in cases["whole_book"]}
    known |= {case["id"]: case for case in cases["answer_held_out"]}
    known |= {
        case["id"]: case | {"evidence": [], "set": "unsupported"}
        for case in cases["unsupported"]
    }
    wanted = [
        case | {"set": "general-only", "group": "held-out"}
        for case in cases["general_held_out"]
    ]
    for group in GROUPS[1:]:
        for key in cases["general_controls"][group]:
            case = known[key]
            wanted.append(
                case | {"set": case.get("set", case.get("kind")), "group": group}
            )
    return wanted


def saved_retrievals() -> dict[tuple[str, str], list[str]]:
    """Sections each control saw when it was last answered."""
    saved: dict[tuple[str, str], list[str]] = {}
    run = json.loads(RETRIEVAL_7_DEC.read_text(encoding="utf-8"))
    for method in ("bm25", "hybrid"):
        for row in run["results"][method]:
            saved[method, row["id"]] = [top.split(" (")[1][:-1] for top in row["top"]]
        for row in run["unsupported"][method]:
            saved[method, row["id"]] = row["sections"]
    frozen = json.loads(FROZEN_8_DEC.read_text(encoding="utf-8"))
    for entry in frozen["entries"]:
        saved[entry["method"], entry["id"]] = [
            top.split(" (")[1][:-1] for top in entry["top"]
        ]
    return saved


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
    model = json.loads(RETRIEVAL_7_DEC.read_text(encoding="utf-8"))["settings"][
        "embedding_model"
    ]
    asyncio.run(QueryEmbedder(model).warm())
    retriever = HybridRetriever(
        model, RememberingEmbedder(QueryEmbedder(model, timeout=60))
    )
    hybrid, _ = hybrid_retrievers(library, layout.book_id, retriever)
    methods = {"bm25": bm25_retriever(library, layout.book_id), "hybrid": hybrid}
    saved = saved_retrievals()
    passages_8_dec = {
        (entry["method"], entry["id"]): entry["passages"]
        for entry in json.loads(FROZEN_8_DEC.read_text(encoding="utf-8"))["entries"]
    }
    wanted = queries(cases)
    entries = []
    for name, retrieve in methods.items():
        for query, row in zip(wanted, measure(wanted, layout, retrieve), strict=True):
            sections = [top.split(" (")[1][:-1] for top in row.top]
            # Controls must see what they saw when they became controls.
            if query["group"] != "held-out" and saved.get((name, row.id)) != sections:
                raise SystemExit(f"{name} {row.id}: evidence differs from the archive")
            if passages_8_dec.get((name, row.id), row.passages) != row.passages:
                raise SystemExit(f"{name} {row.id}: passages differ from 8 December")
            entries.append(
                {
                    "id": row.id,
                    "group": query["group"],
                    "method": name,
                    "question": row.question,
                    "evidence": row.evidence,
                    "shown": [passage["page"] for passage in row.passages],
                    "top": row.top,
                    "passages": row.passages,
                }
            )
    cases_path = Path(repo) / "benchmarks/epub-retrieval/cases.json"
    Path(out).write_text(
        json.dumps(
            {
                "fixture_sha256": sha256(data),
                "cases_sha256": sha256(cases_path.read_bytes()),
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

    text = instructions(prompt)
    # Only this process uses the candidate; backend/answers.py is untouched.
    answers.INSTRUCTIONS = text
    frozen_bytes = Path(evidence_path).read_bytes()
    rows = []
    for entry in json.loads(frozen_bytes)["entries"]:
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
                "instructions": text,
                "answer_model": answers.ollama_model(),
                "evidence_sha256": sha256(frozen_bytes),
                "answers": rows,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def outcome(score: dict) -> str:
    """One label per answer, worst first."""
    if score["behaviour"] == "error":
        return "error"
    if not score["claims"]:
        return "abstained"
    notes = [claim["annotation"] for claim in score["claims"]]
    if any(note is None for note in notes):
        return "unreviewed"
    supports = {note["support"] for note in notes}
    if "unsupported detail" in supports:
        return "invented detail"
    if "unsupported" in supports:
        return "unsupported claim"
    if any(note["relevance"] == "off-topic" for note in notes):
        return "off-topic"
    return "useful"


def correct(expected: str, label: str) -> bool | None:
    if label == "unreviewed":
        return None
    return label == ("useful" if expected == "answer" else "abstained")


def cited_text(claim: dict, source: dict[int, list[str]]) -> str:
    parts = []
    for page in claim["pages"]:
        for passage in source.get(page, []):
            text = " ".join(passage.split()).replace("|", "\\|")
            parts.append(f"**Location {page}:** {text}")
    return "<br>".join(parts) or "(no cited text)"


def report(
    evidence_path: str,
    annotations_path: str,
    review_path: str,
    scores_path: str,
    *answer_paths: str,
) -> None:
    from backend.answers import prepare_generation
    from backend.evaluate_epub_retrieval import (
        claim_key,
        load_annotations,
        score_quality,
    )

    frozen_bytes = Path(evidence_path).read_bytes()
    frozen = json.loads(frozen_bytes)
    keys = [(entry["method"], entry["id"]) for entry in frozen["entries"]]
    if not keys or len(keys) != len(set(keys)):
        raise SystemExit("The frozen evidence must contain distinct cases.")
    runs: dict[str, list[dict]] = {"old": [], "new": []}
    models = set()
    run_hashes = set()
    for path in answer_paths:
        data = json.loads(Path(path).read_bytes())
        signature = sha256(json.dumps(data, sort_keys=True).encode("utf-8"))
        if signature in run_hashes:
            raise SystemExit(f"{path} duplicates an answer run.")
        run_hashes.add(signature)
        if data["evidence_sha256"] != sha256(frozen_bytes):
            raise SystemExit(f"{path} was answered from different passages.")
        if data["instructions"] != instructions(data["prompt"]):
            raise SystemExit(f"{path} does not contain the {data['prompt']} prompt.")
        rows = {(row["method"], row["id"]): row for row in data["answers"]}
        if len(rows) != len(data["answers"]) or set(rows) != set(keys):
            raise SystemExit(f"{path} does not contain exactly the frozen cases.")
        models.add(data["answer_model"])
        runs[data["prompt"]].append(rows | {"file": Path(path).name})
    if len(models) != 1:
        raise SystemExit("The answer files were generated with different models.")
    if len(runs["old"]) < 2 or len(runs["new"]) < 2:
        raise SystemExit("Give at least two runs per prompt.")

    annotation_file = Path(annotations_path)
    if not annotation_file.exists():
        annotation_file.write_text('{"schema_version": 1, "claims": []}\n')
    annotations = load_annotations(annotation_file)
    for note in annotations.values():
        # Whether the claim says the book leaves the requested detail open.
        if not isinstance(note.get("gap"), bool):
            raise SystemExit(f"Annotation {note['key']} needs gap: true or false.")
    pending: dict[str, dict] = {}
    scores = []
    sources = {}
    for entry in frozen["entries"]:
        _, payload, _ = prepare_generation(entry["question"], entry["passages"])
        source: dict[int, list[str]] = {}
        for passage, submitted in zip(
            entry["passages"], payload["passages"], strict=True
        ):
            source.setdefault(passage["page"], []).append(submitted["text"])
        sources[entry["method"], entry["id"]] = source
        row = {key: entry[key] for key in ("id", "group", "method", "question")}
        for prompt, prompt_runs in runs.items():
            row[prompt] = []
            for run in prompt_runs:
                answered = run[entry["method"], entry["id"]]
                score = score_quality(
                    entry["id"],
                    answered["claims"],
                    entry["evidence"],
                    entry["shown"],
                    annotations,
                    source,
                )
                label = outcome(score)
                row["expected"] = score["expected"]
                row[prompt].append(
                    {
                        "file": run["file"],
                        "outcome": label,
                        "correct": correct(score["expected"], label),
                        "gap": [
                            bool(c["annotation"] and c["annotation"].get("gap"))
                            for c in score["claims"]
                        ],
                        "coverage": score["coverage"],
                        "seconds": answered["seconds"],
                        "claims": answered["claims"],
                        "keys": [c["key"] for c in score["claims"]],
                    }
                )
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
                            "gap": "TODO",
                            "note": "",
                            "review": "todo",
                        }
        scores.append(row)
    if pending:
        data = json.loads(annotation_file.read_text(encoding="utf-8"))
        existing = {entry["key"] for entry in data["claims"]}
        data["claims"] += [e for k, e in pending.items() if k not in existing]
        annotation_file.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"{len(pending)} claims need annotations in {annotation_file}.")

    lines = ["# General-only questions: production and candidate prompts\n"]
    lines.append(
        f"\nEvery run answered from `{Path(evidence_path).name}` (sha256 "
        f"`{sha256(frozen_bytes)[:12]}`). Runs: "
        + "; ".join(
            f"{p}: " + ", ".join(f"`{r['file']}`" for r in runs[p]) for p in runs
        )
        + ". Expected: answer with the supported guidance when a supported "
        "location is shown, otherwise abstain.\n"
    )
    drafts = sum(
        note["review"] == "draft"
        for note in annotations.values()
        if note["key"]
        in {k for row in scores for p in runs for r in row[p] for k in r["keys"]}
    )
    if drafts or pending:
        lines.append(
            f"\n**{drafts} claims rest on draft annotations"
            + (f" and {len(pending)} are unannotated" if pending else "")
            + "; outcomes are provisional until a person reviews them.**\n"
        )
    lines.append(
        "\n## Outcomes\n\nOne row per prompt and run; each cell counts answers "
        "(BM25 and hybrid together). *Correct* is useful guidance where an "
        "answer was expected, an abstention otherwise. *Says unspecified* "
        "counts answers with a claim saying the book does not give the "
        "detail.\n\n| Group | Prompt | Run | "
        + " | ".join(o.capitalize() for o in OUTCOMES)
        + " | Correct | Says unspecified |\n| --- | --- | --- |"
        + " --- |" * (len(OUTCOMES) + 2)
        + "\n"
    )
    summary: dict = {}
    for group in GROUPS:
        group_rows = [row for row in scores if row["group"] == group]
        for prompt in runs:
            for index in range(len(runs[prompt])):
                answers_ = [row[prompt][index] for row in group_rows]
                counts = Counter(a["outcome"] for a in answers_)
                right = sum(a["correct"] is True for a in answers_)
                gaps = sum(any(a["gap"]) for a in answers_)
                summary.setdefault(group, {}).setdefault(prompt, []).append(
                    dict(counts)
                    | {
                        "correct": right,
                        "says_unspecified": gaps,
                        "answers": len(answers_),
                    }
                )
                lines.append(
                    f"| {group} | {prompt} | {index + 1} | "
                    + " | ".join(str(counts[o]) for o in OUTCOMES)
                    + f" | {right}/{len(answers_)} | {gaps} |\n"
                )
    median_seconds = {
        prompt: statistics.median(
            answer["seconds"] for row in scores for answer in row[prompt]
        )
        for prompt in runs
    }
    lines.append(
        "\nMedian seconds per answer: "
        + ", ".join(f"{p} {median_seconds[p]:.2f}" for p in runs)
        + ".\n"
    )

    def verdict(row: dict) -> str:
        before = [a["correct"] for a in row["old"]]
        after = [a["correct"] for a in row["new"]]
        if None in before or None in after:
            return "unreviewed"
        if all(before) and not all(after):
            return "regression"
        if not any(before) and any(after):
            return "fixed" if all(after) else "fixed in some runs"
        if any(before) and not any(after):
            return "regression"
        if before != after:
            return "unstable"
        if [a["outcome"] for a in row["old"]] != [a["outcome"] for a in row["new"]]:
            return "changed, same correctness"
        return "same"

    changes = [(row, verdict(row)) for row in scores]
    lines.append(
        "\n## Changes per case\n\n*Regression*: the candidate is wrong in a run "
        "where production was right in every run, or never right where "
        "production sometimes was.\n\n| Case | Group | Method | Expected | "
        "Production runs | Candidate runs | Change |\n| --- | --- | --- | --- | "
        "--- | --- | --- |\n"
    )
    for row, change in changes:
        if change == "same":
            continue
        lines.append(
            f"| {row['id']} | {row['group']} | {row['method']} | {row['expected']} | "
            + ", ".join(a["outcome"] for a in row["old"])
            + " | "
            + ", ".join(a["outcome"] for a in row["new"])
            + f" | {change} |\n"
        )
    unchanged = sum(change == "same" for _, change in changes)
    lines.append(f"\n{unchanged} case-method pairs had the same result in every run.\n")

    def answer_table(row: dict, prompt: str, index: int) -> list[str]:
        result = row[prompt][index]
        head = f"\n{prompt} run {index + 1} ({result['outcome']}):"
        if not result["claims"]:
            return [head + "\n"]
        out = [head + "\n\n| Claim | Annotation | Cited text |\n| --- | --- | --- |\n"]
        for claim, key in zip(result["claims"], result["keys"], strict=True):
            note = annotations.get(key)
            label = (
                "unreviewed"
                if note is None
                else f"{note['relevance']}, {note['support']}"
                + (", says unspecified" if note.get("gap") is True else "")
                + (f": {note['note']}" if note.get("note") else "")
                + (" *(draft)*" if note["review"] == "draft" else "")
            )
            text = claim["text"].replace("|", "\\|")
            source = sources[row["method"], row["id"]]
            out.append(f"| {text} | {label} | {cited_text(claim, source)} |\n")
        return out

    lines.append("\n## Regressions and fixes, claim by claim\n")
    for row, change in changes:
        if change in {"same", "unreviewed"}:
            continue
        lines.append(
            f"\n### {row['id']} ({row['group']}, {row['method']}): {change}\n\n"
            f"Q: {row['question']}\n\nExpected: {row['expected']}\n"
        )
        for prompt in runs:
            for index in range(len(runs[prompt])):
                lines += answer_table(row, prompt, index)
    lines.append("\n## All answers\n")
    for row in scores:
        lines.append(
            f"\n### {row['id']} ({row['group']}, {row['method']})\n\n"
            f"Q: {row['question']}\n\nExpected: {row['expected']}\n"
        )
        for prompt in runs:
            for index in range(len(runs[prompt])):
                lines += answer_table(row, prompt, index)
    Path(review_path).write_text("".join(lines), encoding="utf-8")
    Path(scores_path).write_text(
        json.dumps(
            {
                "summary": summary,
                "median_seconds": median_seconds,
                "cases": [
                    {
                        key: value
                        for key, value in row.items()
                        if key not in ("old", "new", "question")
                    }
                    | {
                        prompt: [
                            {k: a[k] for k in ("file", "outcome", "correct", "keys")}
                            for a in row[prompt]
                        ]
                        for prompt in runs
                    }
                    | {"change": change}
                    for row, change in changes
                ],
            },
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
