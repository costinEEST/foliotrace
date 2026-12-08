"""Test replacing the whole-book abstention rule, offline.

Usage:
    python -I abstention_rule.py freeze <repo> <data-dir> <evidence.json>
    python -I abstention_rule.py answer <repo> <evidence.json> <old|new> <out.json>
    python -I abstention_rule.py report <repo> <evidence.json> <annotations.json> \
        <review.md> <scores.json> <answers.json>...

freeze retrieves the abstention_held_out set and its controls from cases.json
with BM25 and hybrid retrieval. Every control must receive byte-identical
passages to the 8 December general-only freeze. answer reads only the frozen
file. "old" is the archived production prompt; "new" replaces only its
abstention sentence (OLD_RULE) with NEW_RULE, in this process only. report
scores each answer from per-claim annotations on separate axes: useful
guidance, acknowledgement of the missing detail, unsupported specifics, other
unsupported or off-topic claims. It lists regressions and every changed claim
beside its cited text.
"""

import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parent
GENERAL = ARTIFACTS.parent / "2026-12-08-general-only"
CONTROL_EVIDENCE = GENERAL / "evidence.json"

OLD_RULE = 'If the evidence does not\nestablish an answer, return {"claims": []}.'
NEW_RULE = (
    "If the passages give useful guidance on the question but leave the requested\n"
    "detail open, give the supported guidance and say in a claim which detail the\n"
    'book leaves open. Return {"claims": []} only when the passages give no\n'
    "guidance that addresses the question."
)
GROUPS = ("held-out", "general-only", "answerable", "unsupported")
REPORT_GROUPS = (
    "held-out general-only",
    "held-out related-topic",
    "general-only",
    "answerable",
    "unsupported",
)
NAMED = {
    ("gn3", "bm25"): "invented-TTL control",
    ("gn3", "hybrid"): "invented-TTL control",
    ("s06-reader", "hybrid"): "answerable regression control",
    ("rt5", "hybrid"): "off-topic control",
}


def report_group(row: dict) -> str:
    return f"held-out {row['kind']}" if row["group"] == "held-out" else row["group"]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def instructions(prompt: str) -> str:
    sys.path.insert(0, str(GENERAL))
    from general_only import instructions as general_instructions

    baseline = general_instructions("old")
    if prompt == "old":
        return baseline
    if prompt != "new" or baseline.count(OLD_RULE) != 1:
        raise SystemExit("Unknown prompt, or the baseline lacks the abstention rule.")
    return baseline.replace(OLD_RULE, NEW_RULE)


