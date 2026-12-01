"""Validated inputs for the Ops RAG scenario and the release policy."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, TypeGuard

from vendor.opsrag.corpus import Corpus, Passage

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        result[key] = value
    return result


def strict_json(value: str) -> Any:
    return json.loads(value, object_pairs_hook=unique_object)


def read_json(path: Path) -> Any:
    return strict_json(path.read_text(encoding="utf-8"))


def is_text(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(value.strip())


@dataclass(frozen=True)
class Case:
    id: str
    as_of: date
    question: str
    relevant: tuple[str, ...]


@dataclass(frozen=True)
class Variant:
    name: str
    prompt: str
    model: str
    retrieval: str
    citations: str
    throttling_prompt: str | None = None


@dataclass(frozen=True)
class Policy:
    k: int
    max_recall_drop: float
    max_mrr_drop: float
    min_baseline_recall: float
    judge_model: str
    judge_seeds: list[int]
    judge_min_agreement: float
    judge_min_fail_precision: float
    judge_min_fail_recall: float
    judge_min_labels_per_class: int


@dataclass(frozen=True)
class Suite:
    corpus: Corpus
    passages: dict[str, Passage]
    cases: tuple[Case, ...]
    variants: dict[str, Variant]
    policy: Policy
    judge_prompt: str
    fingerprints: dict[str, str]

    @classmethod
    def load(cls, root: Path) -> Suite:
        corpus = Corpus.load(root / "runbooks")
        passages = {passage.id: passage for passage in corpus.passages}
        raw_cases = read_json(root / "cases.json")
        cases: list[Case] = []
        seen: set[str] = set()
        for item in raw_cases:
            key, question, references = item["id"], item["question"], item["relevant"]
            if not is_text(key) or key in seen or not is_text(question) or not isinstance(references, list):
                raise ValueError("Invalid or duplicate evaluation case")
            as_of = date.fromisoformat(item["as_of"])
            active = {passage.id for passage in corpus.active(as_of)}
            if any(not is_text(ref) or ref not in active for ref in references) or len(set(references)) != len(references):
                raise ValueError(f"{key}: relevance labels must name unique active passages")
            seen.add(key)
            cases.append(Case(key, as_of, question, tuple(references)))
        if not any(case.relevant for case in cases) or not any(not case.relevant for case in cases):
            raise ValueError("Include both answerable and unsupported cases")

        catalog = read_json(root / "configs" / "catalog.json")
        variants = {}
        def load_prompt(name: str, prompt_id: object) -> str:
            if not is_text(prompt_id) or not all(c.isascii() and (c.isalnum() or c in "-_") for c in prompt_id):
                raise ValueError(f"{name}: invalid prompt ID")
            prompt = (root / "prompts" / f"{prompt_id}.txt").read_text(encoding="utf-8").strip()
            if not prompt:
                raise ValueError(f"{name}: empty prompt")
            return prompt

        for name, config in catalog.items():
            if config["retrieval"] not in {"dated", "first-revision"} or config["citations"] not in {
                "exact", "add-punctuation",
            } or not is_text(config["model"]):
                raise ValueError(f"{name}: invalid release configuration")
            primary = load_prompt(name, config["prompt"])
            override = config.get("throttling_prompt")
            variants[name] = Variant(
                name, primary, config["model"], config["retrieval"], config["citations"],
                load_prompt(name, override) if override is not None else None,
            )

        raw_policy = read_json(root / "policy.json")
        policy = Policy(**raw_policy)
        rates = (
            policy.max_recall_drop, policy.max_mrr_drop, policy.min_baseline_recall,
            policy.judge_min_agreement, policy.judge_min_fail_precision, policy.judge_min_fail_recall,
        )
        if (
            any(type(value) not in {int, float} or not 0 <= value <= 1 for value in rates)
            or type(policy.k) is not int or not 1 <= policy.k <= 5
            or not isinstance(policy.judge_seeds, list) or len(policy.judge_seeds) != 3
            or any(type(seed) is not int or seed < 0 for seed in policy.judge_seeds)
            or len(set(policy.judge_seeds)) != 3
            or not is_text(policy.judge_model)
            or type(policy.judge_min_labels_per_class) is not int or policy.judge_min_labels_per_class < 1
        ):
            raise ValueError("Invalid release policy")
        judge_prompt = (root / "prompts" / "judge.txt").read_text(encoding="utf-8").strip()
        if not judge_prompt:
            raise ValueError("Empty judge prompt")
        return cls(corpus, passages, tuple(cases), variants, policy, judge_prompt, {
            "cases": digest(raw_cases), "policy": digest(raw_policy),
            "corpus": digest(corpus.sources), "judge_prompt": digest(judge_prompt),
        })
