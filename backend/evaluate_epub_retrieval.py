"""Measure EPUB retrieval on a synthetic book with annotated evidence.

The fixture, benchmarks/epub-retrieval/book.md, is a short operations handbook
written for this benchmark and dedicated to the public domain. This script
builds it into an EPUB the same way every time, imports it into a scratch
library and asks the questions in benchmarks/epub-retrieval/cases.json:

- whole-book questions in the book's own words, in a reader's words, needing
  two sections, and a held-out set written before the first run;
- questions about one location, asked with the reader's "This location" scope;
- questions the book cannot answer, with the sections that look related.

Evidence is annotated by section, and each section resolves to the stable
EPUB locations it spans. BM25 always runs. When the local embedding model is
installed in Ollama, the app's own semantic indexer embeds the book and the
same questions run through the app's hybrid retriever. With --answers, the
answer model also answers every question it can, so retrieval misses and
answer-model failures can be told apart.

Production ranking is not changed. This is a measurement, so the exit status
is 0 whenever the run completes.
"""

import argparse
import asyncio
import hashlib
import html
import json
import math
import re
import statistics
import zipfile
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx

from backend.answers import AnswerUnavailable, answer_from_passages, ollama_model
from backend.embeddings import OLLAMA_URL, RRF_K, installed_model
from backend.epub import LOCATION_VERSION, block_text
from backend.hybrid import Fallback, HybridRetriever, QueryEmbedder
from backend.library import (
    PASSAGE_TABLE_VERSION,
    Library,
    book_passage_table,
    book_query,
    fused_ranking,
    passage_query,
)
from backend.semantic_index import (
    EmbeddingUnavailable,
    OllamaEmbeddings,
    SemanticIndexer,
    embedding_model,
)

FIXTURE = Path(__file__).resolve().parent.parent / "benchmarks" / "epub-retrieval"
TOP_K = 5
WHOLE_BOOK_SETS = ("book", "reader", "multi", "held-out")
# ZIP entries carry a timestamp. A fixed one keeps the EPUB byte-identical.
ZIP_TIME = (2024, 1, 1, 0, 0, 0)

# Fixture ---------------------------------------------------------------------

XHTML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<html xmlns="http://www.w3.org/1999/xhtml" '
    'xmlns:epub="http://www.idpf.org/2007/ops" lang="en" xml:lang="en">'
    "<head><title>{title}</title></head><body>{body}</body></html>\n"
)


@dataclass
class Section:
    id: str
    title: str
    linear: bool = True
    # A chapter heading that opens this section's document.
    chapter: str | None = None
    lines: list[str] = field(default_factory=list)


def parse_book(text: str) -> tuple[dict[str, str], list[Section]]:
    """Read book.md: a metadata header, then '# chapter' and '## id | title'."""
    header, body = text.split("\n---\n", 1)
    meta = dict(line.split(": ", 1) for line in header.splitlines() if line.strip())
    sections: list[Section] = []
    chapter = None
    for line in body.splitlines():
        if line.startswith("## "):
            key, title = (part.strip() for part in line[3:].split("|", 1))
            linear = not title.endswith("[nonlinear]")
            title = title.removesuffix("[nonlinear]").strip()
            sections.append(Section(key, title, linear, chapter))
            chapter = None
        elif line.startswith("# "):
            chapter = line[2:].strip()
        elif sections:
            sections[-1].lines.append(line)
    return meta, sections


def section_body(lines: list[str]) -> str:
    """Paragraphs, lists, ``` code, and | tables (first row is the header)."""
    parts: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
        elif line.startswith("```"):
            end = lines.index("```", index + 1)
            code = "\n".join(lines[index + 1 : end])
            parts.append(f"<pre><code>{html.escape(code)}</code></pre>")
            index = end + 1
        else:
            block = []
            while index < len(lines) and lines[index].strip():
                block.append(lines[index])
                index += 1
            parts.append(render_block(block))
    return "".join(parts)


