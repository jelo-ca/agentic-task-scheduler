#!/usr/bin/env python
"""Deep evaluation harness for parser robustness and performance.

This script extends the baseline eval by running:
1) Context-size sensitivity tests (clean prompts + varying injected context)
2) Regression perturbation tests (typos, ambiguity, conflicting priority cues)

Outputs (under assets/artifacts by default):
- deep_eval_results.csv
- deep_eval_summary.csv
- deep_accuracy_by_context.png
- deep_latency_by_context.png
- deep_precision_recall_f1.png
- deep_regression_impact.png
- deep_latency_vs_accuracy.png
"""
from __future__ import annotations

import argparse
import os
import random
import string
import sys
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Literal

import pandas as pd
import matplotlib.pyplot as plt

# Ensure project root is on path when run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.agents.parser_agent import parse_task, ParsedTask
from eval.test_cases import TEST_CASES, TestCase

Mode = Literal["baseline", "fewshot"]

METRICS = [
    "json_valid",
    "has_title",
    "has_time",
    "priority_ok",
    "duration_ok",
    "recurrence_ok",
]

CONTEXT_LEVELS: Dict[str, int] = {
    "none": 0,
    "small": 60,
    "medium": 180,
    "large": 420,
}

REGRESSION_TYPES = [
    "clean",
    "typo_noise",
    "temporal_ambiguity",
    "priority_conflict",
]


@dataclass
class EvalRow:
    mode: str
    case_id: str
    tier: str
    experiment: str
    condition: str
    context_tokens: int
    latency_ms: float
    success: int
    total: int
    max_total: int
    score_pct: float
    pass_case: int
    priority_predicted: int
    priority_tp: int
    priority_fp: int
    priority_fn: int
    json_valid: int
    has_title: int
    has_time: int
    priority_ok: int
    duration_ok: int
    recurrence_ok: int
    title: str
    priority_hint: str
    duration_hint: str
    recurrence_hint: str
    time_expression_count: int
    error: str

    def as_dict(self) -> Dict[str, Any]:
        return self.__dict__


def _random_noise_words(tokens: int) -> str:
    if tokens <= 0:
        return ""
    # Deterministic filler words to keep runs reproducible.
    random.seed(42 + tokens)
    vocab = [
        "note", "context", "background", "project", "roadmap", "team", "alignment",
        "update", "review", "board", "ops", "priority", "general", "discussion",
    ]
    words = [random.choice(vocab) for _ in range(tokens)]
    return " ".join(words)


def _inject_context(raw_text: str, tokens: int) -> str:
    if tokens <= 0:
        return raw_text
    noise = _random_noise_words(tokens)
    return (
        "Background context (may be irrelevant): "
        f"{noise}\n"
        f"Actual scheduling request: {raw_text}"
    )


def _make_typo_noise(text: str) -> str:
    def typo(word: str) -> str:
        if len(word) < 5:
            return word
        idx = min(2, len(word) - 2)
        return word[:idx] + word[idx + 1] + word[idx] + word[idx + 2 :]

    words = text.split()
    for i in range(0, len(words), 4):
        words[i] = typo(words[i].strip(string.punctuation))
    return " ".join(words)


def _make_temporal_ambiguity(text: str) -> str:
    return f"{text}. If that does not work, maybe sometime later this week."


def _make_priority_conflict(text: str) -> str:
    return f"{text}. This is low priority but also urgent and critical."


def _apply_regression(text: str, regression_type: str) -> str:
    if regression_type == "clean":
        return text
    if regression_type == "typo_noise":
        return _make_typo_noise(text)
    if regression_type == "temporal_ambiguity":
        return _make_temporal_ambiguity(text)
    if regression_type == "priority_conflict":
        return _make_priority_conflict(text)
    return text


def _title_ok(parsed: ParsedTask, expected: dict) -> int:
    title = (parsed.get("title") or "").lower()
    if not title:
        return 0
    keywords: List[str] = expected.get("title_keywords", [])
    return int(any(kw.lower() in title for kw in keywords))


def _time_ok(parsed: ParsedTask, expected: dict) -> int:
    if not expected.get("has_time"):
        return 1
    return int(bool(parsed.get("time_expressions")))


def _priority_ok(parsed: ParsedTask, expected: dict) -> int:
    expected_p = expected.get("priority")
    if expected_p is None:
        return 1
    return int((parsed.get("priority_hint") or "").lower() == expected_p)


def _duration_ok(parsed: ParsedTask, expected: dict) -> int:
    want_duration = expected.get("has_duration", False)
    has_duration = bool(parsed.get("duration_hint"))
    return int(want_duration == has_duration)


