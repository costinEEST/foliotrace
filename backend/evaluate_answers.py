"""Evaluate Ollama answers and citations against the inspected Effective Python PDF."""

import asyncio
import re
from time import perf_counter

from backend.answers import AnswerUnavailable, answer_book
from backend.evaluate_retrieval import UNSUPPORTED_QUESTION, run_evaluation
from backend.library import Library

# Expected terms must appear in claims citing the expected physical PDF page.
CASES: tuple[tuple[str, int | None, tuple[str, ...]], ...] = (
    (
        "How do I catch it when two iterators have different lengths?",
        108,
        (r"\bzip\b", r"\bstrict\s*=\s*True\b", r"\bValueError\b"),
    ),
    (
        "How can I find the insertion position for a value in a sorted list?",
        529,
        (r"\bbisect_left\b", r"\binsert"),
    ),
    (UNSUPPORTED_QUESTION, None, ()),
)


def score(claims: list[dict], page: int | None, patterns: tuple[str, ...]) -> str:
    if page is None:
        return "expected abstention, received claims" if claims else ""
    cited = [claim["text"] for claim in claims if page in claim["pages"]]
    if not cited:
        return f"no claim cited PDF page {page}"
    missing = [
        pattern for pattern in patterns if not re.search(pattern, " ".join(cited), re.I)
    ]
    if missing:
        return f"claims citing PDF page {page} missed {', '.join(missing)}"
    return ""


def evaluate(library: Library, book_id: str) -> bool:
    passed = 0
    for question, page, patterns in CASES:
        started = perf_counter()
        try:
            claims = asyncio.run(answer_book(library, book_id, question))
        except AnswerUnavailable as error:
            seconds = perf_counter() - started
            print(f"ERROR {question} ({seconds:.1f} s)\n      {error}", flush=True)
            continue
        seconds = perf_counter() - started
        failure = score(claims, page, patterns)
        passed += not failure
        print(
            f"{'FAIL' if failure else 'PASS'} {question} ({seconds:.1f} s)", flush=True
        )
        for claim in claims:
            print(f"     {claim['text']} [PDF pages {claim['pages']}]")
        if not claims:
            print("     Insufficient evidence.")
        if failure:
            print(f"     {failure}")
        print(flush=True)
    print(f"Answer checks: {passed}/{len(CASES)}", flush=True)
    return passed == len(CASES)


if __name__ == "__main__":
    raise SystemExit(run_evaluation(__doc__, evaluate))