def render_block(block: list[str]) -> str:
    if block[0].startswith("| "):
        rows = [[cell.strip() for cell in row.strip("| ").split("|")] for row in block]
        cells = [
            "".join(
                f"<{tag}>{html.escape(cell)}</{tag}>"
                for cell in row
                for tag in ["th" if number == 0 else "td"]
            )
            for number, row in enumerate(rows)
        ]
        return "<table>" + "".join(f"<tr>{row}</tr>" for row in cells) + "</table>"
    if block[0].startswith("- "):
        items = "".join(f"<li>{html.escape(line[2:])}</li>" for line in block)
        return f"<ul>{items}</ul>"
    if re.match(r"\d+\. ", block[0]):
        items = "".join(
            f"<li>{html.escape(line.split('. ', 1)[1])}</li>" for line in block
        )
        return f"<ol>{items}</ol>"
    return f"<p>{html.escape(' '.join(block))}</p>"


def build_epub(source: Path = FIXTURE / "book.md") -> bytes:
    """The fixture as a byte-identical EPUB 3: one spine document per section."""
    meta, sections = parse_book(source.read_text(encoding="utf-8"))
    files: dict[str, str] = {
        "mimetype": "application/epub+zip",
        "META-INF/container.xml": (
            '<?xml version="1.0"?><container version="1.0" '
            'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
            '<rootfile full-path="OEBPS/content.opf" '
            'media-type="application/oebps-package+xml"/></rootfiles></container>'
        ),
    }
    toc = []
    for section in sections:
        opening = ""
        if section.chapter:
            opening = f"<h1>{html.escape(section.chapter)}</h1>"
            toc.append(
                f'<li><a href="{section.id}.xhtml">{html.escape(section.chapter)}</a></li>'
            )
        heading = f'<h2 id="{section.id}">{html.escape(section.title)}</h2>'
        files[f"OEBPS/{section.id}.xhtml"] = XHTML.format(
            title=html.escape(section.title),
            body=f"<section>{opening}{heading}{section_body(section.lines)}</section>",
        )
    files["OEBPS/nav.xhtml"] = XHTML.format(
        title="Contents",
        body=f'<nav epub:type="toc"><h1>Contents</h1><ol>{"".join(toc)}</ol></nav>',
    )
    manifest = "".join(
        f'<item id="{section.id}" href="{section.id}.xhtml" '
        'media-type="application/xhtml+xml"/>'
        for section in sections
    )
    spine = "".join(
        f'<itemref idref="{section.id}"{"" if section.linear else ' linear="no"'}/>'
        for section in sections
    )
    files["OEBPS/content.opf"] = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
        'unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="id">{html.escape(meta["identifier"])}</dc:identifier>'
        f"<dc:title>{html.escape(meta['title'])}</dc:title>"
        f"<dc:creator>{html.escape(meta['author'])}</dc:creator>"
        f"<dc:language>{html.escape(meta['language'])}</dc:language>"
        '<meta property="dcterms:modified">2024-01-01T00:00:00Z</meta>'
        "</metadata><manifest>"
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" '
        f'properties="nav"/>{manifest}</manifest><spine>{spine}</spine></package>'
    )
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, content in files.items():
            # Stored, not deflated: compressed bytes can differ between zlib builds.
            archive.writestr(zipfile.ZipInfo(name, ZIP_TIME), content)
    return output.getvalue()


def load_cases(path: Path = FIXTURE / "cases.json") -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# Book layout -----------------------------------------------------------------


@dataclass
class Layout:
    book_id: str
    # Section id -> the EPUB locations its document was split into.
    sections: dict[str, list[int]]
    # Location -> its section id and its text as the reader shows it.
    section_of: dict[int, str]
    text: dict[int, str]

    def locations(self, groups: list[list[str]]) -> list[list[int]]:
        return [
            sorted(location for key in group for location in self.sections[key])
            for group in groups
        ]


def import_fixture(library: Library, data: bytes) -> Layout:
    book = library.import_epub(BytesIO(data), "keeping-small-web-services-running.epub")
    sections: dict[str, list[int]] = {}
    text: dict[int, str] = {}
    with library.connect() as db:
        for row in db.execute(
            "SELECT location, href, content FROM epub_locations "
            "WHERE book_id = ? ORDER BY location",
            (book["id"],),
        ):
            key = Path(row["href"].split("#", 1)[0]).stem
            sections.setdefault(key, []).append(row["location"])
            text[row["location"]] = "\n".join(
                block_text(block) for block in json.loads(row["content"])
            )
    section_of = {
        location: key for key, locations in sections.items() for location in locations
    }
    return Layout(book["id"], sections, section_of, text)


