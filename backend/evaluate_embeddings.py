"""Opt-in experiment: compare BM25, local embeddings and a hybrid of both.

Runs the retrieval benchmark (28 items in book and reader wording, the six
original checks) plus held-out reader questions against three page rankings:

- bm25: the app's keyword ranking, unchanged.
- embeddings: cosine similarity between the question and every passage, using
  an Ollama embedding model.
- hybrid: reciprocal rank fusion of the two rankings.

Production search does not use this experiment. Embeddings are stored in their
own SQLite file in the evaluation data directory.
"""

import hashlib
import json
import math
import sqlite3
import statistics
from array import array
from collections.abc import Callable
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path
from sys import byteorder
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx

from backend.evaluate_retrieval import (
    CASES,
    SAMPLE_SHA256,
    WORDING_CASES,
    WORDINGS,
    evaluation_parser,
    run_evaluation,
)
from backend.library import PASSAGE_TABLE_VERSION, Library, book_passage_table

OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3-embedding:0.6b"
# Models are trained with task prefixes; using the documented ones matters.
QUERY_TEMPLATES = {
    "qwen3-embedding": (
        "Instruct: Given a question about a book, retrieve the passages "
        "that answer it\nQuery: {}"
    ),
    "embeddinggemma": "task: search result | query: {}",
    "nomic-embed-text": "search_query: {}",
}
DOCUMENT_TEMPLATES = {
    "embeddinggemma": "title: none | text: {}",
    "nomic-embed-text": "search_document: {}",
}
BATCH_SIZE = 32
# The usual reciprocal rank fusion constant. It is not tuned on this benchmark.
RRF_K = 60
TOP_K = 5
METHODS = ("bm25", "embeddings", "hybrid")

# Held-out reader questions: items outside WORDING_CASES, written before any
# embedding results were seen. (item, first PDF page, last PDF page, question)
HELD_OUT_CASES: tuple[tuple[int, int, int, str], ...] = (
    (
        5,
        38,
        42,
        "How can I pull the parts of a pair into separate variables in one statement?",
    ),
    (
        8,
        51,
        56,
        "Can I assign a value inside an if condition so I don't compute it twice?",
    ),
    (
        11,
        74,
        84,
        "What is the modern way to insert variables into text when building messages?",
    ),
    (
        14,
        94,
        96,
        "How do I grab just the last three elements of an array-like collection?",
    ),
    (
        22,
        119,
        124,
        "Why does my program crash when I delete entries from a dictionary while looping over it?",
    ),
    (
        29,
        154,
        161,
        "My data lives in dicts inside dicts inside lists and it's getting hard to follow. What should I do?",
    ),
    (
        33,
        172,
        176,
        "Why can't an inner function reassign a variable defined in the outer function?",
    ),
    (
        37,
        188,
        192,
        "How do I force callers to name certain arguments explicitly when they call my function?",
    ),
    (
        61,
        306,
        311,
        "How can an object compute missing fields on demand the first time someone reads them?",
    ),
    (
        67,
        347,
        350,
        "How do I run an external command-line program from Python and read its output?",
    ),
    (
        81,
        431,
        434,
        "When should I add sanity checks that crash if something impossible happens?",
    ),
    (
        88,
        455,
        462,
        "How do I keep the original error visible when I raise a different error while handling it?",
    ),
    (
        98,
        505,
        511,
        "My command-line tool takes seconds to launch because of heavy dependencies. How can it start faster?",
    ),
    (
        113,
        590,
        591,
        "Why does comparing 0.1 + 0.2 to 0.3 fail in my tests, and how should I check results like that?",
    ),
    (
        118,
        609,
        614,
        "How should I describe what my functions do so editors and help() can show it?",
    ),
    (
        124,
        640,
        647,
        "Can I catch type mistakes before running the program, without writing extra tests?",
    ),
)

Embedder = Callable[[list[str]], list[list[float]]]


def template(templates: dict[str, str], model: str) -> str:
    family = model.split(":")[0]
    return templates.get(family, "{}")


def ollama_embedder(client: httpx.Client, model: str) -> Embedder:
    def embed(texts: list[str]) -> list[list[float]]:
        response = client.post(
            "/api/embed", json={"model": model, "input": texts, "truncate": False}
        )
        response.raise_for_status()
        return response.json()["embeddings"]

    return embed


