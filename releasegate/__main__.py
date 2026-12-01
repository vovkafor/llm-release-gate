"""Run one release comparison or reproduce the full portfolio demo."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

from vendor.opsrag.retrieval import Search

from .domain import FIXTURES, Suite, digest, read_json
from .gate import compare, run_variant
from .judge import calibrate
from .model import LocalChat, Model, ModelError, Tape

SCENARIOS = {
    "prompt-regression": "semantic_regression",
    "retrieval-regression": "retrieval_recall",
    "citation-regression": "citation_text",
    "fixed": None,
}


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("compare", "demo"))
    cli.add_argument("--baseline", default="baseline")
    cli.add_argument("--candidate", default="fixed")
    cli.add_argument("--fixtures", type=Path, default=FIXTURES)
    cli.add_argument("--out", type=Path, default=Path("reports"))
    cli.add_argument("--capture", type=Path, default=None, help="Defaults to the capture in the fixture directory.")
    cli.add_argument("--endpoint", help="Use a local chat-completions server instead of replay.")
    cli.add_argument("--record", action="store_true", help="Save live responses into the capture by request SHA-256.")
    cli.add_argument("--model-file", type=Path, help="Hash local weights for the recording's provenance.")
    cli.add_argument("--runtime", help="Record the inference server and backend version.")
    return cli


def write_report(out: Path, report: dict[str, Any]) -> None:
    from .report import render, summary

    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "index.html").write_text(render(report), encoding="utf-8")
    (out / "summary.md").write_text(summary(report), encoding="utf-8")


def main() -> int:
    args = parser().parse_args()
    try:
        suite = Suite.load(args.fixtures)
        names = list(SCENARIOS) if args.command == "demo" else [args.candidate]
        unknown = {args.baseline, *names} - suite.variants.keys()
        if unknown:
            raise ValueError(f"Unknown variant(s): {', '.join(sorted(unknown))}")
        if args.record and not all((args.endpoint, args.model_file, args.runtime)):
            raise ValueError("Recording requires --endpoint, --model-file and --runtime")
        provenance = {}
        if args.model_file:
            with args.model_file.open("rb") as weights:
                provenance = {"weights_file": args.model_file.name, "weights_sha256": hashlib.file_digest(weights, "sha256").hexdigest()}
        if args.runtime:
            provenance["runtime"] = args.runtime
        mode = "replay"
        model: Model
        tape_path = args.capture if args.capture is not None else args.fixtures / "capture.json"
        if args.record:
            tape = Tape(tape_path, LocalChat(args.endpoint), provenance)
            model, mode = tape, "recording"
        elif args.endpoint:
            model, mode = LocalChat(args.endpoint), "live"
        else:
            tape = Tape(tape_path)
            model, provenance = tape, tape.provenance

        holdout = args.fixtures / "judge-holdout.json"
        suite.fingerprints["judge_holdout"] = digest(read_json(holdout))
        print(f"Calibrating judge ({mode})...", file=sys.stderr, flush=True)
        calibration = calibrate(model, suite, holdout)
        print(f"Judge {'qualified' if calibration['qualified'] else 'advisory'}: "
              f"{calibration['correct']}/{calibration['count']} matched labels.", file=sys.stderr, flush=True)
        search = Search(suite.corpus)
        print(f"Running {args.baseline}...", file=sys.stderr, flush=True)
        baseline = run_variant(model, suite, suite.variants[args.baseline], search)
        reports: list[dict[str, Any]] = []
        valid_demo = True
        for name in names:
            print(f"Running {name}...", file=sys.stderr, flush=True)
            candidate = run_variant(model, suite, suite.variants[name], search)
            result = {
                **compare(suite, baseline, candidate, calibration), "mode": mode, "provenance": provenance,
                "commit": os.environ.get("GITHUB_SHA"), "demo": args.command == "demo",
            }
            if mode == "replay":
                result["fingerprints"]["capture"] = digest(read_json(tape_path))
            reports.append(result)
            write_report(args.out / name if args.command == "demo" else args.out, result)
            print(f"{name}: {result['status']} ({len(result['blockers'])} blocking findings)")
            if args.command == "demo":
                expected = SCENARIOS[name]
                matched = (any(finding["code"] == expected for finding in result["blockers"])
                           if expected else result["status"] == "PASS")
                if not matched:
                    valid_demo = False
                    print(f"Unexpected demo result for {name}; expected {expected or 'PASS'}.", file=sys.stderr)
        if args.command == "demo":
            from .report import demo_index

            (args.out / "index.html").write_text(demo_index(reports), encoding="utf-8")
            return 0 if valid_demo else 1
        return int(reports[0]["status"] == "BLOCKED")
    except (ValueError, TypeError, LookupError, OSError, ModelError) as error:
        print(f"Release gate could not complete: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