# Measurement -----------------------------------------------------------------


def evidence_rank(pages: list[int], evidence: list[list[int]]) -> int | None:
    """The rank at which every evidence group has a location, or None."""
    positions = {page: rank for rank, page in enumerate(dict.fromkeys(pages), start=1)}
    ranks = []
    for group in evidence:
        hits = [positions[page] for page in group if page in positions]
        if not hits:
            return None
        ranks.append(min(hits))
    return max(ranks, default=None)


def squash(text: str) -> str:
    return " ".join(text.split())


@dataclass
class Retrieved:
    """One question's retrieval: the full ranking and the evidence shown."""

    ranking: list[int]
    passages: list[dict]
    seconds: float
    fallback: str | None = None


@dataclass
class Result:
    id: str
    set: str
    question: str
    evidence: list[list[int]]
    rank: int | None
    top: list[str]  # "location (section)" for the five evidence passages
    seconds: float
    # Evidence passages whose highlight anchor occurs in the location's text.
    anchors_found: int
    anchors: int
    fallback: str | None = None
    passages: list[dict] = field(default_factory=list)

    @property
    def found(self) -> bool:
        return self.rank is not None and self.rank <= TOP_K


Retriever = Callable[[str], Retrieved]


def bm25_retriever(library: Library, book_id: str) -> Retriever:
    def retrieve(question: str) -> Retrieved:
        started = perf_counter()
        passages = library.search(book_id, question, full_text=True)
        seconds = perf_counter() - started
        ranking = library.ranked_pages(book_id, question)
        if [passage["page"] for passage in passages] != ranking[:TOP_K]:
            raise ValueError(
                f"BM25 evidence differs from the measured ranking for {question!r}."
            )
        return Retrieved(ranking, passages, seconds)

    return retrieve


class RememberingEmbedder:
    """Embeds each question once: the timed retrieval asks first, and the
    full ranking used for MRR reuses that vector."""

    def __init__(self, embed: Callable[[str], Awaitable[tuple[str, list[float]]]]):
        self.embed = embed
        self.saved: dict[str, tuple[str, list[float]]] = {}

    async def __call__(self, question: str) -> tuple[str, list[float]]:
        if question not in self.saved:
            self.saved[question] = await self.embed(question)
        return self.saved[question]


def hybrid_retrievers(
    library: Library, book_id: str, retriever: HybridRetriever
) -> tuple[Retriever, Retriever]:
    """The app's hybrid retrieval, and the semantic ranking on its own."""
    semantic_rankings: dict[str, list[int]] = {}

    def hybrid(question: str) -> Retrieved:
        started = perf_counter()
        retrieval = asyncio.run(retriever.retrieve(library, book_id, question))
        seconds = perf_counter() - started
        if retrieval.fallback is not None:
            raise Fallback(retrieval.fallback)
        rowids, _ = asyncio.run(retriever.semantic_ranking(library, book_id, question))
        with library.connect() as db:
            table = book_passage_table(db, book_id)
            assert table is not None
            pages, _ = fused_ranking(db, table, book_query(db, table, question), rowids)
            page_of = dict(db.execute(f"SELECT rowid, page FROM {table}").fetchall())
        if [passage["page"] for passage in retrieval.passages] != pages[:TOP_K]:
            raise ValueError(
                f"Hybrid evidence differs from the measured ranking for {question!r}."
            )
        semantic_rankings[question] = list(
            dict.fromkeys(page_of[rowid] for rowid in rowids)
        )
        return Retrieved(pages, retrieval.passages, seconds, retrieval.fallback)

    def semantic(question: str) -> Retrieved:
        # Ranking only: production never answers from embeddings alone.
        return Retrieved(semantic_rankings[question], [], 0.0)

    return hybrid, semantic


