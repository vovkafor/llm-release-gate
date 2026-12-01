"""Regression tests for verdict policy, replay identity and output handling."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from vendor.opsrag.retrieval import Search

from releasegate.domain import FIXTURES, Suite, strict_json
from releasegate.gate import compare, run_variant
from releasegate.judge import Example, calibrate, evaluate
from releasegate.model import Completion, ModelError, Tape
from releasegate.report import render


class Ballots:
    def __init__(self, responses: list[str]) -> None:
        self.responses = iter(responses)

    def complete(self, request: dict[str, Any]) -> Completion:
        return Completion(next(self.responses), 20, 8, 10.0)


class JudgePolicyTests(unittest.TestCase):
    suite = Suite.load(FIXTURES)
    example = Example("How many worker replicas?", "answered", "Use two.", "Use one.")

    @staticmethod
    def vote(verdict: str, answer: str = "Use two.") -> str:
        return json.dumps({
            "reason": "The reference expects one replica.",
            "verdict": verdict, "answer_quote": answer, "reference_quote": "Use one.",
        })

    def test_split_ballots_cannot_block_a_release(self) -> None:
        votes = Ballots([self.vote("pass"), self.vote("fail"), self.vote("fail")])
        decision = evaluate(votes, self.suite, self.example)
        self.assertEqual(decision.verdict, "review")

    def test_invalid_evidence_cannot_be_a_consensus(self) -> None:
        votes = Ballots([self.vote("fail"), self.vote("fail"), self.vote("fail", "made up")])
        decision = evaluate(votes, self.suite, self.example)
        self.assertEqual(decision.verdict, "review")
        self.assertEqual(decision.ballots[2].verdict, "invalid")

    def test_unanimous_valid_failure_is_kept(self) -> None:
        votes = Ballots([self.vote("fail")] * 3)
        self.assertEqual(evaluate(votes, self.suite, self.example).verdict, "fail")

    def test_duplicate_json_fields_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            strict_json('{"verdict":"pass","verdict":"fail"}')


class ReleaseTests(unittest.TestCase):
    suite: Suite
    tape: Tape
    calibration: dict[str, Any]
    search: Search
    baseline: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.suite = Suite.load(FIXTURES)
        cls.tape = Tape(FIXTURES / "capture.json")
        cls.calibration = calibrate(cls.tape, cls.suite, FIXTURES / "judge-holdout.json")
        cls.search = Search(cls.suite.corpus)
        cls.baseline = run_variant(cls.tape, cls.suite, cls.suite.variants["baseline"], cls.search)

    def release(self, name: str, calibration: dict[str, Any] | None = None) -> dict[str, Any]:
        candidate = run_variant(self.tape, self.suite, self.suite.variants[name], self.search)
        return compare(self.suite, self.baseline, candidate, calibration or self.calibration)

    def test_prompt_can_fail_with_a_valid_quote_and_no_retrieval_drop(self) -> None:
        report = self.release("prompt-regression")
        self.assertEqual({item["code"] for item in report["blockers"]}, {"semantic_regression"})
        self.assertEqual(report["candidate"]["cases"]["payment-throttle"]["issues"], [])
        self.assertEqual(report["candidate"]["metrics"]["recall"], report["baseline"]["metrics"]["recall"])

    def test_old_runbook_drops_retrieval_score(self) -> None:
        report = self.release("retrieval-regression")
        self.assertIn("retrieval_recall", {item["code"] for item in report["blockers"]})
        self.assertLess(report["candidate"]["metrics"]["mrr"], report["baseline"]["metrics"]["mrr"])

    def test_citation_integrity_is_an_independent_blocker(self) -> None:
        report = self.release("citation-regression")
        self.assertEqual({item["code"] for item in report["blockers"]}, {"citation_text"})

    def test_fixed_candidate_passes(self) -> None:
        self.assertEqual(self.release("fixed")["status"], "PASS")

    def test_unqualified_judge_cannot_block_on_semantics(self) -> None:
        report = self.release("prompt-regression", {**self.calibration, "qualified": False})
        self.assertEqual(report["status"], "PASS WITH REVIEW")
        self.assertEqual(report["blockers"], [])

    def test_capture_miss_does_not_silently_fall_back(self) -> None:
        with self.assertRaisesRegex(ModelError, "No recorded response"):
            self.tape.complete({"changed": True})

    def test_weights_provenance_cannot_be_replaced_when_resuming(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.json"
            Tape(path, Ballots(["recorded"]), {"weights_sha256": "old"}).complete({"fixed": True})
            with self.assertRaisesRegex(ValueError, "Capture provenance changed"):
                Tape(path, Ballots(["replacement"]), {"weights_sha256": "new"})

    def test_report_escapes_model_content(self) -> None:
        result = self.release("fixed")
        result["mode"] = "replay"
        result["candidate"]["cases"]["payment-throttle"]["answer"]["answer"] = "<script>alert(1)</script>"
        html = render(result)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
