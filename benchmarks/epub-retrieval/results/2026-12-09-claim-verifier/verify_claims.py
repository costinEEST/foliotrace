"""Prototype a claim verifier offline, on claims the answer model already wrote.

Usage:
    python -I verify_claims.py collect <repo> <data-dir> <claims.json>
    python -I verify_claims.py verify <repo> <claims.json> <v1|v2> <verdicts.json> [ids]
    python -I verify_claims.py report <repo> <claims.json> <reference.json> \
        <verdicts.json> <review.md> <summary.json>

collect gathers every distinct claim from the saved answer runs of 7 and 8
December, with the question and the exact text of the passages it cites, as
the answer model received them. Passages are retrieved again and checked
against the saved evidence, so the cited text is what the model saw.

verify asks the local model two independent questions per claim, in separate
calls: does the claim answer the reader's question (it sees the question and
the claim, not the passage), and does the cited text support the claim (it
sees the claim and the cited text, not the question). Each check returns a
verdict, yes, no or unsure, and a short reason. Claims and citations are kept
as they were. Nothing here is used by the app.

report compares the verdicts with the reference annotations, separately for
the tuning claims (h4, s04-reader, rt5) and the evaluation claims.
"""

import asyncio
import hashlib
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

ARTIFACTS = Path(__file__).resolve().parent
RESULTS = ARTIFACTS.parent
TUNING = {"h4", "s04-reader", "rt5"}
VERDICTS = ("yes", "no", "unsure")

# Saved runs: (file, prompt label, reader of its answers).
RUNS = [
    ("2026-12-07/run-2-answers-rescored.json", "old"),
    ("2026-12-07-prompt/old-partial.json", "old"),
    ("2026-12-07-prompt/new-targeted.json", "new"),
    ("2026-12-07-prompt/new-supported.json", "new"),
    ("2026-12-08-answer-quality/old.json", "old"),
    ("2026-12-08-answer-quality/new.json", "new"),
    ("2026-12-08-answer-quality/repeat-old.json", "old"),
    ("2026-12-08-answer-quality/repeat-new.json", "new"),
]

RELEVANCE_INSTRUCTIONS = """You check one claim from an answer about a book.
Decide only whether the claim answers the reader's question or part of it.
Do not judge whether the claim is true; you are not shown the book.
Answer "yes" when the claim gives information the reader asked for, even if
it covers only part of a two-part question. Answer "no" when it is about a
different question or a neighbouring topic, even if it uses the same words.
Answer "unsure" only when you cannot tell.
Give a reason of at most 25 words. Return only JSON."""

SUPPORT_INSTRUCTIONS = """You check one claim against the passage text it cites.
Decide only whether the cited text states the claim. Ignore whether the claim
is useful; you are not shown the question.
Answer "yes" when every fact, number, name and causal link in the claim is
stated in the cited text or is a faithful paraphrase of it.
Answer "no" when the claim adds a specific the text does not give, merges
alternatives into one, reverses a condition, or states a cause or effect the
text does not state.
Answer "unsure" only when you cannot tell.
Give a reason of at most 25 words. Return only JSON."""

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": list(VERDICTS)},
        "reason": {"type": "string"},
    },
    "required": ["verdict", "reason"],
}

# Version 2, after the tuning claims: make the model name both topics before
# judging relevance, and quote the text for every part of a claim before
# judging support. Quotes are checked against the cited text in code.
RELEVANCE_INSTRUCTIONS_V2 = """You check one claim from an answer about a book.
Decide only whether the claim answers the reader's question or part of it.
Do not judge whether the claim is true; you are not shown the book.
First write, in a few words, what the reader asks for ("asks"), then what the
claim tells them ("tells"). Compare the two things, not the words they share:
a claim about a different thing that uses the same words does not answer the
question. For example, if the reader asks which database to choose, a claim
about how to back up a database does not answer it.
Answer "yes" when "tells" gives the reader something "asks" requests, even
if only part of a two-part question. Answer "no" when it is about a different
thing. Answer "unsure" only when you cannot tell.
Give a reason of at most 25 words. Return only JSON."""