def measure(queries: list[dict], layout: Layout, retrieve: Retriever) -> list[Result]:
    results = []
    for query in queries:
        retrieved = retrieve(query["question"])
        evidence = layout.locations(query["evidence"])
        anchors = [
            (passage["page"], anchor)
            for passage in retrieved.passages
            for anchor in passage.get("anchors", [passage["excerpt"]])
        ]
        results.append(
            Result(
                query["id"],
                query["set"],
                query["question"],
                evidence,
                evidence_rank(retrieved.ranking, evidence),
                [
                    f"{passage['page']} ({layout.section_of[passage['page']]})"
                    for passage in retrieved.passages
                ],
                retrieved.seconds,
                sum(
                    squash(anchor) in squash(layout.text[page])
                    for page, anchor in anchors
                ),
                len(anchors),
                retrieved.fallback,
                retrieved.passages,
            )
        )
    return results


def summarize(results: list[Result]) -> dict[str, dict[str, float | int]]:
    summary = {}
    groups = {name: [r for r in results if r.set == name] for name in WHOLE_BOOK_SETS}
    groups["all"] = results
    for name, group in groups.items():
        if not group:
            continue
        summary[name] = {
            "questions": len(group),
            "top_1": sum(result.rank == 1 for result in group),
            "top_5": sum(result.found for result in group),
            "mrr": round(
                sum(1 / result.rank for result in group if result.rank) / len(group),
                3,
            ),
        }
    return summary


def latency(seconds: list[float]) -> dict[str, float]:
    ordered = sorted(seconds)
    return {
        "median_ms": round(statistics.median(ordered) * 1000, 1),
        "p95_ms": round(ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)] * 1000, 1),
    }


def compare(before: list[Result], after: list[Result]) -> dict[str, list[dict]]:
    changes: dict[str, list[dict]] = {"recovered": [], "regressed": [], "moved": []}
    for old, new in zip(before, after, strict=True):
        if old.found != new.found:
            kind = "recovered" if new.found else "regressed"
        elif old.found and old.rank != new.rank:
            kind = "moved"
        else:
            continue
        changes[kind].append(
            {
                "id": new.id,
                "question": new.question,
                "rank_before": old.rank,
                "rank_after": new.rank,
            }
        )
    return changes


def one_location(library: Library, layout: Layout, cases: list[dict]) -> list[dict]:
    """Questions asked with the "This location" scope, as the reader sends them."""
    results = []
    for case in cases:
        location = next(
            location
            for location in layout.sections[case["section"]]
            if case["phrase"] in layout.text[location]
        )
        started = perf_counter()
        passages = library.search_page(layout.book_id, location, case["question"])
        seconds = perf_counter() - started
        # search_page returns passages in reading order. The BM25 rank of the
        # passage holding the phrase shows whether keywords alone point at it.
        with library.connect() as db:
            table = book_passage_table(db, layout.book_id)
            query = passage_query(case["question"])
            ranked = (
                [
                    row["body"]
                    for row in db.execute(
                        f"SELECT body FROM {table} WHERE {table} MATCH ? AND page = ? "
                        f"ORDER BY bm25({table}, 0, 0, 0.25, 1), ordinal",
                        (query, location),
                    )
                ]
                if query
                else []
            )
            passage_count = db.execute(
                f"SELECT count(*) FROM {table} WHERE page = ?", (location,)
            ).fetchone()[0]
        rank = next(
            (n for n, body in enumerate(ranked, start=1) if case["phrase"] in body),
            None,
        )
        results.append(
            {
                "id": case["id"],
                "question": case["question"],
                "location": location,
                "section": case["section"],
                "included": any(case["phrase"] in p["excerpt"] for p in passages),
                "keyword_rank": rank,
                "passages_shown": len(passages),
                "passages_in_location": passage_count,
                "seconds": seconds,
                "passages": passages,
            }
        )
    return results


def unsupported(layout: Layout, cases: list[dict], retrieve: Retriever) -> list[dict]:
    """What retrieval hands the answer model when the book has no answer."""
    results = []
    for case in cases:
        retrieved = retrieve(case["question"])
        sections = [layout.section_of[p["page"]] for p in retrieved.passages]
        results.append(
            {
                "id": case["id"],
                "question": case["question"],
                "passages": len(retrieved.passages),
                "sections": sections,
                "decoys": case["decoys"],
                # A related-looking section in the evidence is what can tempt
                # the answer model into a confident but unsupported answer.
                "decoy_in_evidence": any(key in case["decoys"] for key in sections),
                "top_section": sections[0] if sections else None,
                "seconds": retrieved.seconds,
                "fallback": retrieved.fallback,
                "evidence": retrieved.passages,
            }
        )
    return results


