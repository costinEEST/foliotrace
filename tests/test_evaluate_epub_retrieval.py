import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from backend.evaluate_epub_retrieval import (
    FIXTURE,
    RememberingEmbedder,
    Result,
    bm25_retriever,
    build_epub,
    compare,
    evidence_rank,
    hybrid_retrievers,
    import_fixture,
    load_cases,
    measure,
    one_location,
    parse_book,
    score_answer,
    scratch_library,
    summarize,
    unsupported,
)
from backend.hybrid import HybridRetriever
from backend.library import Library
from backend.semantic_index import SemanticIndexer

MODEL = "fake:1"
DIGEST = "sha256:fake"


def vector(text: str) -> list[float]:
    """A stand-in embedding: one dimension per letter, so similar words are close."""
    values = [0.0] * 26
    for word in re.findall(r"[a-z]+", text.lower()):
        values[ord(word[0]) - ord("a")] += 1
    return values


class FakeEmbeddings:
    def digest(self) -> str:
        return DIGEST

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector(text) for text in texts]


async def fake_query(question: str) -> tuple[str, list[float]]:
    return DIGEST, vector(question)


class FixtureTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = TemporaryDirectory()
        cls.library = Library(Path(cls.directory.name))
        cls.data = build_epub()
        cls.layout = import_fixture(cls.library, cls.data)
        cls.cases = load_cases()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_fixture_builds_byte_identically(self) -> None:
        self.assertEqual(build_epub(), self.data)

    def test_every_section_resolves_to_locations_in_reading_order(self) -> None:
        _, sections = parse_book((FIXTURE / "book.md").read_text(encoding="utf-8"))
        self.assertEqual(list(self.layout.sections), [s.id for s in sections])
        locations = [
            n for key in self.layout.sections for n in self.layout.sections[key]
        ]
        self.assertEqual(locations, list(range(1, len(locations) + 1)))
        # The long sections split, so some evidence spans two locations.
        self.assertGreater(len(self.layout.sections["s12"]), 1)

    def test_annotations_point_at_real_sections(self) -> None:
        sections = set(self.layout.sections)
        for case in self.cases["whole_book"]:
            for group in case["evidence"]:
                self.assertLessEqual(set(group), sections, case["id"])
        for case in self.cases["unsupported"]:
            self.assertLessEqual(set(case["decoys"]), sections, case["id"])
        # Each partly answerable question records what a good answer covers
        # and what it must leave out, and where the supported part is.
        for case in self.cases["partial"]:
            for group in case["evidence"]:
                self.assertLessEqual(set(group), sections, case["id"])
            self.assertTrue(case["supported"].strip(), case["id"])
            self.assertTrue(case["unsupported"].strip(), case["id"])
        for case in self.cases["one_location"]:
            hits = [
                location
                for location in self.layout.sections[case["section"]]
                if case["phrase"] in self.layout.text[location]
            ]
            self.assertEqual(len(hits), 1, case["id"])

    def test_held_out_questions_cover_their_own_sections(self) -> None:
        def sections(sets: set[str]) -> set[str]:
            return {
                key
                for case in self.cases["whole_book"]
                if case["set"] in sets
                for group in case["evidence"]
                for key in group
            }

        # h8 asks about the daylight saving part of s19, which the main set
        # asks about for overlapping runs and missed runs.
        held_out = sections({"held-out"}) - {"s19"}
        self.assertFalse(held_out & sections({"book", "reader", "multi"}))
        ids = [
            case["id"]
            for kind in ("whole_book", "one_location", "unsupported", "partial")
            for case in self.cases[kind]
        ]
        self.assertEqual(len(ids), len(set(ids)))

    def test_bm25_and_hybrid_measure_the_same_questions(self) -> None:
        indexer = SemanticIndexer(self.library, FakeEmbeddings(), MODEL)
        indexer.set_enabled(True)
        indexer.build(self.layout.book_id)
        indexer.work_once()
        self.assertEqual(indexer.status(self.layout.book_id)["status"], "complete")
        HybridRetriever.set_enabled(self.library, True)
        retriever = HybridRetriever(MODEL, RememberingEmbedder(fake_query))
        hybrid, semantic = hybrid_retrievers(
            self.library, self.layout.book_id, retriever
        )
        bm25 = bm25_retriever(self.library, self.layout.book_id)
        queries = self.cases["whole_book"]

        keyword = measure(queries, self.layout, bm25)
        fused = measure(queries, self.layout, hybrid)
        meaning = measure(queries, self.layout, semantic)

        self.assertEqual([r.id for r in keyword], [r.id for r in fused])
        self.assertTrue(all(r.fallback is None for r in fused))
        self.assertTrue(all(len(r.top) <= 5 for r in fused))
        # Book wording reuses the section's terms, so keywords find all of it.
        self.assertEqual(summarize(keyword)["book"]["top_5"], 16)
        self.assertEqual(summarize(meaning)["all"]["questions"], len(queries))
        for result in keyword + fused:
            self.assertEqual(result.anchors_found, result.anchors, result.id)
        self.assertEqual(
            set(compare(keyword, fused)), {"recovered", "regressed", "moved"}
        )
        refusals = unsupported(self.layout, self.cases["unsupported"], hybrid)
        self.assertEqual(len(refusals), len(self.cases["unsupported"]))

    def test_one_location_questions_use_the_scoped_search(self) -> None:
        results = one_location(self.library, self.layout, self.cases["one_location"])
        self.assertTrue(all(row["included"] for row in results))
        self.assertTrue(all(row["passages"] for row in results))


class ScoringTests(TestCase):
    def test_evidence_rank_needs_every_group(self) -> None:
        self.assertEqual(evidence_rank([4, 9, 2, 7], [[2], [9, 30]]), 3)
        self.assertIsNone(evidence_rank([4, 9], [[2], [9]]))

    def test_answers_are_scored_against_expected_locations(self) -> None:
        claim = [{"text": "x", "pages": [12]}]
        self.assertEqual(score_answer([], [[12]]), "abstained")
        self.assertEqual(score_answer(claim, [[12, 13]]), "cited")
        self.assertEqual(score_answer(claim, [[3]]), "cited elsewhere")
        self.assertEqual(score_answer(claim, [[12], [13]]), "partly cited")
        both = [*claim, {"text": "y", "pages": [13]}]
        self.assertEqual(score_answer(both, [[12], [13]]), "cited")
        self.assertEqual(score_answer(claim, None), "answered")
        self.assertEqual(score_answer(None, [[3]]), "error")

    def test_scratch_directory_refuses_an_existing_library(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            existing = root / "existing"
            with Library(existing).connect():
                pass
            with self.assertRaisesRegex(ValueError, "empty --data-dir"):
                scratch_library(existing)
            scratch = root / "scratch"
            with scratch_library(scratch).connect():
                pass
            self.assertEqual(scratch_library(scratch).directory, scratch)

    def test_comparison_separates_recoveries_regressions_and_moves(self) -> None:
        def result(id: str, rank: int | None) -> Result:
            return Result(id, "reader", id, [[1]], rank, [], 0.0, 0, 0)

        changes = compare(
            [result("a", 8), result("b", 2), result("c", 1)],
            [result("a", 3), result("b", None), result("c", 4)],
        )
        self.assertEqual([c["id"] for c in changes["recovered"]], ["a"])
        self.assertEqual([c["id"] for c in changes["regressed"]], ["b"])
        self.assertEqual([c["id"] for c in changes["moved"]], ["c"])