SUPPORT_INSTRUCTIONS_V2 = """You check one claim against the passage text it cites.
Decide only whether the cited text states the claim. You are not shown the
question.
Split the claim into its separate assertions: each fact, number, name,
instruction, and each causal or purpose link ("so", "because", "to ensure").
For each assertion, copy the shortest exact sentence fragment from the cited
text that states it, or "" if there is none. Copy characters exactly.
Answer "yes" only when every assertion has a fragment that states it.
Answer "no" when any assertion has no fragment, including a purpose or cause
the text does not give and two alternatives joined as if one causes the
other. Answer "unsure" only when you cannot tell.
Give a reason of at most 25 words. Return only JSON."""

RELEVANCE_SCHEMA_V2 = {
    "type": "object",
    "properties": {
        "asks": {"type": "string"},
        "tells": {"type": "string"},
        "verdict": {"type": "string", "enum": list(VERDICTS)},
        "reason": {"type": "string"},
    },
    "required": ["asks", "tells", "verdict", "reason"],
}

SUPPORT_SCHEMA_V2 = {
    "type": "object",
    "properties": {
        "assertions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "assertion": {"type": "string"},
                    "fragment": {"type": "string"},
                },
                "required": ["assertion", "fragment"],
            },
        },
        "verdict": {"type": "string", "enum": list(VERDICTS)},
        "reason": {"type": "string"},
    },
    "required": ["assertions", "verdict", "reason"],
}

VERSIONS = {
    "v1": (RELEVANCE_INSTRUCTIONS, SCHEMA, SUPPORT_INSTRUCTIONS, SCHEMA, 160),
    "v2": (
        RELEVANCE_INSTRUCTIONS_V2,
        RELEVANCE_SCHEMA_V2,
        SUPPORT_INSTRUCTIONS_V2,
        SUPPORT_SCHEMA_V2,
        400,
    ),
}


def check_fragments(result: dict, cited: str) -> dict:
    """A "yes" needs every quoted fragment to occur in the cited text.

    A fragment the model could not copy from the text means its "yes" rests
    on something the text does not say, so the verdict becomes "unsure".
    """
    if result["verdict"] != "yes":
        return result
    assertions = result.get("assertions")
    if (
        not isinstance(assertions, list)
        or not assertions
        or any(
            not isinstance(item, dict)
            or not isinstance(item.get("assertion"), str)
            or not isinstance(item.get("fragment"), str)
            for item in assertions
        )
    ):
        return result | {
            "verdict": "unsure",
            "reason": "Missing or malformed quoted evidence.",
        }
    text = squash(cited).casefold()
    missing = [
        a["assertion"]
        for a in assertions
        if not a["fragment"].strip() or squash(a["fragment"]).casefold() not in text
    ]
    if missing:
        return result | {
            "verdict": "unsure",
            "reason": f"{result['reason']} [fragment not in cited text for: "
            + "; ".join(missing)[:200]
            + "]",
        }
    return result


def squash(text: str) -> str:
    return " ".join(text.split())