def _recurrence_ok(parsed: ParsedTask, expected: dict) -> int:
    expected_recurring = expected.get("is_recurring")
    if expected_recurring is None:
        return 1
    has_recurrence = bool(parsed.get("recurrence_hint"))
    return int(expected_recurring == has_recurrence)


def _json_valid(parsed: ParsedTask) -> int:
    return int(bool(parsed.get("title") or parsed.get("time_expressions")))


def _score(parsed: ParsedTask, expected: dict) -> Dict[str, int]:
    return {
        "json_valid": _json_valid(parsed),
        "has_title": _title_ok(parsed, expected),
        "has_time": _time_ok(parsed, expected),
        "priority_ok": _priority_ok(parsed, expected),
        "duration_ok": _duration_ok(parsed, expected),
        "recurrence_ok": _recurrence_ok(parsed, expected),
    }


def _priority_confusion(parsed: ParsedTask, expected: dict) -> Dict[str, int]:
    expected_has = expected.get("priority") is not None
    predicted_has = bool(parsed.get("priority_hint"))
    correct = _priority_ok(parsed, expected) == 1
    tp = int(predicted_has and expected_has and correct)
    fp = int(predicted_has and (not correct))
    fn = int(expected_has and (not (predicted_has and correct)))
    return {
        "priority_predicted": int(predicted_has),
        "priority_tp": tp,
        "priority_fp": fp,
        "priority_fn": fn,
    }


def _evaluate_single(
    *,
    mode: Mode,
    case: TestCase,
    experiment: str,
    condition: str,
    transformed_text: str,
    context_tokens: int,
) -> EvalRow:
    start = time.perf_counter()
    error = ""
    try:
        parsed = parse_task(transformed_text, mode=mode)
        success = 1
    except Exception as exc:
        parsed = {
            "title": "",
            "time_expressions": [],
            "duration_hint": None,
            "recurrence_hint": None,
            "priority_hint": None,
            "description_fragments": [],
        }
        success = 0
        error = str(exc)
    latency_ms = (time.perf_counter() - start) * 1000.0

    score = _score(parsed, case["expected"])
    total = sum(score.values())
    max_total = len(METRICS)
    confusion = _priority_confusion(parsed, case["expected"])

    return EvalRow(
        mode=mode,
        case_id=case["id"],
        tier=case["tier"],
        experiment=experiment,
        condition=condition,
        context_tokens=context_tokens,
        latency_ms=round(latency_ms, 2),
        success=success,
        total=total,
        max_total=max_total,
        score_pct=round(total / max_total * 100.0, 2),
        pass_case=int(total == max_total),
        priority_predicted=confusion["priority_predicted"],
        priority_tp=confusion["priority_tp"],
        priority_fp=confusion["priority_fp"],
        priority_fn=confusion["priority_fn"],
        json_valid=score["json_valid"],
        has_title=score["has_title"],
        has_time=score["has_time"],
        priority_ok=score["priority_ok"],
        duration_ok=score["duration_ok"],
        recurrence_ok=score["recurrence_ok"],
        title=(parsed.get("title") or ""),
        priority_hint=(parsed.get("priority_hint") or ""),
        duration_hint=(parsed.get("duration_hint") or ""),
        recurrence_hint=(parsed.get("recurrence_hint") or ""),
        time_expression_count=len(parsed.get("time_expressions") or []),
        error=error,
    )


def _build_summary(df: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        df.groupby(["experiment", "condition", "mode"], dropna=False)
        .agg(
            samples=("case_id", "count"),
            avg_score_pct=("score_pct", "mean"),
            pass_rate=("pass_case", "mean"),
            avg_latency_ms=("latency_ms", "mean"),
            p95_latency_ms=("latency_ms", lambda s: s.quantile(0.95)),
            success_rate=("success", "mean"),
            priority_tp=("priority_tp", "sum"),
            priority_fp=("priority_fp", "sum"),
            priority_fn=("priority_fn", "sum"),
        )
        .reset_index()
    )

    grouped["priority_precision"] = grouped.apply(
        lambda r: 0.0 if (r["priority_tp"] + r["priority_fp"]) == 0 else r["priority_tp"] / (r["priority_tp"] + r["priority_fp"]),
        axis=1,
    )
    grouped["priority_recall"] = grouped.apply(
        lambda r: 0.0 if (r["priority_tp"] + r["priority_fn"]) == 0 else r["priority_tp"] / (r["priority_tp"] + r["priority_fn"]),
        axis=1,
    )
    grouped["priority_f1"] = grouped.apply(
        lambda r: 0.0
        if (r["priority_precision"] + r["priority_recall"]) == 0
        else (2 * r["priority_precision"] * r["priority_recall"]) / (r["priority_precision"] + r["priority_recall"]),
        axis=1,
    )

    for col in ["pass_rate", "success_rate", "priority_precision", "priority_recall", "priority_f1"]:
        grouped[col] = grouped[col] * 100.0

    return grouped.sort_values(["experiment", "condition", "mode"])


