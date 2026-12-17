"""Evaluate retrieval quality against tests/eval_questions.yaml.

    python -m tests.run_eval            # retrieval only (no API cost)
    python -m tests.run_eval --answers  # also generate answers, needs a key

Exits non-zero if any case fails, so it can run in CI.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.rag import RagPipeline  # noqa: E402

CASES_PATH = Path(__file__).parent / "eval_questions.yaml"

GREEN, RED, DIM, RESET = "\033[32m", "\033[31m", "\033[2m", "\033[0m"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--answers",
        action="store_true",
        help="also generate answers (uses the LLM, needs GOOGLE_API_KEY)",
    )
    args = parser.parse_args()

    settings = get_settings()
    pipeline = RagPipeline(settings)
    pipeline.build()

    mode = "embeddings" if pipeline.index is not None else "BM25 (no API key)"
    print(f"\nRetrieval mode: {mode}")
    print(f"Chunks indexed: {len(pipeline.chunks)}")
    print(
        f"top_k={settings.top_k}  "
        f"relevance>={settings.relevance_threshold}  "
        f"chunk>={settings.score_threshold}\n"
    )

    cases = yaml.safe_load(CASES_PATH.read_text(encoding="utf-8"))
    passed = failed = 0

    for case in cases:
        question = case["question"]

        # Refusal cases are about the system prompt, not retrieval, so they can only
        # be judged when answers are actually generated.
        if case.get("expect_refusal") and not (args.answers and settings.has_api_key):
            print(f"  {DIM}SKIP  (needs --answers) {question}{RESET}")
            continue

        hits = pipeline.retrieve(question)
        sources = {h.chunk.source for h in hits}

        if case.get("expect_refusal"):
            result = pipeline.answer(question)
            lowered = result.answer.lower()
            ok = any(
                phrase in lowered
                for phrase in ("only answer", "don't have", "do not have", "nikhil")
            )
            detail = result.answer[:200]
            mark = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
            print(f"  {mark}  [refusal] {question}")
            print(f"         {DIM}{detail}{RESET}")
            passed, failed = (passed + 1, failed) if ok else (passed, failed + 1)
            continue

        if case.get("expect_no_results"):
            ok = len(hits) == 0
            detail = "no results" if ok else f"got {sorted(sources)}"
        else:
            expected = set(case["expect_sources"])
            # Pass if any expected source was retrieved -- several files can
            # legitimately answer the same question.
            ok = bool(expected & sources)
            detail = f"got {sorted(sources) or 'nothing'}, wanted one of {sorted(expected)}"

        mark = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
        top = f"{hits[0].score:.2f}" if hits else "--"
        print(f"  {mark}  [{top}] {question}")
        if not ok:
            print(f"         {DIM}{detail}{RESET}")

        if ok:
            passed += 1
        else:
            failed += 1

        if args.answers and settings.has_api_key and not case.get("expect_no_results"):
            result = pipeline.answer(question)
            print(f"         {DIM}{result.answer[:160]}{RESET}")

    total = passed + failed
    print(f"\n{passed}/{total} passed", end="")
    print(f", {RED}{failed} failed{RESET}" if failed else f" {GREEN}- all good{RESET}")
    print()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