def unit(vector: list[float]) -> array:
    norm = math.sqrt(math.sumprod(vector, vector))
    if not norm or not math.isfinite(norm):
        raise ValueError("The embedding model returned a zero or non-finite vector.")
    return array("f", (value / norm for value in vector))


def index_fingerprint(
    passages: list[sqlite3.Row], book_id: str, model: str, model_digest: str | None
) -> str:
    digest = hashlib.sha256()
    for row in passages:
        digest.update(json.dumps(tuple(row), ensure_ascii=False).encode("utf-8"))
        digest.update(b"\n")
    return json.dumps(
        [
            model,
            model_digest,
            book_id,
            PASSAGE_TABLE_VERSION,
            template(DOCUMENT_TEMPLATES, model),
            byteorder,
            digest.hexdigest(),
        ]
    )


@dataclass
class IndexStats:
    passages: int
    dimensions: int
    build_seconds: float | None  # None when an existing index was reused
    file_bytes: int


class EmbeddingIndex:
    """Unit vectors for every passage in a book's search index."""

    def __init__(self, pages: list[int], vectors: list[array]) -> None:
        self.pages = pages
        self.vectors = vectors

    @classmethod
    def open(
        cls,
        library: Library,
        book_id: str,
        path: Path,
        model: str,
        embed: Embedder,
        *,
        model_digest: str | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> tuple[EmbeddingIndex, IndexStats]:
        with library.connect() as db:
            table = book_passage_table(db, book_id)
            if table is None:
                raise ValueError("The book has no indexed passages.")
            passages = db.execute(
                f"SELECT rowid, page, section, body FROM {table} ORDER BY rowid"
            ).fetchall()
        document = template(DOCUMENT_TEMPLATES, model)
        fingerprint = index_fingerprint(passages, book_id, model, model_digest)
        started = None
        with closing(sqlite3.connect(path)) as store, store:
            store.execute(
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)"
            )
            store.execute(
                "CREATE TABLE IF NOT EXISTS vectors "
                "(position INTEGER PRIMARY KEY, page INTEGER, vector BLOB)"
            )
            saved = store.execute(
                "SELECT value FROM meta WHERE key = 'fingerprint'"
            ).fetchone()
            if saved is None or saved[0] != fingerprint:
                started = perf_counter()
                rows = []
                dimensions = None
                for start in range(0, len(passages), BATCH_SIZE):
                    batch = passages[start : start + BATCH_SIZE]
                    texts = [
                        document.format(
                            f"{section}\n{body}" if section.strip() else body
                        )
                        for _, _, section, body in batch
                    ]
                    for (rowid, page, _, _), vector in zip(
                        batch, embed(texts), strict=True
                    ):
                        normalized = unit(vector)
                        if dimensions is None:
                            dimensions = len(normalized)
                        if len(normalized) != dimensions:
                            raise ValueError(
                                "The embedding model changed vector dimensions during indexing."
                            )
                        rows.append((rowid, page, normalized.tobytes()))
                    if on_progress and (
                        len(rows) % 256 == 0 or len(rows) == len(passages)
                    ):
                        on_progress(len(rows), len(passages))
                store.execute("DELETE FROM vectors")
                store.executemany("INSERT INTO vectors VALUES (?, ?, ?)", rows)
                store.execute(
                    "INSERT OR REPLACE INTO meta VALUES ('fingerprint', ?)",
                    (fingerprint,),
                )
            stored = store.execute(
                "SELECT page, vector FROM vectors ORDER BY position"
            ).fetchall()
        pages = [page for page, _ in stored]
        vectors = [array("f", blob) for _, blob in stored]
        if (
            not vectors
            or len(vectors) != len(passages)
            or any(len(vector) != len(vectors[0]) for vector in vectors)
        ):
            raise ValueError(
                "The embedding index is incomplete. Use a fresh evaluation data directory."
            )
        stats = IndexStats(
            passages=len(vectors),
            dimensions=len(vectors[0]),
            build_seconds=perf_counter() - started if started is not None else None,
            file_bytes=path.stat().st_size,
        )
        return cls(pages, vectors), stats

    def ranked_pages(self, query: array) -> list[int]:
        if len(query) != len(self.vectors[0]):
            raise ValueError(
                "The query and index embeddings have different dimensions."
            )
        scores = sorted(
            (
                (-math.sumprod(query, vector), position)
                for position, vector in enumerate(self.vectors)
            )
        )
        return list(dict.fromkeys(self.pages[position] for _, position in scores))


