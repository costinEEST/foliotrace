import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from backend.evaluate_embeddings import (
    HELD_OUT_CASES,
    METHODS,
    EmbeddingIndex,
    IndexStats,
    Result,
    compare,
    evidence_rank,
    fuse,
    queries,
    run_methods,
    summarize,
    unit,
    write_reports,
)
from backend.evaluate_retrieval import WORDING_CASES
from backend.library import Library, book_passage_table

# Words that mean the same thing share a dimension, as a real model would place
# synonyms close together. Keyword search cannot see that "queue" means "deque".
VOCABULARY = {
    "deque": 0,
    "queue": 0,
    "front": 1,
    "start": 1,
    "slow": 2,
    "sluggish": 2,
    "money": 3,
    "cents": 3,
    "list": 4,
}


class FakeEmbedder:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        vectors = []
        for text in texts:
            vector = [0.0] * 6
            for word in re.findall(r"\w+", text.lower()):
                vector[VOCABULARY.get(word, 5)] += 1
            vectors.append(vector)
        return vectors


class EmbeddingExperimentTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.book_id = "7" * 64
        pages = [
            "A deque pops from the front.",
            "Floating point money loses cents.",
            "A list can be long.",
        ]
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Synthetic', 3)",
                (self.book_id,),
            )
            db.executemany(
                "INSERT INTO passages VALUES (?, ?, '', ?)",
                [(self.book_id, page, body) for page, body in enumerate(pages, 1)],
            )
        self.path = self.directory / "vectors.sqlite3"

    def open(self, embed, model="fake:1", *, digest=None):
        return EmbeddingIndex.open(
            self.library, self.book_id, self.path, model, embed, model_digest=digest
        )

    def test_the_index_is_built_once_and_reused_until_the_model_changes(self):
        embed = FakeEmbedder()
        _, stats = self.open(embed)
        self.assertEqual((stats.passages, stats.dimensions), (3, 6))
        self.assertIsNotNone(stats.build_seconds)
        self.assertGreater(stats.file_bytes, 0)

        _, reused = self.open(embed)
        self.assertIsNone(reused.build_seconds)
        self.assertEqual(len(embed.calls), 1)

        _, rebuilt = self.open(embed, model="fake:2")
        self.assertIsNotNone(rebuilt.build_seconds)
        self.assertEqual(len(embed.calls), 2)

    def test_same_size_passage_edits_and_retagged_models_invalidate_the_cache(self):
        embed = FakeEmbedder()
        self.open(embed, digest="first")
        with self.library.connect() as db, db:
            table = book_passage_table(db, self.book_id)
            assert table is not None
            db.execute(f"UPDATE {table} SET body = 'Updated text' WHERE page = 1")
        self.assertIsNotNone(self.open(embed, digest="first")[1].build_seconds)
        self.assertIsNotNone(self.open(embed, digest="second")[1].build_seconds)
        self.assertEqual(len(embed.calls), 3)

    def test_invalid_vectors_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "zero or non-finite"):
            unit([0.0, 0.0])
        with self.assertRaisesRegex(ValueError, "zero or non-finite"):
            unit([float("nan"), 1.0])
        index, _ = self.open(FakeEmbedder())
        with self.assertRaisesRegex(ValueError, "different dimensions"):
            index.ranked_pages(unit([1.0]))

    def test_similar_meaning_ranks_a_page_without_shared_words(self):
        index, _ = self.open(FakeEmbedder())
        query = unit(FakeEmbedder()(["sluggish queue start"])[0])
        self.assertEqual(index.ranked_pages(query)[0], 1)
        self.assertEqual(
            self.library.ranked_pages(self.book_id, "sluggish queue start"), []
        )

    def test_each_method_ranks_every_benchmark_query(self):
        embed = FakeEmbedder()
        index, _ = self.open(embed)
        results = run_methods(self.library, self.book_id, index, embed, "fake:1")
        self.assertEqual(list(results), list(METHODS))
        for method_results in results.values():
            self.assertEqual(len(method_results), len(queries()))
        # Every page has a cosine score, so the semantic ranking is complete.
        self.assertEqual(sorted(results["embeddings"][0].top_pages), [1, 2, 3])


class FusionAndScoringTests(TestCase):
    def test_reciprocal_rank_fusion_rewards_agreement(self):
        self.assertEqual(fuse([1, 2, 3], [3, 4, 1]), [1, 3, 2, 4])
        self.assertEqual(fuse([], [5, 6]), [5, 6])

    def test_evidence_rank_waits_for_every_group(self):
        pages = [9, 150, 4, 149]
        self.assertEqual(evidence_rank(pages, [[149], [150]]), 4)
        self.assertEqual(evidence_rank(pages, [[4, 150]]), 2)
        self.assertIsNone(evidence_rank(pages, [[7]]))

    def test_comparison_lists_recovered_and_regressed_queries(self):
        def result(rank):
            return Result("reader", 1, "Why?", rank, [], 0.01)

        baseline = [result(6), result(2), result(None)]
        other = [result(1), result(9), result(None)]
        changes = compare(baseline, other)
        self.assertEqual(
            [
                (entry["rank_before"], entry["rank_after"])
                for entry in changes["recovered"]
            ],
            [(6, 1)],
        )
        self.assertEqual(
            [
                (entry["rank_before"], entry["rank_after"])
                for entry in changes["regressed"]
            ],
            [(2, 9)],
        )
        self.assertEqual(
            summarize(other)["reader"],
            {"questions": 3, "found_top_five": 1, "found_first": 1, "mrr": 0.37},
        )

    def test_reports_share_one_schema_for_every_method(self):
        results = {
            method: [Result("held-out", 5, "Why?", rank, [1], 0.002)]
            for method, rank in zip(METHODS, (8, 2, 3), strict=True)
        }
        stats = IndexStats(passages=3, dimensions=6, build_seconds=1.5, file_bytes=10)
        with TemporaryDirectory() as directory:
            write_reports(Path(directory), results, {"model": "fake:1"}, stats)
            reports = {
                method: json.loads((Path(directory) / f"{method}.json").read_text())
                for method in METHODS
            }
        self.assertEqual(
            {
                method: report["summary"]["held-out"]["found_top_five"]
                for method, report in reports.items()
            },
            {"bm25": 0, "embeddings": 1, "hybrid": 1},
        )
        self.assertEqual(
            reports["hybrid"]["changes_from_bm25"]["recovered"][0]["rank_after"], 3
        )
        self.assertIsNone(reports["bm25"]["changes_from_bm25"])
        self.assertEqual(reports["embeddings"]["index"]["passages"], 3)


class HeldOutCaseTests(TestCase):
    def test_held_out_items_are_new_and_page_ranges_do_not_overlap(self):
        benchmark = {case[0] for case in WORDING_CASES}
        held_out = [case[0] for case in HELD_OUT_CASES]
        self.assertEqual(len(held_out), len(set(held_out)))
        self.assertFalse(benchmark & set(held_out))
        ranges = sorted(
            [(first, last) for _, first, last, _ in HELD_OUT_CASES]
            + [(first, last) for _, first, last, *_ in WORDING_CASES]
        )
        for (first, last), following in zip(
            ranges, [*ranges[1:], (671, 671)], strict=True
        ):
            self.assertTrue(1 <= first <= last < following[0] <= 671)