# Answers ---------------------------------------------------------------------


def answer(
    question: str, passages: list[dict], **scope
) -> tuple[list[dict] | None, float, str | None]:
    started = perf_counter()
    try:
        claims = asyncio.run(answer_from_passages(question, passages, **scope))
    except AnswerUnavailable as error:
        return None, perf_counter() - started, str(error)
    return claims, perf_counter() - started, None


def score_answer(claims: list[dict] | None, expected: list[list[int]] | None) -> str:
    """Check citation coverage. Claim correctness still requires reading the answer."""
    if claims is None:
        return "error"
    if not claims:
        return "abstained"
    if expected is None:
        return "answered"
    cited = {page for claim in claims for page in claim["pages"]}
    coverage = [bool(cited.intersection(group)) for group in expected]
    if all(coverage):
        return "cited"
    return "partly cited" if any(coverage) else "cited elsewhere"


# Answer quality is scored on three separate axes. Citation coverage comes
# from score_answer. Relevance and support come from claim annotations a
# person has reviewed, because whether a claim answers the question and
# whether its cited text says what it says cannot be read off the citations.
RELEVANCE = ("relevant", "off-topic")
SUPPORT = ("supported", "unsupported detail", "unsupported")
REVIEWS = ("human", "draft")


def claim_key(
    case_id: str, claim: dict, cited_passages: dict[int, list[str]] | None = None
) -> str:
    """Identify a claim by its question, wording, locations and cited evidence."""
    pages = sorted(claim["pages"])
    source = cited_passages or {}
    raw = json.dumps(
        [
            case_id,
            squash(claim["text"]),
            pages,
            [[squash(text) for text in source.get(page, [])] for page in pages],
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def load_annotations(path: Path) -> dict[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    annotations = {}
    for entry in data["claims"]:
        # Templates written for claims nobody has annotated yet.
        if entry["review"] == "todo":
            continue
        if entry["relevance"] not in RELEVANCE or entry["support"] not in SUPPORT:
            raise ValueError(f"Unknown annotation value in {entry['key']}")
        if entry["review"] not in REVIEWS:
            raise ValueError(f"Unknown review status in {entry['key']}")
        if entry["key"] in annotations:
            raise ValueError(f"Duplicate annotation {entry['key']}")
        annotations[entry["key"]] = entry
    return annotations


def expected_behaviour(evidence: list[list[int]], shown: list[int]) -> str:
    """Answer when retrieval showed a supported location, otherwise abstain."""
    supported = {page for group in evidence for page in group}
    return "answer" if supported.intersection(shown) else "abstain"


def score_quality(
    case_id: str,
    claims: list[dict] | None,
    evidence: list[list[int]],
    shown: list[int],
    annotations: dict[str, dict],
    cited_passages: dict[int, list[str]] | None = None,
) -> dict:
    """Score behaviour, relevance, claim support and citation coverage apart.

    A claim without an annotation makes its answer's relevance and support
    "unreviewed" rather than guessing. "draft" counts annotations nobody has
    confirmed yet.
    """
    expected = expected_behaviour(evidence, shown)
    coverage = score_answer(claims, evidence or None)
    if claims is None:
        return {
            "expected": expected,
            "behaviour": "error",
            "relevance": "error",
            "support": "error",
            "coverage": coverage,
            "claims": [],
            "draft": 0,
        }
    if not claims:
        return {
            "expected": expected,
            "behaviour": "met" if expected == "abstain" else "abstained, should answer",
            "relevance": "abstained",
            "support": "abstained",
            "coverage": coverage,
            "claims": [],
            "draft": 0,
        }
    keys = [claim_key(case_id, claim, cited_passages) for claim in claims]
    notes = [annotations.get(key) for key in keys]
    reviewed = [note for note in notes if note is not None]
    if len(reviewed) < len(notes):
        relevance = support = "unreviewed"
    else:
        relevant = sum(note["relevance"] == "relevant" for note in reviewed)
        relevance = (
            "relevant"
            if relevant == len(reviewed)
            else "partly relevant"
            if relevant
            else "off-topic"
        )
        support = max((note["support"] for note in reviewed), key=SUPPORT.index)
    return {
        "expected": expected,
        "behaviour": "met" if expected == "answer" else "answered, should abstain",
        "relevance": relevance,
        "support": support,
        "coverage": coverage,
        "claims": [
            {"key": key, "annotation": note}
            for key, note in zip(keys, notes, strict=True)
        ],
        "draft": sum(note["review"] == "draft" for note in reviewed),
    }


def answer_whole_book(measured: list[Result]) -> list[dict]:
    results = []
    for row in measured:
        claims, seconds, error = answer(row.question, row.passages)
        results.append(
            {
                "id": row.id,
                "set": row.set,
                "question": row.question,
                "evidence_found": row.found,
                "outcome": score_answer(claims, row.evidence),
                "claims": claims,
                "error": error,
                "seconds": round(seconds, 1),
            }
        )
        print(f"  {row.id}: {results[-1]['outcome']} ({seconds:.0f} s)", flush=True)
    return results


# Reporting -------------------------------------------------------------------


def print_summary(results: dict[str, list[Result]]) -> None:
    print(f"\n{'Method':<11}{'Set':<10}{'Top 1':>8}{'Top 5':>8}{'MRR':>8}")
    for method, rows in results.items():
        for name, row in summarize(rows).items():
            total = row["questions"]
            print(
                f"{method:<11}{name:<10}{row['top_1']:>4}/{total:<3}"
                f"{row['top_5']:>4}/{total:<3}{row['mrr']:>8.3f}"
            )
    for method, rows in results.items():
        if method == "semantic":
            continue
        timing = latency([row.seconds for row in rows])
        anchors = sum(row.anchors for row in rows)
        found = sum(row.anchors_found for row in rows)
        fallbacks = sorted({row.fallback for row in rows if row.fallback})
        print(
            f"{method} retrieval latency: median {timing['median_ms']} ms, "
            f"p95 {timing['p95_ms']} ms; highlight anchors in location text "
            f"{found}/{anchors}"
            + (f"; fell back to BM25: {', '.join(fallbacks)}" if fallbacks else "")
        )
    for method, rows in results.items():
        for row in rows:
            if row.found:
                continue
            print(
                f"MISS {method} {row.id} (expected {row.evidence}, rank {row.rank}): "
                f"{row.question}\n     evidence shown: {', '.join(row.top) or 'none'}"
            )
    for method in results:
        if method == "bm25":
            continue
        for kind, entries in compare(results["bm25"], results[method]).items():
            for entry in entries:
                print(
                    f"{method} {kind}: {entry['id']} #{entry['rank_before']} -> "
                    f"#{entry['rank_after']}: {entry['question']}"
                )


def print_one_location(results: list[dict]) -> None:
    included = sum(row["included"] for row in results)
    first = sum(row["keyword_rank"] == 1 for row in results)
    print(
        f"\nOne-location questions: evidence included {included}/{len(results)}, "
        f"keyword rank 1 within the location {first}/{len(results)}"
    )
    for row in results:
        print(
            f"  {row['id']} location {row['location']} ({row['section']}): "
            f"{'included' if row['included'] else 'MISSING'}, keyword rank "
            f"{row['keyword_rank']}, {row['passages_shown']} of "
            f"{row['passages_in_location']} passages shown"
        )


def print_unsupported(method: str, results: list[dict]) -> None:
    supplied = sum(bool(row["passages"]) for row in results)
    decoys = sum(row["decoy_in_evidence"] for row in results)
    print(
        f"\nUnsupported questions ({method}): evidence supplied {supplied}/{len(results)}, "
        f"a related-looking section in the evidence {decoys}/{len(results)}"
    )
    for row in results:
        print(
            f"  {row['id']}: {row['passages']} passages from "
            f"{', '.join(row['sections']) or 'none'} (decoys {', '.join(row['decoys'])})"
        )


def print_answers(method: str, results: list[dict]) -> None:
    outcomes: dict[str, int] = {}
    for row in results:
        key = f"{row['set']}: {row['outcome']}"
        outcomes[key] = outcomes.get(key, 0) + 1
    print(
        f"Answers with {method} evidence: "
        + "; ".join(f"{k} {v}" for k, v in sorted(outcomes.items()))
    )
    for row in results:
        if row["outcome"] in {"cited", "abstained"} and (
            row["set"] != "unsupported"
        ) == (row["outcome"] == "cited"):
            continue
        claims = "; ".join(f"{c['text']} {c['pages']}" for c in row["claims"] or [])
        print(
            f"  {row['outcome'].upper()} {row['id']} (evidence shown: "
            f"{'yes' if row['evidence_found'] else 'no'}): {row['question']}\n"
            f"     {claims or row['error'] or 'no claims'}"
        )


# Main ------------------------------------------------------------------------


def run(args: argparse.Namespace, library: Library) -> dict:
    data = build_epub()
    fixture_sha = hashlib.sha256(data).hexdigest()
    cases = load_cases()
    layout = import_fixture(library, data)
    print(
        f"Fixture {fixture_sha[:12]}: {len(layout.text)} locations, "
        f"{len(layout.sections)} sections"
    )
    queries = cases["whole_book"]
    methods: dict[str, Retriever] = {"bm25": bm25_retriever(library, layout.book_id)}
    settings: dict[str, object] = {
        "fixture_sha256": fixture_sha,
        "location_version": LOCATION_VERSION,
        "passage_index_version": PASSAGE_TABLE_VERSION,
        "top_k": TOP_K,
        "rrf_k": RRF_K,
        "embedding_model": None,
    }
    index_info = None
    model = args.model or embedding_model()
    skip = "--no-hybrid was given" if args.no_hybrid else None
    if skip is None:
        try:
            with httpx.Client(
                base_url=OLLAMA_URL, timeout=10, trust_env=False
            ) as client:
                digest, size = installed_model(client, model)
        except (httpx.HTTPError, ValueError) as error:
            skip = f"{model} is not available ({error or type(error).__name__})"
    if skip is None:
        indexer = SemanticIndexer(library, OllamaEmbeddings(model), model)
        indexer.set_enabled(True)
        started = perf_counter()
        # Even a complete job must be checked against the current model digest.
        indexer.recover()
        indexer.build(layout.book_id)
        print(f"Checking the fixture's semantic index with {model}…", flush=True)
        indexer.work_once()
        status = indexer.status(layout.book_id)
        if status is None or status["status"] != "complete":
            raise EmbeddingUnavailable(f"Semantic indexing did not finish: {status}")
        index_info = {
            "passages": status["total"],
            "build_seconds": round(perf_counter() - started, 1),
        }
        retriever = HybridRetriever(
            model, RememberingEmbedder(QueryEmbedder(model, timeout=args.query_timeout))
        )
        HybridRetriever.set_enabled(library, True)
        # Warm the embedding model before timing the steady-state queries.
        asyncio.run(QueryEmbedder(model).warm())
        hybrid, semantic = hybrid_retrievers(library, layout.book_id, retriever)
        methods |= {"hybrid": hybrid, "semantic": semantic}
        settings |= {
            "embedding_model": model,
            "embedding_digest": digest,
            "embedding_bytes": size,
        }
    if skip:
        print(f"Hybrid retrieval skipped: {skip}")

    results = {
        name: measure(queries, layout, retrieve) for name, retrieve in methods.items()
    }
    print_summary(results)
    scoped = one_location(library, layout, cases["one_location"])
    print_one_location(scoped)
    refusals = {
        name: unsupported(layout, cases["unsupported"], retrieve)
        for name, retrieve in methods.items()
        if name != "semantic"
    }
    for name, rows in refusals.items():
        print_unsupported(name, rows)
    # Partly answerable questions: the book answers one part, not the other.
    # Retrieval is scored on the supported part; the answer review checks
    # that the unsupported part was left out.
    partial_cases = [case | {"set": "partial"} for case in cases.get("partial", [])]
    partials = {
        name: measure(partial_cases, layout, retrieve)
        for name, retrieve in methods.items()
        if name != "semantic"
    }
    for name, rows in partials.items():
        if rows:
            found = sum(row.found for row in rows)
            print(
                f"\nPartly answerable questions ({name}): supported part in the "
                f"top five {found}/{len(rows)}"
            )

    answers: dict[str, list[dict]] = {}
    if args.answers:
        settings["answer_model"] = ollama_model()
        for name in methods:
            if name == "semantic":
                continue
            print(f"\nAnswering with {name} evidence…", flush=True)
            rows = answer_whole_book(
                [row for row in results[name] if row.set != "book"]
            )
            for refusal in refusals[name]:
                claims, seconds, error = answer(
                    refusal["question"],
                    refusal["evidence"],
                )
                rows.append(
                    {
                        "id": refusal["id"],
                        "set": "unsupported",
                        "question": refusal["question"],
                        "evidence_found": False,
                        "outcome": score_answer(claims, None),
                        "claims": claims,
                        "error": error,
                        "seconds": round(seconds, 1),
                    }
                )
                print(
                    f"  {refusal['id']}: {rows[-1]['outcome']} ({seconds:.0f} s)",
                    flush=True,
                )
            rows += answer_whole_book(partials[name])
            answers[name] = rows
        print("\nScoped answers (bm25 evidence from the location)…", flush=True)
        scoped_rows = []
        for row in scoped:
            claims, seconds, error = answer(
                row["question"],
                row["passages"],
                page=row["location"],
                book_format="epub",
            )
            scoped_rows.append(
                {
                    "id": row["id"],
                    "set": "one-location",
                    "question": row["question"],
                    "evidence_found": row["included"],
                    "outcome": score_answer(claims, [[row["location"]]]),
                    "claims": claims,
                    "error": error,
                    "seconds": round(seconds, 1),
                }
            )
        answers["one-location"] = scoped_rows
        print()
        for name, rows in answers.items():
            print_answers(name, rows)

    return {
        "schema_version": 2,
        "settings": settings,
        "embedding_index": index_info,
        "sections": layout.sections,
        "summary": {name: summarize(rows) for name, rows in results.items()},
        "latency": {
            name: latency([row.seconds for row in rows])
            for name, rows in results.items()
            if name != "semantic"
        },
        "changes_from_bm25": {
            name: compare(results["bm25"], rows)
            for name, rows in results.items()
            if name != "bm25"
        },
        "results": {
            name: [asdict(row) | {"found": row.found} for row in rows]
            for name, rows in results.items()
        },
        "one_location": [
            {key: value for key, value in row.items() if key != "passages"}
            for row in scoped
        ],
        "unsupported": {
            name: [
                {key: value for key, value in row.items() if key != "evidence"}
                for row in rows
            ]
            for name, rows in refusals.items()
        },
        "partial": {
            name: [asdict(row) | {"found": row.found} for row in rows]
            for name, rows in partials.items()
        },
        "answers": answers,
    }


def scratch_library(directory: Path) -> Library:
    """Accept an empty directory or a directory initialized by this benchmark."""
    directory.mkdir(parents=True, exist_ok=True)
    marker = directory / ".foliotrace-epub-benchmark"
    if not marker.is_file():
        if any(directory.iterdir()):
            raise ValueError(
                "Use an empty --data-dir or one created by this benchmark."
            )
        marker.touch()
    return Library(directory)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Keep the scratch library here, so a second run reuses the embeddings",
    )
    parser.add_argument("--json", type=Path, help="Save the full report as JSON")
    parser.add_argument(
        "--model", help="Ollama embedding model (default: the app's embedding model)"
    )
    parser.add_argument(
        "--no-hybrid", action="store_true", help="Measure BM25 only, even with Ollama"
    )
    parser.add_argument(
        "--query-timeout",
        type=float,
        default=30.0,
        help="Seconds to wait for a question's embedding. The app waits 3 s and "
        "falls back to BM25; the benchmark waits longer so it measures ranking.",
    )
    parser.add_argument(
        "--answers",
        action="store_true",
        help="Also ask the answer model (slow: one Ollama answer per question)",
    )
    args = parser.parse_args()
    try:
        if not math.isfinite(args.query_timeout) or args.query_timeout <= 0:
            raise ValueError("The query timeout must be a positive, finite number.")
        if args.data_dir is not None:
            report = run(args, scratch_library(args.data_dir))
        else:
            with TemporaryDirectory(prefix="foliotrace-epub-eval-") as directory:
                report = run(args, Library(Path(directory)))
    except (
        EmbeddingUnavailable,
        Fallback,
        httpx.HTTPError,
        ValueError,
        OSError,
    ) as error:
        parser.exit(1, f"EPUB benchmark failed: {error}\n")
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"\nSaved the report to {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
