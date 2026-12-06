"""Evaluate top-five retrieval against the inspected Effective Python PDF.

Besides the verified cases, it measures retrieval misses: each item is asked
once in the book's own words and once in a reader's words. A miss whose pages
share a distinctive question word is labeled a ranking miss. A miss without
one is labeled a vocabulary gap. These labels help diagnose the current search.
"""

import argparse
import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.library import PASSAGE_TABLE_VERSION, Library, question_terms

# The inspected PDF has 670 physical pages. Other editions can have different
# page offsets or content, so they need their own verified expectations.
SAMPLE_SHA256 = "6f30c9ce6d34179cbe096e837cef672500d93dfd148ce8a298639ece977c2f16"

# Each group lists interchangeable evidence pages. A multi-page question
# requires at least one hit from each group.
CASES: tuple[tuple[str, tuple[tuple[int, ...], ...]], ...] = (
    ("zip strict", ((108,),)),
    ("How do I catch it when two iterators have different lengths?", ((108,),)),
    ("bisect_left", ((529,),)),
    ("How can I find the insertion position for a value in a sorted list?", ((529,),)),
    ("What is the difference between sort and sorted?", ((526, 527),)),
    (
        "Why prefer defaultdict over setdefault for internal state?",
        ((149,), (150,)),
    ),
)
UNSUPPORTED_QUESTION = "Does this edition recommend migrating from Flask to FastAPI?"

# (item, first PDF page, last PDF page, book wording, reader wording)
# The pages run from the item's heading to the page before the next item.
# Book wording reuses the item title. Reader wording describes the same need
# the way someone who has not read the item might, avoiding its key terms.
WORDING_CASES: tuple[tuple[int, int, int, str, str], ...] = (
    (
        17,
        104,
        105,
        "Why prefer enumerate over range?",
        "How do I get the position number of each element while looping through a list?",
    ),
    (
        18,
        106,
        108,
        "How do I use zip to process iterators in parallel?",
        "How can I loop over two lists side by side at the same time?",
    ),
    (
        26,
        144,
        148,
        "Should I use get or in to handle missing dictionary keys?",
        "What is the cleanest way to read a value from a mapping when the entry might not exist?",
    ),
    (
        32,
        169,
        171,
        "Why raise exceptions instead of returning None?",
        "My function signals failure with a null result and callers mistake it for zero. What should it do instead?",
    ),
    (
        36,
        184,
        187,
        "How do I use None and docstrings for dynamic default arguments?",
        "Why does my function keep reusing the same empty list between calls when I leave out a parameter?",
    ),
    (
        38,
        193,
        195,
        "Why define function decorators with functools.wraps?",
        "After wrapping a function, help() shows the wrong name and documentation. How do I fix that?",
    ),
    (
        39,
        196,
        199,
        "When should I prefer functools.partial over lambda expressions?",
        "How can I pre-fill some parameters of a function to make a simpler version of it?",
    ),
    (
        40,
        200,
        202,
        "Should I use comprehensions instead of map and filter?",
        "What is a more readable way to transform and select items from a list in one line?",
    ),
    (
        43,
        209,
        210,
        "Why consider generators instead of returning lists?",
        "My function builds a huge result in memory before handing it back. How can it give results one at a time?",
    ),
    (
        51,
        244,
        256,
        "Why prefer dataclasses for defining lightweight classes?",
        "How do I avoid writing boilerplate constructors and comparison methods for simple record types?",
    ),
    (
        53,
        262,
        266,
        "How do I initialize parent classes with super?",
        "With diamond-shaped inheritance, how do I make sure each base constructor runs exactly once?",
    ),
    (
        58,
        292,
        296,
        "Should I use plain attributes instead of setter and getter methods?",
        "Is it good style to write accessor methods for every field of an object?",
    ),
    (
        68,
        351,
        356,
        "Should I use threads for blocking I/O and avoid them for parallelism?",
        "Why doesn't running CPU-heavy work on several threads make my program faster?",
    ),
    (
        69,
        357,
        359,
        "How do I use Lock to prevent data races in threads?",
        "Two workers update the same counter at once and the total comes out wrong. How do I stop that?",
    ),
    (
        75,
        391,
        394,
        "How do I achieve highly concurrent I/O with coroutines?",
        "How can one program handle thousands of simultaneous network connections without an OS thread for each?",
    ),
    (
        80,
        426,
        430,
        "How do I take advantage of each block in try/except/else/finally?",
        "Where should cleanup code go so it always runs even if something fails?",
    ),
    (
        82,
        435,
        438,
        "How do I use contextlib and with statements for reusable try/finally behavior?",
        "How can I write my own helper that sets something up before a block of code and tears it down afterward?",
    ),
    (
        84,
        441,
        442,
        "Why do exception variables disappear?",
        "Why do I get a NameError when I use the caught error object after the handler block ends?",
    ),
    (
        92,
        475,
        479,
        "Why should I profile before optimizing?",
        "My program is slow. How do I find out which functions take up the most time?",
    ),
    (
        100,
        520,
        525,
        "How do I sort by complex criteria using the key parameter?",
        "How do I order a list of objects by one field and then break ties by another?",
    ),
    (
        103,
        531,
        535,
        "Why prefer deque for producer-consumer queues?",
        "Removing items from the front of a long list is slow. What should I use instead?",
    ),
    (
        104,
        536,
        545,
        "How do I use heapq for priority queues?",
        "How can I always process the most urgent task first without re-sorting everything each time?",
    ),
    (
        105,
        546,
        549,
        "Why use datetime instead of time for local clocks?",
        "How do I convert a timestamp between time zones correctly?",
    ),
    (
        106,
        550,
        552,
        "When should I use decimal because precision is paramount?",
        "Why does adding money amounts give slightly wrong cents, and how do I avoid it?",
    ),
    (
        111,
        577,
        585,
        "How do I use mocks to test code with complex dependencies?",
        "How can my tests avoid calling a real database by substituting fake objects?",
    ),
    (
        115,
        597,
        601,
        "How do I use tracemalloc to understand memory usage and leaks?",
        "My long-running service keeps using more RAM over time. How do I find what is holding onto it?",
    ),
    (
        117,
        603,
        608,
        "How do I use virtual environments for isolated and reproducible dependencies?",
        "Two of my projects need different versions of the same package. How do I keep them from conflicting?",
    ),
    (
        122,
        627,
        631,
        "How do I break circular dependencies?",
        "Two of my modules import each other and the program crashes at startup. How do I fix it?",
    ),
)
WORDINGS = ("book", "reader")
# A word on at most this share of the book's pages can single out a section.
DISTINCTIVE_SHARE = 0.05


