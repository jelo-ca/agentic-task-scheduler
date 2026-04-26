#!/usr/bin/env python
"""Evaluation harness for the agentic task scheduler.

Usage
-----
    python eval/run_eval.py              # runs baseline + fewshot, all tiers
    python eval/run_eval.py --mode fewshot
    python eval/run_eval.py --tier medium
    python eval/run_eval.py --mode baseline --tier hard

What it measures
----------------
For each test case the harness checks five properties of the parsed output
and reports a 0/1 score per property:

  json_valid      — output was valid JSON (not a fallback empty dict)
  has_title       — title field is non-empty and contains ≥1 expected keyword
  has_time        — time_expressions list is non-empty (when expected)
  priority_ok     — priority_hint matches expected value
  duration_ok     — duration_hint is non-null iff expected

A pass requires all applicable checks to score 1.  The summary prints
per-tier breakdowns and a side-by-side baseline vs fewshot comparison so
the specialisation gain is immediately visible.
"""
from __future__ import annotations

import argparse
import sys
import time
from typing import Dict, List, Literal, Tuple

# Ensure project root is on the path when run directly
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.agents.parser_agent import parse_task, ParsedTask
from eval.test_cases import TEST_CASES, TestCase

# ── Scoring ────────────────────────────────────────────────────────────────────

Score = Dict[str, int]   # metric → 0 or 1


def _title_ok(parsed: ParsedTask, expected: dict) -> int:
    title = (parsed.get("title") or "").lower()
    if not title:
        return 0
    keywords: List[str] = expected.get("title_keywords", [])
    return int(any(kw.lower() in title for kw in keywords))


def _time_ok(parsed: ParsedTask, expected: dict) -> int:
    if not expected.get("has_time"):
        return 1  # not expected — vacuously pass
    exprs = parsed.get("time_expressions") or []
    return int(len(exprs) > 0)


def _priority_ok(parsed: ParsedTask, expected: dict) -> int:
    expected_p = expected.get("priority")
    if expected_p is None:
        return 1
    return int((parsed.get("priority_hint") or "").lower() == expected_p)


def _duration_ok(parsed: ParsedTask, expected: dict) -> int:
    want_duration = expected.get("has_duration", False)
    has_duration = bool(parsed.get("duration_hint"))
    return int(want_duration == has_duration)


def _json_valid(parsed: ParsedTask) -> int:
    # parse_task always returns a dict; it's empty/default on parse failure
    return int(bool(parsed.get("title") or parsed.get("time_expressions")))


def score_case(parsed: ParsedTask, expected: dict) -> Score:
    return {
        "json_valid": _json_valid(parsed),
        "has_title":  _title_ok(parsed, expected),
        "has_time":   _time_ok(parsed, expected),
        "priority_ok": _priority_ok(parsed, expected),
        "duration_ok": _duration_ok(parsed, expected),
    }


def total(scores: Score) -> int:
    return sum(scores.values())


MAX_SCORE = 5


# ── Runner ─────────────────────────────────────────────────────────────────────

def run_mode(
    cases: List[TestCase],
    mode: Literal["baseline", "fewshot"],
) -> List[Tuple[TestCase, ParsedTask, Score]]:
    results = []
    for case in cases:
        parsed = parse_task(case["raw_text"], mode=mode)
        s = score_case(parsed, case["expected"])
        results.append((case, parsed, s))
    return results


# ── Reporting ──────────────────────────────────────────────────────────────────

_COL_W = 14
_METRICS = ["json_valid", "has_title", "has_time", "priority_ok", "duration_ok"]


def _check(v: int) -> str:
    return "✓" if v else "✗"


def _bar(score: int, total_cases: int) -> str:
    pct = score / total_cases * 100 if total_cases else 0
    filled = int(pct / 5)
    return f"[{'█' * filled}{'░' * (20 - filled)}] {pct:5.1f}%"