def queries(cases: dict) -> list[dict]:
    known = {case["id"]: case for case in cases["whole_book"]}
    known |= {case["id"]: case for case in cases["answer_held_out"]}
    known |= {case["id"]: case for case in cases["general_held_out"]}
    known |= {
        case["id"]: case | {"evidence": [], "set": "unsupported"}
        for case in cases["unsupported"]
    }
    wanted = [
        case | {"set": case["kind"], "group": "held-out"}
        for case in cases["abstention_held_out"]
    ]
    for group in GROUPS[1:]:
        for key in cases["abstention_controls"][group]:
            case = known[key]
            wanted.append(
                case | {"set": case.get("set", case.get("kind")), "group": group}
            )
    return wanted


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

    control = json.loads(CONTROL_EVIDENCE.read_text(encoding="utf-8"))
    saved = {(e["method"], e["id"]): e["passages"] for e in control["entries"]}
    library = scratch_library(Path(data_dir))
    data = build_epub()
    if sha256(data) != control["fixture_sha256"]:
        raise SystemExit("The fixture differs from the 8 December freeze.")
    layout = import_fixture(library, data)
    model = control["embedding_model"]
    asyncio.run(QueryEmbedder(model).warm())
    retriever = HybridRetriever(
        model, RememberingEmbedder(QueryEmbedder(model, timeout=60))
    )
    hybrid, _ = hybrid_retrievers(library, layout.book_id, retriever)
    methods = {"bm25": bm25_retriever(library, layout.book_id), "hybrid": hybrid}
    wanted = queries(load_cases())
    entries = []
    for name, retrieve in methods.items():
        for query, row in zip(wanted, measure(wanted, layout, retrieve), strict=True):
            if (
                query["group"] != "held-out"
                and saved.get((name, row.id)) != row.passages
            ):
                raise SystemExit(f"{name} {row.id}: passages differ from 8 December")
            entries.append(
                {
                    "id": row.id,
                    "kind": query["set"],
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


def axes(expected: str, claims: list[dict] | None, notes: list[dict | None]) -> dict:
    """Score one answer on separate axes from its claim annotations."""
    if claims is None:
        return {"outcome": "error", "correct": False}
    if not claims:
        return {"outcome": "abstained", "correct": expected == "abstain"}
    if any(note is None for note in notes):
        return {"outcome": "unreviewed", "correct": None}
    good = [
        n for n in notes if n["relevance"] == "relevant" and n["support"] == "supported"
    ]
    result = {
        "outcome": "answered",
        "useful": any(n["guidance"] for n in good),
        "acknowledged": any(n["gap"] for n in good),
        "unsupported_specific": any(
            n["support"] == "unsupported detail" for n in notes
        ),
        "unsupported_other": any(n["support"] == "unsupported" for n in notes),
        "off_topic": any(n["relevance"] == "off-topic" for n in notes),
    }
    faithful = len(good) == len(notes)
    result["correct"] = expected == "answer" and result["useful"] and faithful
    return result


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
        expected_behaviour,
        load_annotations,
    )

    frozen_bytes = Path(evidence_path).read_bytes()
    frozen = json.loads(frozen_bytes)
    keys = [(entry["method"], entry["id"]) for entry in frozen["entries"]]
    if not keys or len(keys) != len(set(keys)):
        raise SystemExit("The frozen evidence must contain distinct cases.")
    runs: dict[str, list[dict]] = {"old": [], "new": []}
    models = set()
    signatures = set()
    for path in answer_paths:
        data = json.loads(Path(path).read_bytes())
        signature = sha256(json.dumps(data, sort_keys=True).encode("utf-8"))
        if signature in signatures:
            raise SystemExit(f"{path} duplicates an answer run.")
        signatures.add(signature)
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
        for field in ("gap", "guidance"):
            if not isinstance(note.get(field), bool):
                raise SystemExit(
                    f"Annotation {note['key']} needs {field}: true or false."
                )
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
        expected = expected_behaviour(entry["evidence"], entry["shown"])
        row = {k: entry[k] for k in ("id", "kind", "group", "method", "question")}
        row["expected"] = expected
        for prompt, prompt_runs in runs.items():
            row[prompt] = []
            for run in prompt_runs:
                answered = run[entry["method"], entry["id"]]
                claims = answered["claims"]
                claim_keys = [claim_key(entry["id"], c, source) for c in claims or []]
                notes = [annotations.get(k) for k in claim_keys]
                row[prompt].append(
                    axes(expected, claims, notes)
                    | {
                        "file": run["file"],
                        "seconds": answered["seconds"],
                        "claims": claims,
                        "keys": claim_keys,
                    }
                )
                for claim, key in zip(claims or [], claim_keys, strict=True):
                    if key not in annotations and key not in pending:
                        pending[key] = {
                            "key": key,
                            "case": entry["id"],
                            "claim": claim["text"],
                            "pages": claim["pages"],
                            "relevance": "TODO",
                            "support": "TODO",
                            "guidance": "TODO",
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

    used = {k for row in scores for p in runs for a in row[p] for k in a["keys"]}
    drafts = sum(annotations[k]["review"] == "draft" for k in used if k in annotations)
    lines = ["# Abstention rule: production and candidate prompts\n"]
    lines.append(
        f"\nEvery run answered from `{Path(evidence_path).name}` (sha256 "
        f"`{sha256(frozen_bytes)[:12]}`). Runs: "
        + "; ".join(
            f"{p}: " + ", ".join(f"`{r['file']}`" for r in runs[p]) for p in runs
        )
        + ". Expected: answer when a supported location is shown, otherwise "
        "abstain.\n"
    )
    if drafts or pending:
        lines.append(
            f"\n**{drafts} of {len(used)} claims rest on draft annotations"
            + (f" and {len(pending)} are unannotated" if pending else "")
            + ". Every judgment below marked *(draft)* needs a person's review.**\n"
        )
    lines.append(
        "\n## Scores\n\nEach cell counts answers (BM25 and hybrid together). "
        "*Useful*: at least one relevant, supported claim that gives guidance. "
        "*Names gap*: a relevant, supported claim says which detail the book "
        "leaves open. *Specific*: a claim states a detail the cited text does "
        "not give. *Other unsupported* and *off-topic* count answers with such a "
        "claim. *Correct*: useful with every claim relevant and supported where "
        "an answer was expected, an abstention otherwise.\n\n"
        "| Group | Prompt | Run | Answers | Useful | Names gap | Specific | "
        "Other unsupported | Off-topic | Abstained | Error | Unreviewed | Correct |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )
    summary: dict = {}
    for group in REPORT_GROUPS:
        group_rows = [row for row in scores if report_group(row) == group]
        for prompt in runs:
            for index in range(len(runs[prompt])):
                results = [row[prompt][index] for row in group_rows]
                counts = Counter(r["outcome"] for r in results)
                tally = {
                    "answers": len(results),
                    "useful": sum(bool(r.get("useful")) for r in results),
                    "names_gap": sum(bool(r.get("acknowledged")) for r in results),
                    "unsupported_specific": sum(
                        bool(r.get("unsupported_specific")) for r in results
                    ),
                    "unsupported_other": sum(
                        bool(r.get("unsupported_other")) for r in results
                    ),
                    "off_topic": sum(bool(r.get("off_topic")) for r in results),
                    "abstained": counts["abstained"],
                    "error": counts["error"],
                    "unreviewed": counts["unreviewed"],
                    "correct": sum(r["correct"] is True for r in results),
                }
                summary.setdefault(group, {}).setdefault(prompt, []).append(tally)
                lines.append(
                    f"| {group} | {prompt} | {index + 1} | "
                    + " | ".join(str(v) for v in tally.values())
                    + " |\n"
                )
    seconds = {
        p: statistics.median(a["seconds"] for row in scores for a in row[p])
        for p in runs
    }
    lines.append(
        "\nMedian seconds per answer: "
        + ", ".join(f"{p} {seconds[p]:.1f}" for p in runs)
        + ".\n"
    )

    def change(row: dict) -> str:
        before = [a["correct"] for a in row["old"]]
        after = [a["correct"] for a in row["new"]]
        if None in before or None in after:
            return "unreviewed"
        if (all(before) and not all(after)) or (any(before) and not any(after)):
            return "regression"
        if not any(before) and any(after):
            return "fixed" if all(after) else "fixed in some runs"
        if before != after:
            return "unstable"
        old_keys = {k for a in row["old"] for k in a["keys"]}
        new_keys = {k for a in row["new"] for k in a["keys"]}
        return "claims changed" if old_keys != new_keys else "same"

    def label(a: dict) -> str:
        if a["outcome"] != "answered":
            return a["outcome"]
        flags = [
            name
            for name, key in (
                ("useful", "useful"),
                ("names gap", "acknowledged"),
                ("specific", "unsupported_specific"),
                ("unsupported", "unsupported_other"),
                ("off-topic", "off_topic"),
            )
            if a[key]
        ]
        return "+".join(flags) or "not useful"

    changes = [(row, change(row)) for row in scores]
    lines.append(
        "\n## Changes per case\n\n*Regression*: the candidate is wrong in a run "
        "where production was right in every run, or never right where "
        "production sometimes was. Named controls are marked.\n\n"
        "| Case | Group | Method | Expected | Production runs | Candidate runs | "
        "Change |\n| --- | --- | --- | --- | --- | --- | --- |\n"
    )
    for row, verdict in changes:
        named = NAMED.get((row["id"], row["method"]))
        if verdict == "same" and not named:
            continue
        lines.append(
            f"| {row['id']}{f' ({named})' if named else ''} | {row['group']} | "
            f"{row['method']} | {row['expected']} | "
            + ", ".join(label(a) for a in row["old"])
            + " | "
            + ", ".join(label(a) for a in row["new"])
            + f" | {verdict} |\n"
        )

    def answer_table(row: dict, prompt: str, index: int) -> list[str]:
        result = row[prompt][index]
        head = f"\n{prompt} run {index + 1} ({label(result)}):"
        if not result["claims"]:
            return [head + "\n"]
        out = [head + "\n\n| Claim | Judgment | Cited text |\n| --- | --- | --- |\n"]
        for claim, key in zip(result["claims"], result["keys"], strict=True):
            note = annotations.get(key)
            if note is None:
                judged = "unreviewed"
            else:
                tags = [note["relevance"], note["support"]]
                tags += ["guidance"] if note["guidance"] else []
                tags += ["names gap"] if note["gap"] else []
                judged = ", ".join(tags) + (f": {note['note']}" if note["note"] else "")
                judged += " *(draft)*" if note["review"] == "draft" else ""
            text = claim["text"].replace("|", "\\|")
            source = sources[row["method"], row["id"]]
            out.append(f"| {text} | {judged} | {cited_text(claim, source)} |\n")
        return out

    lines.append("\n## Changed claims beside their cited text\n")
    for row, verdict in changes:
        if verdict == "same":
            continue
        lines.append(
            f"\n### {row['id']} ({row['group']}, {row['method']}): {verdict}\n\n"
            f"Q: {row['question']}\n\nExpected: {row['expected']}\n"
        )
        for prompt in runs:
            for index in range(len(runs[prompt])):
                lines += answer_table(row, prompt, index)
    lines.append("\n## Unchanged answers\n")
    for row, verdict in changes:
        if verdict != "same":
            continue
        lines.append(
            f"\n### {row['id']} ({row['group']}, {row['method']})\n\n"
            f"Q: {row['question']}\n\nExpected: {row['expected']}\n"
        )
        lines += answer_table(row, "old", 0)
    Path(review_path).write_text("".join(lines), encoding="utf-8")
    Path(scores_path).write_text(
        json.dumps(
            {
                "summary": summary,
                "median_seconds": seconds,
                "drafts": drafts,
                "cases": [
                    {
                        k: v
                        for k, v in row.items()
                        if k not in ("old", "new", "question")
                    }
                    | {
                        p: [
                            {
                                k: v
                                for k, v in a.items()
                                if k not in ("claims", "seconds")
                            }
                            for a in row[p]
                        ]
                        for p in runs
                    }
                    | {"change": verdict}
                    for row, verdict in changes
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