@dataclass
class Retrieval:
    item: int
    wording: str
    question: str
    first_page: int
    last_page: int
    # Rank of the best page in the item's range among every page keyword
    # search matched, from 1, or None when it matched none of them.
    rank: int | None
    # Question words that occur somewhere in the item's pages.
    shared_terms: list[str]
    # Shared words that are rare in the book, so they could find the item.
    distinctive_terms: list[str]
    best_page: int | None = None

    @property
    def outcome(self) -> str:
        if self.rank is not None and self.rank <= 5:
            return "found"
        return "ranking miss" if self.distinctive_terms else "vocabulary gap"


def measure(library: Library, book_id: str) -> list[Retrieval]:
    results = []
    for item, first, last, *questions in WORDING_CASES:
        for wording, question in zip(WORDINGS, questions, strict=True):
            pages = library.ranked_pages(book_id, question)
            rank, best_page = next(
                (
                    (position, page)
                    for position, page in enumerate(pages, start=1)
                    if first <= page <= last
                ),
                (None, None),
            )
            shared = library.pages_with_terms(
                book_id, question_terms(question), first, last
            )
            total, frequencies = library.page_frequencies(book_id, shared)
            distinctive = [
                term
                for term in shared
                if frequencies[term] <= DISTINCTIVE_SHARE * total
            ]
            results.append(
                Retrieval(
                    item,
                    wording,
                    question,
                    first,
                    last,
                    rank,
                    shared,
                    distinctive,
                    best_page,
                )
            )
    return results


def summarize(results: list[Retrieval]) -> dict[str, dict[str, float | int]]:
    summary = {}
    for wording in WORDINGS:
        group = [result for result in results if result.wording == wording]
        outcomes = [result.outcome for result in group]
        summary[wording] = {
            "questions": len(group),
            "found_first": sum(result.rank == 1 for result in group),
            "found_top_five": outcomes.count("found"),
            # Mean reciprocal rank over the full ranking. Unmatched pages count 0.
            "mrr": round(
                sum(1 / result.rank for result in group if result.rank)
                / max(1, len(group)),
                3,
            ),
            "ranking_misses": outcomes.count("ranking miss"),
            "vocabulary_gaps": outcomes.count("vocabulary gap"),
        }
    return summary