def print_report(
    baseline_results: List[Tuple[TestCase, ParsedTask, Score]] | None,
    fewshot_results:  List[Tuple[TestCase, ParsedTask, Score]] | None,
    tier_filter: str | None,
) -> None:
    modes: List[Tuple[str, List | None]] = []
    if baseline_results is not None:
        modes.append(("baseline", baseline_results))
    if fewshot_results is not None:
        modes.append(("fewshot", fewshot_results))

    header = f"\n{'═' * 72}\n  Agentic Task Scheduler — Parser Evaluation\n{'═' * 72}"
    if tier_filter:
        header += f"\n  Tier filter: {tier_filter}"
    print(header)

    for mode_name, results in modes:
        print(f"\n{'─' * 72}")
        print(f"  MODE: {mode_name.upper()}")
        print(f"{'─' * 72}")
        print(
            f"  {'ID':<14} {'TIER':<8} "
            + " ".join(f"{m[:9]:<9}" for m in _METRICS)
            + "  TOTAL"
        )
        print(f"  {'─'*14} {'─'*8} " + " ".join("─" * 9 for _ in _METRICS) + "  ─────")

        tier_totals: Dict[str, List[int]] = {}
        overall_total = 0

        for case, parsed, s in results:
            row = (
                f"  {case['id']:<14} {case['tier']:<8} "
                + " ".join(f"  {_check(s[m]):<7}" for m in _METRICS)
                + f"  {total(s)}/{MAX_SCORE}"
            )
            print(row)
            tier_totals.setdefault(case["tier"], []).append(total(s))
            overall_total += total(s)

        max_total = len(results) * MAX_SCORE
        print(f"\n  Overall: {overall_total}/{max_total}  {_bar(overall_total, max_total)}")

        print("\n  By tier:")
        for tier, scores_list in sorted(tier_totals.items()):
            n = len(scores_list) * MAX_SCORE
            s_sum = sum(scores_list)
            print(f"    {tier:<8} {s_sum}/{n}  {_bar(s_sum, n)}")

    # Side-by-side delta if both modes ran
    if baseline_results and fewshot_results:
        print(f"\n{'─' * 72}")
        print("  DELTA: fewshot − baseline  (per metric, total across all cases)")
        print(f"{'─' * 72}")

        b_totals = {m: sum(s[m] for _, _, s in baseline_results) for m in _METRICS}
        f_totals = {m: sum(s[m] for _, _, s in fewshot_results) for m in _METRICS}
        n = len(baseline_results)

        for m in _METRICS:
            delta = f_totals[m] - b_totals[m]
            sign = "+" if delta > 0 else ""
            bar = "▲" * abs(delta) if delta > 0 else "▼" * abs(delta)
            print(f"  {m:<14}  baseline {b_totals[m]}/{n}  fewshot {f_totals[m]}/{n}  {sign}{delta} {bar}")

        total_b = sum(b_totals.values())
        total_f = sum(f_totals.values())
        delta_t = total_f - total_b
        sign = "+" if delta_t >= 0 else ""
        print(
            f"\n  TOTAL DELTA: {sign}{delta_t}  "
            f"(baseline {total_b}/{n * MAX_SCORE}, fewshot {total_f}/{n * MAX_SCORE})"
        )

    print(f"\n{'═' * 72}\n")


# ── Entry point ────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run parser evaluation for baseline vs fewshot modes."
    )
    parser.add_argument(
        "--mode",
        choices=["baseline", "fewshot", "both"],
        default="both",
        help="Which prompt mode(s) to evaluate (default: both)",
    )
    parser.add_argument(
        "--tier",
        choices=["simple", "medium", "hard"],
        default=None,
        help="Filter test cases by difficulty tier",
    )
    args = parser.parse_args()

    cases = TEST_CASES
    if args.tier:
        cases = [c for c in cases if c["tier"] == args.tier]

    if not cases:
        print(f"No test cases match tier '{args.tier}'.")
        sys.exit(1)

    run_baseline = args.mode in ("baseline", "both")
    run_fewshot  = args.mode in ("fewshot",  "both")

    baseline_results = fewshot_results = None

    if run_baseline:
        print(f"Running baseline on {len(cases)} case(s)…", flush=True)
        t0 = time.time()
        baseline_results = run_mode(cases, "baseline")
        print(f"  done in {time.time() - t0:.1f}s")

    if run_fewshot:
        print(f"Running fewshot  on {len(cases)} case(s)…", flush=True)
        t0 = time.time()
        fewshot_results = run_mode(cases, "fewshot")
        print(f"  done in {time.time() - t0:.1f}s")

    print_report(baseline_results, fewshot_results, args.tier)


if __name__ == "__main__":
    main()