def claim_id(case: str, text: str, pages: list[int], cited: dict) -> str:
    raw = json.dumps(
        [
            case,
            squash(text),
            sorted(pages),
            [[squash(t) for t in cited[str(p)]] for p in sorted(pages)],
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def questions(cases: dict) -> dict[str, dict]:
    known = {case["id"]: case for case in cases["whole_book"]}
    known |= {case["id"]: case for case in cases["partial"]}
    known |= {case["id"]: case for case in cases["answer_held_out"]}
    return known


def collect(repo: str, data_dir: str, out: str) -> None:
    from backend.answers import prepare_generation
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
    layout = import_fixture(library, build_epub())
    cases = load_cases()
    known = questions(cases)
    saved = json.loads((RESULTS / "2026-12-07/run-1-retrieval.json").read_text())
    model = saved["settings"]["embedding_model"]
    asyncio.run(QueryEmbedder(model).warm())
    retriever = HybridRetriever(
        model, RememberingEmbedder(QueryEmbedder(model, timeout=60))
    )
    hybrid, _ = hybrid_retrievers(library, layout.book_id, retriever)
    methods = {"bm25": bm25_retriever(library, layout.book_id), "hybrid": hybrid}
    frozen = json.loads(
        (RESULTS / "2026-12-08-answer-quality/evidence.json").read_text()
    )
    tops = {(e["method"], e["id"]): e["top"] for e in frozen["entries"]}
    for name in methods:
        for row in saved["results"][name]:
            tops.setdefault((name, row["id"]), row["top"])

    sources: dict[tuple[str, str], dict[int, list[str]]] = {}

    def source(method: str, case: str) -> dict[int, list[str]]:
        if (method, case) not in sources:
            query = known[case] | {"set": "any"}
            query.setdefault("evidence", [])
            (row,) = measure([query], layout, methods[method])
            if (method, case) in tops and row.top != tops[method, case]:
                raise SystemExit(f"{method} {case}: evidence differs from the archive")
            _, payload, _ = prepare_generation(row.question, row.passages)
            texts: dict[int, list[str]] = {}
            for passage, sent in zip(row.passages, payload["passages"], strict=True):
                texts.setdefault(passage["page"], []).append(sent["text"])
            sources[method, case] = texts
        return sources[method, case]

    claims: dict[str, dict] = {}
    for name, prompt in RUNS:
        data = json.loads((RESULTS / name).read_text(encoding="utf-8"))
        answers = data["answers"]
        rows = (
            [r | {"method": m} for m in ("bm25", "hybrid") for r in answers[m]]
            if isinstance(answers, dict)
            else answers
        )
        for row in rows:
            if row["id"] not in known:
                continue  # one-location answers use a different prompt
            for claim in row["claims"] or []:
                texts = source(row["method"], row["id"])
                cited = {str(p): texts[p] for p in claim["pages"]}
                key = claim_id(row["id"], claim["text"], claim["pages"], cited)
                entry = claims.setdefault(
                    key,
                    {
                        "id": key,
                        "case": row["id"],
                        "split": "tuning" if row["id"] in TUNING else "evaluation",
                        "question": known[row["id"]]["question"],
                        "claim": claim["text"],
                        "pages": claim["pages"],
                        "cited": cited,
                        "seen_in": [],
                    },
                )
                entry["seen_in"].append(f"{name} {prompt} {row['method']}")
    Path(out).write_text(
        json.dumps(list(claims.values()), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Collected {len(claims)} distinct claims to {out}")


async def ask(
    instructions: str, payload: dict, schema: dict = SCHEMA, tokens: int = 160
) -> tuple[dict, float]:
    import httpx

    from backend.answers import CHAT_URL, ollama_model

    request = {
        "model": ollama_model(),
        "stream": False,
        "think": False,
        "format": schema,
        "options": {"num_ctx": 8192, "num_predict": tokens, "temperature": 0},
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    }
    started = perf_counter()
    async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
        response = await client.post(CHAT_URL, json=request)
        response.raise_for_status()
    seconds = perf_counter() - started
    try:
        result = json.loads(response.json()["message"]["content"])
        if (
            not isinstance(result, dict)
            or result.get("verdict") not in VERDICTS
            or not isinstance(result.get("reason"), str)
            or not result["reason"].strip()
        ):
            raise ValueError("verdict or reason is missing or invalid")
    except (KeyError, TypeError, ValueError) as error:
        result = {"verdict": "unsure", "reason": f"unreadable reply: {error}"}
    return result, seconds


def verify(claims_path: str, version: str, out: str, only: str = "") -> None:
    from backend.answers import ollama_model

    relevance_prompt, relevance_schema, support_prompt, support_schema, tokens = (
        VERSIONS[version]
    )
    claims_bytes = Path(claims_path).read_bytes()
    claims = json.loads(claims_bytes)
    wanted = set(only.split(",")) if only else None
    rows = []
    for claim in claims:
        if wanted and claim["id"] not in wanted and claim["case"] not in wanted:
            continue
        relevance, relevance_seconds = asyncio.run(
            ask(
                relevance_prompt,
                {"question": claim["question"], "claim": claim["claim"]},
                relevance_schema,
                tokens,
            )
        )
        cited = "\n\n".join(
            t for page in claim["pages"] for t in claim["cited"][str(page)]
        )
        support, support_seconds = asyncio.run(
            ask(
                support_prompt,
                {"claim": claim["claim"], "cited_text": cited},
                support_schema,
                tokens,
            )
        )
        if version == "v2":
            support = check_fragments(support, cited)
        rows.append(
            {
                "id": claim["id"],
                "case": claim["case"],
                "relevance": relevance,
                "support": support,
                "seconds": {
                    "relevance": round(relevance_seconds, 2),
                    "support": round(support_seconds, 2),
                },
            }
        )
        print(
            f"{claim['case']} {claim['id']}: relevance {relevance['verdict']}, "
            f"support {support['verdict']} "
            f"({relevance_seconds:.1f} s + {support_seconds:.1f} s)",
            flush=True,
        )
    Path(out).write_text(
        json.dumps(
            {
                "model": ollama_model(),
                "version": version,
                "relevance_instructions": relevance_prompt,
                "support_instructions": support_prompt,
                "claims_sha256": hashlib.sha256(claims_bytes).hexdigest(),
                "verdicts": rows,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def outcome(reference: dict, verdict: dict) -> str:
    """Compare one claim: caught, missed, kept, dropped, or unsure."""
    bad = reference["relevance"] == "off-topic" or reference["support"] != "supported"
    checks = (verdict["relevance"]["verdict"], verdict["support"]["verdict"])
    if "no" in checks:
        return "caught" if bad else "dropped"
    if "unsure" in checks:
        return "unsure"
    return "missed" if bad else "kept"


def report(
    claims_path: str,
    reference_path: str,
    verdicts_path: str,
    review_path: str,
    summary_path: str,
) -> None:
    claims_bytes = Path(claims_path).read_bytes()
    claim_rows = json.loads(claims_bytes)
    reference_rows = json.loads(Path(reference_path).read_text(encoding="utf-8"))[
        "claims"
    ]
    data = json.loads(Path(verdicts_path).read_text(encoding="utf-8"))
    if data["claims_sha256"] != hashlib.sha256(claims_bytes).hexdigest():
        raise SystemExit("The verdicts were made for a different claims file.")
    claims = {c["id"]: c for c in claim_rows}
    reference = {r["id"]: r for r in reference_rows}
    verdicts = {v["id"]: v for v in data["verdicts"]}
    if any(
        len(index) != len(rows)
        for index, rows in (
            (claims, claim_rows),
            (reference, reference_rows),
            (verdicts, data["verdicts"]),
        )
    ):
        raise SystemExit("Duplicate claim IDs in claims, references or verdicts.")
    if (
        claims.keys() != reference.keys()
        or not verdicts
        or verdicts.keys() - claims.keys()
    ):
        raise SystemExit(
            "References must cover the claims exactly and verdicts must match known claims."
        )
    for key, row in reference.items():
        claim = claims[key]
        if (
            any(row[field] != claim[field] for field in ("case", "claim", "split"))
            or row["review"] not in {"draft", "human"}
            or row["relevance"] not in {"relevant", "off-topic"}
            or row["support"] not in {"supported", "unsupported detail", "unsupported"}
        ):
            raise SystemExit(f"Invalid reference for claim {key}.")
    for key, row in verdicts.items():
        if row["case"] != claims[key]["case"] or any(
            row[axis]["verdict"] not in VERDICTS for axis in ("relevance", "support")
        ):
            raise SystemExit(f"Invalid verdict for claim {key}.")
    summary: dict[str, dict] = {}
    lines = ["# Claim verifier: verdicts against the reference annotations\n"]
    if len(verdicts) != len(claims):
        lines.append(
            f"\nPartial run: {len(verdicts)} of {len(claims)} claims checked.\n"
        )
    drafts = sum(reference[key]["review"] == "draft" for key in verdicts)
    if drafts:
        lines.append(
            f"\n**{drafts} of {len(verdicts)} reference annotations are drafts; "
            "these counts are provisional until a person reviews them.**\n"
        )
    for split in ("tuning", "evaluation"):
        ids = [i for i in claims if claims[i]["split"] == split and i in verdicts]
        if not ids:
            continue
        counts = {k: 0 for k in ("caught", "missed", "kept", "dropped", "unsure")}
        per_check = {"relevance": {}, "support": {}}
        for i in ids:
            counts[outcome(reference[i], verdicts[i])] += 1
            for check in per_check:
                ref = reference[i][check]
                good = ref in {"relevant", "supported"}
                said = verdicts[i][check]["verdict"]
                key = f"{'good' if good else 'bad'}->{said}"
                per_check[check][key] = per_check[check].get(key, 0) + 1
        bad = sum(
            reference[i]["relevance"] == "off-topic"
            or reference[i]["support"] != "supported"
            for i in ids
        )
        seconds = [
            v["seconds"]["relevance"] + v["seconds"]["support"]
            for v in (verdicts[i] for i in ids)
        ]
        summary[split] = {
            "claims": len(ids),
            "bad": bad,
            "good": len(ids) - bad,
            **counts,
            "per_check": per_check,
            "seconds_per_claim_median": round(statistics.median(seconds), 2),
            "seconds_per_claim_max": round(max(seconds), 2),
        }
        lines.append(
            f"\n## {split.title()} claims\n\n"
            f"{len(ids)} claims, {bad} bad by the reference. "
            f"Caught {counts['caught']} of {bad} bad; missed {counts['missed']}; "
            f"dropped {counts['dropped']} of {len(ids) - bad} good; "
            f"unsure {counts['unsure']}. Verifier time per claim: median "
            f"{summary[split]['seconds_per_claim_median']} s, max "
            f"{summary[split]['seconds_per_claim_max']} s (two calls).\n"
        )
        lines.append(
            "\n| Outcome | Case | Claim | Reference | Relevance check | Support check | Cited text |\n"
            "| --- | --- | --- | --- | --- | --- | --- |\n"
        )
        order = ["caught", "missed", "dropped", "unsure", "kept"]
        for i in sorted(
            ids,
            key=lambda i: (
                order.index(outcome(reference[i], verdicts[i])),
                claims[i]["case"],
            ),
        ):
            c, r, v = claims[i], reference[i], verdicts[i]
            relevance_reason = squash(v["relevance"]["reason"]).replace("|", "\\|")
            support_reason = squash(v["support"]["reason"]).replace("|", "\\|")
            cited = "<br>".join(
                f"**Location {p}:** {squash(t)}"
                for p in c["pages"]
                for t in c["cited"][str(p)]
            ).replace("|", "\\|")
            lines.append(
                f"| {outcome(r, v)} | {c['case']} | {c['claim'].replace('|', '\\|')} "
                f"| {r['relevance']}, {r['support']}{' (draft)' if r['review'] == 'draft' else ''} "
                f"| {v['relevance']['verdict']}: {relevance_reason} "
                f"| {v['support']['verdict']}: {support_reason} | {cited} |\n"
            )
    Path(review_path).write_text("".join(lines), encoding="utf-8")
    Path(summary_path).write_text(json.dumps(summary, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: {x: y for x, y in v.items() if x != "per_check"}
                for k, v in summary.items()
            },
            indent=1,
        )
    )


def main() -> None:
    command, repo, *rest = sys.argv[1:]
    sys.path.insert(0, repo)
    if command == "collect":
        collect(repo, *rest)
    elif command == "verify":
        verify(*rest)
    elif command == "report":
        report(*rest)
    else:
        raise SystemExit("Use collect, verify or report.")


if __name__ == "__main__":
    main()