def report_wording(results: list[Retrieval], output: Path | None = None) -> None:
    summary = summarize(results)
    print(
        f"\nRetrieval misses: {len(results) // len(WORDINGS)} items asked in the book's "
        "words and in a reader's words"
    )
    print(
        f"{'Wording':<8} {'Found 1st':>10} {'Top five':>9} {'MRR':>6} "
        f"{'Ranking misses':>15} {'Vocabulary gaps':>16}"
    )
    for wording, row in summary.items():
        total = row["questions"]
        print(
            f"{wording.capitalize():<8} {row['found_first']:>5}/{total:<4} "
            f"{row['found_top_five']:>4}/{total:<4} {row['mrr']:>6.3f} "
            f"{row['ranking_misses']:>15} {row['vocabulary_gaps']:>16}"
        )
    for result in results:
        if result.outcome == "found":
            continue
        where = (
            f"PDF page {result.best_page}, rank #{result.rank}"
            if result.best_page is not None
            else f"rank #{result.rank}"
            if result.rank
            else "not matched"
        )
        words = ", ".join(result.distinctive_terms) or "none"
        print(
            f"{result.outcome.upper()} {result.wording} · item {result.item} "
            f"(PDF pages {result.first_page} to {result.last_page}) {result.question}"
        )
        print(f"     best page in range: {where}; distinctive shared words: {words}")
    reader = summary["reader"]
    print(
        f"\nOf {reader['questions']} reader-worded questions, "
        f"{reader['ranking_misses']} were ranking misses and "
        f"{reader['vocabulary_gaps']} were vocabulary gaps under the "
        f"{DISTINCTIVE_SHARE:.0%} indexed-page frequency rule."
    )
    if output is not None:
        output.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "pdf_sha256": SAMPLE_SHA256,
                    "passage_index_version": PASSAGE_TABLE_VERSION,
                    "distinctive_share": DISTINCTIVE_SHARE,
                    "top_k": 5,
                    "summary": summary,
                    "results": [
                        asdict(result) | {"outcome": result.outcome}
                        for result in results
                    ],
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"Saved the measurement to {output}")


def evaluate(library: Library, book_id: str) -> bool:
    passed = 0
    for question, evidence in CASES:
        pages = [result["page"] for result in library.search(book_id, question)]
        success = all(any(page in pages for page in group) for group in evidence)
        passed += success
        print(f"{'PASS' if success else 'FAIL'} {question}")
        print(f"     expected {evidence}, retrieved {pages}")
    print(f"\nTop-five evidence coverage: {passed}/{len(CASES)}")

    # Keyword hits can be unrelated. Keep this control visible while abstention
    # is still outside the retriever's contract.
    unsupported_pages = [
        result["page"] for result in library.search(book_id, UNSUPPORTED_QUESTION)
    ]
    print(f"Unsupported question: {UNSUPPORTED_QUESTION}")
    print(f"Retrieved pages: {unsupported_pages} (informational)")
    return passed == len(CASES)


def evaluation_parser(description: str | None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("pdf", type=Path, help="Path to the inspected PDF copy")
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Reuse a local evaluation index across runs (default: temporary)",
    )
    return parser


def run_evaluation(
    description: str | None,
    check: Callable[[Library, str], bool],
    parser: argparse.ArgumentParser | None = None,
    args: argparse.Namespace | None = None,
) -> int:
    parser = parser or evaluation_parser(description)
    if args is None:
        args = parser.parse_args()
    with args.pdf.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SAMPLE_SHA256:
            parser.error(
                "this PDF differs from the copy used to verify the page numbers"
            )
        source.seek(0)
        if args.data_dir is not None:
            library = Library(args.data_dir)
            book = library.import_pdf(source, args.pdf.name)
            return int(not check(library, book["id"]))
        with TemporaryDirectory(prefix="foliotrace-eval-") as directory:
            library = Library(Path(directory))
            book = library.import_pdf(source, args.pdf.name)
            return int(not check(library, book["id"]))


def main() -> int:
    parser = evaluation_parser(__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        help="Also save the retrieval-miss measurement as JSON, to compare runs",
    )
    args = parser.parse_args()

    def check(library: Library, book_id: str) -> bool:
        passed = evaluate(library, book_id)
        report_wording(measure(library, book_id), args.json)
        return passed

    return run_evaluation(__doc__, check, parser, args)


if __name__ == "__main__":
    raise SystemExit(main())