def fuse(*rankings: list[int], k: int = RRF_K) -> list[int]:
    """Reciprocal rank fusion: pages high in either ranking rise."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, page in enumerate(dict.fromkeys(ranking), start=1):
            scores[page] = scores.get(page, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda page: (-scores[page], page))


@dataclass
class Query:
    set: str  # "book", "reader", "held-out" or "check"
    item: int | None
    question: str
    # Every page group the answer needs; a range case has one group.
    evidence: list[list[int]]


def queries() -> list[Query]:
    found = []
    for item, first, last, *questions in WORDING_CASES:
        for wording, question in zip(WORDINGS, questions, strict=True):
            found.append(Query(wording, item, question, [list(range(first, last + 1))]))
    for item, first, last, question in HELD_OUT_CASES:
        found.append(Query("held-out", item, question, [list(range(first, last + 1))]))
    for question, groups in CASES:
        found.append(Query("check", None, question, [list(group) for group in groups]))
    return found


@dataclass
class Result:
    set: str
    item: int | None
    question: str
    # Rank of the first page that completes the evidence, or None.
    rank: int | None
    top_pages: list[int]
    seconds: float
    evidence: list[list[int]] | None = None

    @property
    def found(self) -> bool:
        return self.rank is not None and self.rank <= TOP_K


def evidence_rank(pages: list[int], evidence: list[list[int]]) -> int | None:
    """The rank at which every evidence group has a page, or None."""
    positions = {page: rank for rank, page in enumerate(pages, start=1)}
    ranks = []
    for group in evidence:
        hits = [positions[page] for page in group if page in positions]
        if not hits:
            return None
        ranks.append(min(hits))
    return max(ranks)


def summarize(results: list[Result]) -> dict[str, dict[str, float | int]]:
    summary = {}
    for name in ("book", "reader", "held-out", "check"):
        group = [result for result in results if result.set == name]
        if not group:
            continue
        summary[name] = {
            "questions": len(group),
            "found_top_five": sum(result.found for result in group),
            "found_first": sum(result.rank == 1 for result in group),
            "mrr": round(
                sum(1 / result.rank for result in group if result.rank) / len(group), 3
            ),
        }
    return summary


def latency(seconds: list[float]) -> dict[str, float]:
    ordered = sorted(seconds)
    return {
        "median_ms": round(statistics.median(ordered) * 1000, 1),
        "p95_ms": round(ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)] * 1000, 1),
    }


def compare(
    baseline: list[Result], other: list[Result]
) -> dict[str, list[dict[str, object]]]:
    changes: dict[str, list[dict[str, object]]] = {"recovered": [], "regressed": []}
    for before, after in zip(baseline, other, strict=True):
        if before.found == after.found:
            continue
        changes["recovered" if after.found else "regressed"].append(
            {
                "set": after.set,
                "item": after.item,
                "question": after.question,
                "rank_before": before.rank,
                "rank_after": after.rank,
            }
        )
    return changes


def run_methods(
    library: Library, book_id: str, index: EmbeddingIndex, embed: Embedder, model: str
) -> dict[str, list[Result]]:
    query_template = template(QUERY_TEMPLATES, model)
    results: dict[str, list[Result]] = {method: [] for method in METHODS}
    for query in queries():
        started = perf_counter()
        keyword = library.ranked_pages(book_id, query.question)
        keyword_seconds = perf_counter() - started

        started = perf_counter()
        vector = unit(embed([query_template.format(query.question)])[0])
        semantic = index.ranked_pages(vector)
        semantic_seconds = perf_counter() - started

        started = perf_counter()
        fused = fuse(keyword, semantic)
        fusion_seconds = perf_counter() - started

        for method, pages, seconds in (
            ("bm25", keyword, keyword_seconds),
            ("embeddings", semantic, semantic_seconds),
            ("hybrid", fused, keyword_seconds + semantic_seconds + fusion_seconds),
        ):
            results[method].append(
                Result(
                    query.set,
                    query.item,
                    query.question,
                    evidence_rank(pages, query.evidence),
                    pages[:TOP_K],
                    seconds,
                    query.evidence,
                )
            )
    return results


def installed_model(client: httpx.Client, model: str) -> tuple[str, int]:
    response = client.get("/api/tags", timeout=10)
    response.raise_for_status()
    name = model if ":" in model.rsplit("/", 1)[-1] else f"{model}:latest"
    for entry in response.json().get("models", []):
        if entry["name"] == name:
            return entry["digest"], entry["size"]
    raise ValueError(f"Ollama model {name} is missing. Run: ollama pull {name}")


def write_reports(
    directory: Path,
    results: dict[str, list[Result]],
    settings: dict[str, object],
    stats: IndexStats,
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for method, method_results in results.items():
        report = {
            "schema_version": 1,
            "method": method,
            "settings": settings,
            "summary": summarize(method_results),
            "latency": latency([result.seconds for result in method_results]),
            "changes_from_bm25": None
            if method == "bm25"
            else compare(results["bm25"], method_results),
            "results": [
                asdict(result) | {"found": result.found} for result in method_results
            ],
        }
        if method != "bm25":
            report["index"] = asdict(stats)
        (directory / f"{method}.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


def print_report(
    results: dict[str, list[Result]], stats: IndexStats, download: int | None
) -> None:
    print(f"{'Method':<11}{'Set':<10}{'Top five':>9}{'First':>7}{'MRR':>7}")
    for method, method_results in results.items():
        for name, row in summarize(method_results).items():
            total = row["questions"]
            print(
                f"{method:<11}{name:<10}{row['found_top_five']:>5}/{total:<3}"
                f"{row['found_first']:>7}{row['mrr']:>7.3f}"
            )
    for method in METHODS[1:]:
        changes = compare(results["bm25"], results[method])
        for kind, entries in changes.items():
            for entry in entries:
                print(
                    f"{method} {kind}: {entry['set']} item {entry['item']} "
                    f"#{entry['rank_before']} -> #{entry['rank_after']}: {entry['question']}"
                )
    for method, method_results in results.items():
        timing = latency([result.seconds for result in method_results])
        print(
            f"{method} query latency: median {timing['median_ms']} ms, "
            f"p95 {timing['p95_ms']} ms"
        )
    built = (
        f"built in {stats.build_seconds:.1f} s"
        if stats.build_seconds is not None
        else "reused"
    )
    size = f"{download / 1e6:.0f} MB" if download else "unknown"
    print(
        f"Embedding index: {stats.passages} passages x {stats.dimensions} dimensions, "
        f"{built}, {stats.file_bytes / 1e6:.1f} MB on disk. Installed model: {size}."
    )


def main() -> int:
    parser = evaluation_parser(__doc__)
    parser.add_argument(
        "--model", default=DEFAULT_MODEL, help="Ollama embedding model to compare"
    )
    parser.add_argument(
        "--json-dir",
        type=Path,
        help="Save bm25.json, embeddings.json and hybrid.json reports here",
    )
    args = parser.parse_args()

    def check(library: Library, book_id: str) -> bool:
        with (
            TemporaryDirectory(prefix="foliotrace-vectors-") as scratch,
            httpx.Client(base_url=OLLAMA_URL, timeout=600, trust_env=False) as client,
        ):
            model_digest, download = installed_model(client, args.model)
            embed = ollama_embedder(client, args.model)
            started = perf_counter()
            embed([template(QUERY_TEMPLATES, args.model).format("warm up")])
            first_embedding_seconds = perf_counter() - started
            print(
                f"First embedding request: {first_embedding_seconds:.1f} s", flush=True
            )
            folder = args.data_dir or Path(scratch)
            slug = args.model.replace(":", "-").replace("/", "-").replace("\\", "-")
            print("Preparing the passage embedding index…", flush=True)
            index, stats = EmbeddingIndex.open(
                library,
                book_id,
                folder / f"embeddings-{slug}.sqlite3",
                args.model,
                embed,
                model_digest=model_digest,
                on_progress=lambda done, total: print(
                    f"Embedded {done}/{total} passages", flush=True
                ),
            )
            print(f"Ranking {len(queries())} queries…", flush=True)
            results = run_methods(library, book_id, index, embed, args.model)
        print_report(results, stats, download)
        if args.json_dir is not None:
            settings = {
                "pdf_sha256": SAMPLE_SHA256,
                "passage_index_version": PASSAGE_TABLE_VERSION,
                "model": args.model,
                "model_digest": model_digest,
                "installed_model_bytes": download,
                "first_embedding_seconds": first_embedding_seconds,
                "rrf_k": RRF_K,
                "top_k": TOP_K,
            }
            write_reports(args.json_dir, results, settings, stats)
            print(f"Saved reports to {args.json_dir}")
        return True

    try:
        return run_evaluation(__doc__, check, parser, args)
    except (ValueError, httpx.HTTPError) as error:
        parser.exit(1, f"Embedding experiment failed: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