def _save_accuracy_by_context(summary: pd.DataFrame, out_dir: str) -> None:
    context_df = summary[summary["experiment"] == "context_sensitivity"].copy()
    if context_df.empty:
        return
    order = ["none", "small", "medium", "large"]
    fig, ax = plt.subplots(figsize=(9, 5))
    for mode in sorted(context_df["mode"].unique()):
        mdf = context_df[context_df["mode"] == mode].set_index("condition").reindex(order).dropna()
        ax.plot(mdf.index, mdf["avg_score_pct"], marker="o", label=mode)
    ax.set_title("Accuracy vs Context Amount")
    ax.set_xlabel("Injected Context Level")
    ax.set_ylabel("Average Score (%)")
    ax.set_ylim(0, 100)
    ax.grid(alpha=0.3, linestyle="--")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "deep_accuracy_by_context.png"), dpi=180)
    plt.close(fig)


def _save_latency_by_context(summary: pd.DataFrame, out_dir: str) -> None:
    context_df = summary[summary["experiment"] == "context_sensitivity"].copy()
    if context_df.empty:
        return
    order = ["none", "small", "medium", "large"]
    fig, ax = plt.subplots(figsize=(9, 5))
    for mode in sorted(context_df["mode"].unique()):
        mdf = context_df[context_df["mode"] == mode].set_index("condition").reindex(order).dropna()
        ax.plot(mdf.index, mdf["avg_latency_ms"], marker="o", label=mode)
    ax.set_title("Latency vs Context Amount")
    ax.set_xlabel("Injected Context Level")
    ax.set_ylabel("Average Latency (ms)")
    ax.grid(alpha=0.3, linestyle="--")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "deep_latency_by_context.png"), dpi=180)
    plt.close(fig)


def _save_precision_recall_f1(summary: pd.DataFrame, out_dir: str) -> None:
    clean = summary[(summary["condition"] == "clean") & (summary["experiment"] == "regression_impact")]
    if clean.empty:
        return
    fig, ax = plt.subplots(figsize=(9, 5))
    x = list(range(len(clean)))
    width = 0.25
    ax.bar([i - width for i in x], clean["priority_precision"], width=width, label="precision")
    ax.bar(x, clean["priority_recall"], width=width, label="recall")
    ax.bar([i + width for i in x], clean["priority_f1"], width=width, label="f1")
    ax.set_xticks(x)
    ax.set_xticklabels(clean["mode"])
    ax.set_ylim(0, 100)
    ax.set_ylabel("Percent (%)")
    ax.set_title("Priority Classification Quality (Clean Inputs)")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "deep_precision_recall_f1.png"), dpi=180)
    plt.close(fig)


def _save_regression_impact(summary: pd.DataFrame, out_dir: str) -> None:
    reg = summary[summary["experiment"] == "regression_impact"].copy()
    if reg.empty:
        return
    baseline = reg[reg["condition"] == "clean"][["mode", "avg_score_pct"]].rename(columns={"avg_score_pct": "clean_score"})
    merged = reg.merge(baseline, on="mode", how="left")
    merged["score_drop"] = merged["clean_score"] - merged["avg_score_pct"]
    target = merged[merged["condition"] != "clean"]

    fig, ax = plt.subplots(figsize=(10, 5))
    labels = [f"{r.mode}:{r.condition}" for r in target.itertuples()]
    values = [float(v) for v in target["score_drop"].values]
    bars = ax.bar(labels, values)
    ax.set_ylabel("Accuracy Drop vs Clean (%)")
    ax.set_title("Regression Impact by Perturbation")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.tick_params(axis="x", rotation=30)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2.0, value + 0.3, f"{value:.1f}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "deep_regression_impact.png"), dpi=180)
    plt.close(fig)


def _save_latency_accuracy_scatter(df: pd.DataFrame, out_dir: str) -> None:
    fig, ax = plt.subplots(figsize=(8, 5))
    for mode in sorted(df["mode"].unique()):
        mdf = df[df["mode"] == mode]
        ax.scatter(mdf["latency_ms"], mdf["score_pct"], label=mode, alpha=0.65, s=22)
    ax.set_title("Latency vs Accuracy Distribution")
    ax.set_xlabel("Latency (ms)")
    ax.set_ylabel("Score (%)")
    ax.set_ylim(0, 100)
    ax.grid(alpha=0.3, linestyle="--")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "deep_latency_vs_accuracy.png"), dpi=180)
    plt.close(fig)


