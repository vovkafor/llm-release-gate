"""Run the real Ops RAG search, verify the reader and compare release candidates."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from statistics import mean
from typing import Any

from vendor.opsrag.corpus import Passage
from vendor.opsrag.retrieval import Search

from .domain import Case, Suite, Variant, digest, is_text, strict_json
from .judge import Example, evaluate
from .model import Model, ModelError, request

READER_FIELDS: dict[str, dict[str, Any]] = {
    "status": {"type": "string", "enum": ["answered", "insufficient_evidence"]},
    "answer": {"type": "string"}, "source": {"type": ["string", "null"]},
    "quote": {"type": ["string", "null"]},
}


@dataclass(frozen=True)
class Answer:
    status: str
    answer: str
    source: str | None
    quote: str | None


def line_reference(passage: Passage) -> dict[str, Any]:
    return {"id": passage.id, "file": passage.source, "start": passage.first_line,
            "end": passage.last_line, "quote": passage.quote}


def rank(search: Search, suite: Suite, variant: Variant, case: Case) -> tuple[list[Passage], float]:
    as_of = case.as_of
    if variant.retrieval == "first-revision":
        as_of = min(as_of, min(passage.effective for passage in suite.corpus.passages))
    result = search.rank(case.question, as_of, "bm25")
    return [hit.passage for hit in result.hits[:suite.policy.k]], result.elapsed_ms


def read_answer(
    model: Model, variant: Variant, case: Case, retrieved: list[Passage],
) -> tuple[Answer | None, list[dict[str, str]], dict[str, Any]]:
    passages = "\n\n".join(f"[{p.id}]\n{p.quote}" for p in retrieved)
    payload = f"Question: {case.question}\nRunbook evidence:\n{passages or '(none)'}"
    terms = case.question.lower()
    throttling = "http 429" in terms and "concurrency" in terms
    prompt = variant.throttling_prompt if throttling and variant.throttling_prompt else variant.prompt
    query = request(variant.model, prompt, payload, READER_FIELDS, 41, 0, "reader")
    completion = model.complete(query)
    issues = []
    details = {"input_tokens": completion.input_tokens, "output_tokens": completion.output_tokens,
               "elapsed_ms": completion.elapsed_ms, "request_sha256": digest(query)}
    try:
        reply = strict_json(completion.content)
        if not isinstance(reply, dict) or set(reply) != READER_FIELDS.keys():
            raise ValueError("Reader JSON fields do not match the schema")
        status, answer, source, quote = (reply[key] for key in ("status", "answer", "source", "quote"))
        if status not in ("answered", "insufficient_evidence") or not is_text(answer):
            raise ValueError("Reader status or answer text is invalid")
        if status == "answered" and (not is_text(source) or not is_text(quote)):
            raise ValueError("Answered responses require a source ID and a quote")
        if status == "insufficient_evidence" and (source is not None or quote is not None):
            raise ValueError("Abstentions require null source and quote")
    except (ValueError, TypeError) as error:
        return None, [{"code": "reader_schema", "detail": str(error)}], {**details, "raw": completion.content}

    if status == "answered":
        if variant.citations == "add-punctuation":
            quote += "!"
        document = next((p for p in retrieved if p.id == source), None)
        if document is None:
            issues.append({"code": "citation_source", "detail": "Citation is outside the retrieved passages."})
        elif quote not in document.quote:
            issues.append({"code": "citation_text", "detail": "Quoted text is not an exact substring of its source."})
        if not case.relevant:
            issues.append({"code": "unsupported_answer", "detail": "The reader answered a question with no expected evidence."})
        elif source not in case.relevant:
            issues.append({"code": "citation_relevance", "detail": "The citation does not match a labeled source for this question and date."})
    elif case.relevant:
        issues.append({"code": "unexpected_abstention", "detail": "The reader abstained on an answerable question."})
    return Answer(status, answer, source, quote), issues, details


def run_variant(model: Model, suite: Suite, variant: Variant, search: Search) -> dict[str, Any]:
    rows: dict[str, dict[str, Any]] = {}
    for case in suite.cases:
        retrieved, search_ms = rank(search, suite, variant, case)
        expected = [suite.passages[key] for key in case.relevant]
        hit_ids = [p.id for p in retrieved]
        recall = sum(key in hit_ids for key in case.relevant) / len(case.relevant) if expected else None
        mrr = next((1 / i for i, key in enumerate(hit_ids, 1) if key in case.relevant), 0.0) if expected else None
        try:
            answer, issues, reader = read_answer(model, variant, case, retrieved)
        except ModelError as error:
            raise ModelError(f"{variant.name}/{case.id}: {error}") from error
        review = None
        if answer and case.relevant and not issues:
            example = Example(case.question, answer.status, answer.answer, "\n".join(p.quote for p in expected))
            review = asdict(evaluate(model, suite, example))
        rows[case.id] = {
            "id": case.id, "question": case.question, "as_of": case.as_of.isoformat(),
            "expected": [line_reference(p) for p in expected], "retrieved": [line_reference(p) for p in retrieved],
            "search_ms": round(search_ms, 4), "recall": recall, "mrr": mrr,
            "answer": asdict(answer) if answer else None, "reader": reader, "issues": issues, "judge": review,
        }

    metrics = {
        "recall": mean(row["recall"] for row in rows.values() if row["recall"] is not None),
        "mrr": mean(row["mrr"] for row in rows.values() if row["mrr"] is not None),
        "passed_contract": sum(not row["issues"] for row in rows.values()),
        "search_ms": round(sum(row["search_ms"] for row in rows.values()), 3),
        "reader_ms": round(sum(row["reader"]["elapsed_ms"] for row in rows.values()), 3),
        "judge_ms": round(sum(ballot["elapsed_ms"] for row in rows.values() if row["judge"]
                              for ballot in row["judge"]["ballots"]), 3),
        "input_tokens": sum(row["reader"]["input_tokens"] for row in rows.values())
        + sum(ballot["input_tokens"] for row in rows.values() if row["judge"] for ballot in row["judge"]["ballots"]),
        "output_tokens": sum(row["reader"]["output_tokens"] for row in rows.values())
        + sum(ballot["output_tokens"] for row in rows.values() if row["judge"] for ballot in row["judge"]["ballots"]),
        "provider_fee_usd": 0.0,
    }
    return {
        "name": variant.name, "config": {k: v for k, v in asdict(variant).items() if k not in {"prompt", "throttling_prompt"}},
        "prompt_sha256": digest({"default": variant.prompt, "throttling": variant.throttling_prompt}), "metrics": metrics, "cases": rows,
    }


def compare(suite: Suite, baseline: dict[str, Any], candidate: dict[str, Any], calibration: dict[str, Any]) -> dict[str, Any]:
    blockers: list[dict[str, str]] = []
    review: list[dict[str, str]] = []
    policy = suite.policy
    for metric, allowed in (("recall", policy.max_recall_drop), ("mrr", policy.max_mrr_drop)):
        old, new = baseline["metrics"][metric], candidate["metrics"][metric]
        if old - new > allowed + 1e-12:
            blockers.append({"code": f"retrieval_{metric}", "case": "", "detail":
                             f"{metric.upper()}@{policy.k} fell from {old:.3f} to {new:.3f} (drop limit {allowed:.3f})."})
    if baseline["metrics"]["recall"] < policy.min_baseline_recall or baseline["metrics"]["passed_contract"] < len(suite.cases):
        blockers.append({"code": "baseline_unhealthy", "case": "", "detail":
                         "The baseline did not satisfy its minimum recall or reader contract."})
    if not calibration["qualified"]:
        review.append({"code": "judge_unqualified", "case": "", "detail":
                       "Calibration thresholds were not met. Judge findings require human review."})

    for key, case in candidate["cases"].items():
        blockers.extend({"case": key, **issue} for issue in case["issues"])
        if not case["judge"]:
            continue
        before, after = baseline["cases"][key]["judge"], case["judge"]["verdict"]
        if after == "pass":
            continue
        if after == "fail" and before and before["verdict"] == "pass" and calibration["qualified"]:
            blockers.append({"code": "semantic_regression", "case": key, "detail":
                             "All three verified ballots agreed the candidate failed and the baseline passed."})
        else:
            review.append({"code": "semantic_review", "case": key, "detail":
                           "The semantic comparison needs review. See the individual ballots."})
    return {
        "format": 1, "status": "BLOCKED" if blockers else "PASS WITH REVIEW" if review else "PASS",
        "k": policy.k, "blockers": blockers, "review": review, "baseline": baseline, "candidate": candidate,
        "calibration": calibration, "fingerprints": suite.fingerprints,
    }
