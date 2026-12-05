"""Evaluate top-five retrieval against the inspected Effective Python PDF."""

import argparse
import hashlib
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.library import Library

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


def run_evaluation(
    description: str | None, check: Callable[[Library, str], bool]
) -> int:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("pdf", type=Path, help="Path to the inspected PDF copy")
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Reuse a local evaluation index across runs (default: temporary)",
    )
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
    return run_evaluation(__doc__, evaluate)


if __name__ == "__main__":
    raise SystemExit(main())
