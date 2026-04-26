#!/usr/bin/env python
"""Generate mode-comparison PNG graphs for confidence, accuracy, precision.

Input:
  assets/artifacts/all_modes_results.csv

Outputs:
  assets/artifacts/comparison_confidence.png
  assets/artifacts/comparison_accuracy.png
  assets/artifacts/comparison_precision.png
  assets/artifacts/comparison_summary.png
"""
from __future__ import annotations

import argparse
import os
import sys

import pandas as pd

try:
    import matplotlib.pyplot as plt
except ModuleNotFoundError:
    print(
        "Missing dependency: matplotlib\n"
        "Install dependencies and rerun.\n"
        "Example: python -m pip install matplotlib"
    )
    sys.exit(1)


def _bar_chart(labels: list[str], values: list[float], title: str, ylabel: str, out_path: str) -> None:
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(labels, values)
    ax.set_ylim(0, 100)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    for bar, value in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            value + 1.0,
            f"{value:.1f}%",
            ha="center",
            va="bottom",
            fontsize=10,
        )
    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate comparison PNG graphs by eval mode.")
    parser.add_argument(
        "--input-csv",
        default="assets/artifacts/all_modes_results.csv",
        help="Input CSV path from all-modes eval run.",
    )
    parser.add_argument(
        "--output-dir",
        default="assets/artifacts",
        help="Directory for PNG outputs.",
    )
    args = parser.parse_args()

    input_csv = os.path.abspath(args.input_csv)
    output_dir = os.path.abspath(args.output_dir)
    os.makedirs(output_dir, exist_ok=True)

    if not os.path.exists(input_csv):
        print(f"Input not found: {input_csv}")
        sys.exit(1)

    df = pd.read_csv(input_csv)
    if df.empty:
        print("Input CSV is empty.")
        sys.exit(1)

    # Confidence proxy: normalized total score (total/max) per case, averaged by mode.
    confidence_by_mode = (
        (df["total"] / df["max"])
        .groupby(df["mode"])
        .mean()
        .sort_index()
        .mul(100.0)
    )

    # Accuracy: mean over all binary metric checks per row.
    metric_cols = ["json_valid", "has_title", "has_time", "priority_ok", "duration_ok"]
    accuracy_by_mode = df.groupby("mode")[metric_cols].mean().mean(axis=1).sort_index().mul(100.0)

    # Precision: precision of non-null priority predictions.
    # Defined as (% of rows with priority_hint set where priority_ok == 1).
    precision_by_mode = (
        df[df["priority_hint"].notna()]
        .groupby("mode")["priority_ok"]
        .mean()
        .sort_index()
        .mul(100.0)
    )
    # Ensure every mode appears even if none predicted a priority.
    for mode in sorted(df["mode"].unique()):
        if mode not in precision_by_mode.index:
            precision_by_mode.loc[mode] = 0.0
    precision_by_mode = precision_by_mode.sort_index()

    _bar_chart(
        labels=list(confidence_by_mode.index),
        values=[float(v) for v in confidence_by_mode.values],
        title="Confidence Comparison (Score-Based)",
        ylabel="Average Confidence (%)",
        out_path=os.path.join(output_dir, "comparison_confidence.png"),
    )
    _bar_chart(
        labels=list(accuracy_by_mode.index),
        values=[float(v) for v in accuracy_by_mode.values],
        title="Accuracy Comparison",
        ylabel="Accuracy (%)",
        out_path=os.path.join(output_dir, "comparison_accuracy.png"),
    )
    _bar_chart(
        labels=list(precision_by_mode.index),
        values=[float(v) for v in precision_by_mode.values],
        title="Precision Comparison (Priority Predictions)",
        ylabel="Precision (%)",
        out_path=os.path.join(output_dir, "comparison_precision.png"),
    )

    # Combined summary figure.
    summary = pd.DataFrame(
        {
            "confidence": confidence_by_mode,
            "accuracy": accuracy_by_mode,
            "precision": precision_by_mode,
        }
    ).fillna(0.0)

    fig, ax = plt.subplots(figsize=(9, 5))
    x = list(range(len(summary.index)))
    width = 0.25
    ax.bar([i - width for i in x], summary["confidence"], width=width, label="confidence")
    ax.bar(x, summary["accuracy"], width=width, label="accuracy")
    ax.bar([i + width for i in x], summary["precision"], width=width, label="precision")
    ax.set_xticks(x)
    ax.set_xticklabels(summary.index)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Percent (%)")
    ax.set_title("Mode Comparison Summary")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "comparison_summary.png"), dpi=180)
    plt.close(fig)

    print("Generated comparison PNGs:")
    for name in (
        "comparison_confidence.png",
        "comparison_accuracy.png",
        "comparison_precision.png",
        "comparison_summary.png",
    ):
        print(f" - {os.path.join(output_dir, name)}")


if __name__ == "__main__":
    main()