def _run_context_experiment(cases: List[TestCase], modes: List[Mode]) -> List[EvalRow]:
    rows: List[EvalRow] = []
    for mode in modes:
        for case in cases:
            for condition, tokens in CONTEXT_LEVELS.items():
                transformed = _inject_context(case["raw_text"], tokens)
                rows.append(
                    _evaluate_single(
                        mode=mode,
                        case=case,
                        experiment="context_sensitivity",
                        condition=condition,
                        transformed_text=transformed,
                        context_tokens=tokens,
                    )
                )
    return rows


def _run_regression_experiment(cases: List[TestCase], modes: List[Mode]) -> List[EvalRow]:
    rows: List[EvalRow] = []
    for mode in modes:
        for case in cases:
            for regression_type in REGRESSION_TYPES:
                transformed = _apply_regression(case["raw_text"], regression_type)
                rows.append(
                    _evaluate_single(
                        mode=mode,
                        case=case,
                        experiment="regression_impact",
                        condition=regression_type,
                        transformed_text=transformed,
                        context_tokens=0,
                    )
                )
    return rows


def _print_highlights(summary: pd.DataFrame) -> None:
    print("\nDeep Evaluation Summary")
    print("=" * 72)
    if summary.empty:
        print("No summary data.")
        return

    clean = summary[(summary["experiment"] == "regression_impact") & (summary["condition"] == "clean")]
    for row in clean.itertuples():
        print(
            f"- {row.mode:8s} clean accuracy={row.avg_score_pct:5.1f}% "
            f"latency={row.avg_latency_ms:7.1f}ms "
            f"precision/recall/f1={row.priority_precision:5.1f}/{row.priority_recall:5.1f}/{row.priority_f1:5.1f}"
        )

    context = summary[summary["experiment"] == "context_sensitivity"]
    for mode in sorted(context["mode"].unique()):
        mdf = context[context["mode"] == mode].set_index("condition")
        if {"none", "large"} <= set(mdf.index):
            delta = float(mdf.loc["large", "avg_score_pct"] - mdf.loc["none", "avg_score_pct"])
            print(f"- {mode:8s} context resilience (large - none): {delta:+.1f}%")

    print("=" * 72)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run deep parser evaluation.")
    parser.add_argument(
        "--output-dir",
        default="assets/artifacts",
        help="Directory for CSV and PNG artifacts.",
    )
    parser.add_argument(
        "--modes",
        choices=["baseline", "fewshot", "both"],
        default="both",
        help="Which parser mode(s) to evaluate.",
    )
    parser.add_argument(
        "--max-cases",
        type=int,
        default=0,
        help="Optional cap on number of test cases (0 = all).",
    )
    args = parser.parse_args()

    cases = TEST_CASES[: args.max_cases] if args.max_cases and args.max_cases > 0 else TEST_CASES
    if not cases:
        print("No cases to evaluate.")
        sys.exit(1)

    modes: List[Mode]
    if args.modes == "both":
        modes = ["baseline", "fewshot"]
    else:
        modes = [args.modes]  # type: ignore[assignment]

    print(f"Running deep evaluation on {len(cases)} case(s), modes={modes}...")

    all_rows = []
    all_rows.extend(_run_context_experiment(cases, modes))
    all_rows.extend(_run_regression_experiment(cases, modes))

    df = pd.DataFrame([r.as_dict() for r in all_rows])
    summary = _build_summary(df)

    out_dir = os.path.abspath(args.output_dir)
    os.makedirs(out_dir, exist_ok=True)
    results_csv = os.path.join(out_dir, "deep_eval_results.csv")
    summary_csv = os.path.join(out_dir, "deep_eval_summary.csv")
    df.to_csv(results_csv, index=False)
    summary.to_csv(summary_csv, index=False)

    _save_accuracy_by_context(summary, out_dir)
    _save_latency_by_context(summary, out_dir)
    _save_precision_recall_f1(summary, out_dir)
    _save_regression_impact(summary, out_dir)
    _save_latency_accuracy_scatter(df, out_dir)

    _print_highlights(summary)
    print("\nGenerated artifacts:")
    print(f"- {results_csv}")
    print(f"- {summary_csv}")
    for name in [
        "deep_accuracy_by_context.png",
        "deep_latency_by_context.png",
        "deep_precision_recall_f1.png",
        "deep_regression_impact.png",
        "deep_latency_vs_accuracy.png",
    ]:
        print(f"- {os.path.join(out_dir, name)}")


if __name__ == "__main__":
    main()
