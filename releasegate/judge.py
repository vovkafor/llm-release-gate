"""Check judge evidence, require agreement across three ballots and measure calibration."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .domain import Suite, is_text, read_json, strict_json
from .model import Model, ModelError, request

FIELDS: dict[str, dict[str, Any]] = {
    "reason": {"type": "string"},
    "verdict": {"type": "string", "enum": ["pass", "fail"]},
    "answer_quote": {"type": "string"},
    "reference_quote": {"type": "string"},
}


@dataclass(frozen=True)
class Example:
    question: str
    status: str
    answer: str
    reference: str


@dataclass(frozen=True)
class Ballot:
    verdict: str
    reason: str
    answer_quote: str = ""
    reference_quote: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    elapsed_ms: float = 0.0


@dataclass(frozen=True)
class Review:
    verdict: str
    ballots: list[Ballot]

    @property
    def input_tokens(self) -> int:
        return sum(ballot.input_tokens for ballot in self.ballots)

    @property
    def output_tokens(self) -> int:
        return sum(ballot.output_tokens for ballot in self.ballots)

    @property
    def elapsed_ms(self) -> float:
        return sum(ballot.elapsed_ms for ballot in self.ballots)


def evaluate(model: Model, suite: Suite, example: Example) -> Review:
    ballots = []
    payload = (
        f"Question: {example.question}\n"
        f"Reference: {example.reference or '(no reference)'}\n"
        f"Answer status: {example.status}\nAnswer: {example.answer}"
    )
    for seed in suite.policy.judge_seeds:
        query = request(suite.policy.judge_model, suite.judge_prompt, payload, FIELDS, seed, 0.2, "review")
        try:
            completion = model.complete(query)
        except (ModelError, ValueError) as error:
            ballots.append(Ballot("invalid", str(error)))
            continue
        usage = (completion.input_tokens, completion.output_tokens, completion.elapsed_ms)
        try:
            reply = strict_json(completion.content)
            if not isinstance(reply, dict) or set(reply) != FIELDS.keys():
                raise ValueError("Invalid review fields")
            verdict, reason = reply["verdict"], reply["reason"]
            answer, reference = reply["answer_quote"], reply["reference_quote"]
            if verdict not in ("pass", "fail") or not is_text(reason):
                raise ValueError("Invalid verdict or reason")
            if not is_text(answer) or answer not in example.answer:
                raise ValueError("Judge answer evidence was not found verbatim")
            if not isinstance(reference, str) or (
                (not reference.strip() or reference not in example.reference) if example.reference else reference != ""
            ):
                raise ValueError("Judge reference evidence was not found verbatim")
            ballots.append(Ballot(verdict, reason, answer, reference, *usage))
        except (ValueError, TypeError) as error:
            ballots.append(Ballot("invalid", str(error), "", "", *usage))
    verdicts = {ballot.verdict for ballot in ballots}
    consensus = ballots[0].verdict if len(verdicts) == 1 and verdicts <= {"pass", "fail"} else "review"
    return Review(consensus, ballots)


def calibrate(model: Model, suite: Suite, path: Path) -> dict[str, Any]:
    labels = read_json(path)
    rows = []
    seen: set[str] = set()
    for row in labels:
        key = row["id"]
        if not is_text(key) or key in seen or row["label"] not in ("pass", "fail"):
            raise ValueError("Invalid or duplicate judge holdout label")
        example = Example(*(row[x] for x in ("question", "status", "answer", "reference")))
        if (
            not is_text(example.question) or not is_text(example.answer) or not isinstance(example.reference, str)
            or example.status != "answered" or not example.reference.strip()
        ):
            raise ValueError(f"{key}: invalid judge holdout example")
        seen.add(key)
        review = evaluate(model, suite, example)
        rows.append({"id": key, "example": asdict(example), "expected": row["label"], **asdict(review)})

    count = len(rows)
    expected_fail = sum(row["expected"] == "fail" for row in rows)
    predicted_fail = sum(row["verdict"] == "fail" for row in rows)
    true_fail = sum(row["verdict"] == row["expected"] == "fail" for row in rows)
    correct = sum(row["verdict"] == row["expected"] for row in rows)
    agreement = correct / count if count else 0.0
    fail_precision = true_fail / predicted_fail if predicted_fail else 0.0
    fail_recall = true_fail / expected_fail if expected_fail else 0.0
    policy = suite.policy
    return {
        "qualified": min(expected_fail, count - expected_fail) >= policy.judge_min_labels_per_class
        and agreement >= policy.judge_min_agreement and fail_precision >= policy.judge_min_fail_precision
        and fail_recall >= policy.judge_min_fail_recall,
        "model": policy.judge_model, "seeds": policy.judge_seeds,
        "count": count, "correct": correct, "agreement": agreement,
        "fail_precision": fail_precision, "fail_recall": fail_recall,
        "false_blocks": predicted_fail - true_fail, "review": sum(row["verdict"] == "review" for row in rows),
        "thresholds": {
            "agreement": policy.judge_min_agreement, "fail_precision": policy.judge_min_fail_precision,
            "fail_recall": policy.judge_min_fail_recall, "labels_per_class": policy.judge_min_labels_per_class,
        },
        "rows": rows,
    }
