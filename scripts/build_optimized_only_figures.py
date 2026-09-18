"""Build optimized-only MetaQA accuracy and latency figures.

The figures intentionally read only the final optimized symbolic runs. They do
not load or plot any baseline or capsule-only ablation results.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
RESULTS_ROOT = (
    ROOT
    / "reports"
    / "corrected_v6"
    / "native_final"
    / "test"
    / "betweenness_coverage"
    / "planned"
)
OUTPUT_ROOT = ROOT / "docs" / "final_project" / "optimized_only_figures"


def load_results() -> list[dict[str, float]]:
    results: list[dict[str, float]] = []
    for hop in (1, 2, 3):
        source = RESULTS_ROOT / f"{hop}hop" / "summary_metrics.json"
        payload = json.loads(source.read_text(encoding="utf-8"))
        metrics = payload["systems"]["planned"]
        results.append(
            {
                "hop": float(hop),
                "queries": float(metrics["queries"]),
                "exact_match": 100.0 * float(metrics["answer_set_exact_match"]),
                "set_f1": 100.0 * float(metrics["answer_set_f1"]),
                "mean_ms": 1000.0 * float(metrics["latency_seconds"]),
                "p50_ms": 1000.0 * float(metrics["latency_p50_seconds"]),
                "p95_ms": 1000.0 * float(metrics["latency_p95_seconds"]),
            }
        )
    return results


def style_axis(axis: plt.Axes) -> None:
    axis.spines[["top", "right"]].set_visible(False)
    axis.grid(axis="y", color="#DDE3EA", linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(colors="#334155")


def label_bars(axis: plt.Axes, bars, *, suffix: str) -> None:
    for bar in bars:
        value = bar.get_height()
        axis.annotate(
            f"{value:.1f}{suffix}",
            (bar.get_x() + bar.get_width() / 2, value),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=9,
            color="#0F172A",
        )


def build_accuracy(results: list[dict[str, float]]) -> None:
    labels = [f"{int(row['hop'])}-hop" for row in results]
    exact_match = [row["exact_match"] for row in results]
    set_f1 = [row["set_f1"] for row in results]
    positions = np.arange(len(labels))
    width = 0.34

    fig, axis = plt.subplots(figsize=(8.6, 4.8), constrained_layout=True)
    exact_bars = axis.bar(
        positions - width / 2,
        exact_match,
        width,
        label="Answer-set exact match",
        color="#2563EB",
    )
    f1_bars = axis.bar(
        positions + width / 2,
        set_f1,
        width,
        label="Answer-set F1",
        color="#14B8A6",
    )

    style_axis(axis)
    axis.set_title("Optimized MetaQA Accuracy", loc="left", weight="bold", fontsize=16)
    axis.set_ylabel("Score (%)")
    axis.set_xticks(positions, labels)
    axis.set_ylim(0, 108)
    axis.legend(
        frameon=False,
        ncols=2,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.11),
    )
    label_bars(axis, exact_bars, suffix="%")
    label_bars(axis, f1_bars, suffix="%")
    fig.savefig(OUTPUT_ROOT / "optimized_accuracy.png", dpi=200, facecolor="white")
    plt.close(fig)


def build_latency(results: list[dict[str, float]]) -> None:
    labels = [f"{int(row['hop'])}-hop" for row in results]
    positions = np.arange(len(labels))
    width = 0.24
    series = (
        ("Mean", "mean_ms", "#2563EB", -width),
        ("p50", "p50_ms", "#14B8A6", 0.0),
        ("p95", "p95_ms", "#F59E0B", width),
    )

    fig, axis = plt.subplots(figsize=(8.6, 4.8), constrained_layout=True)
    for name, key, color, offset in series:
        bars = axis.bar(
            positions + offset,
            [row[key] for row in results],
            width,
            label=name,
            color=color,
        )
        label_bars(axis, bars, suffix=" ms")

    style_axis(axis)
    axis.set_title("Optimized MetaQA Query Latency", loc="left", weight="bold", fontsize=16)
    axis.set_ylabel("Latency (milliseconds)")
    axis.set_xticks(positions, labels)
    axis.set_ylim(0, 12.2)
    axis.legend(frameon=False, ncols=3, loc="upper left")
    fig.savefig(OUTPUT_ROOT / "optimized_latency.png", dpi=200, facecolor="white")
    plt.close(fig)


def main() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    results = load_results()
    build_accuracy(results)
    build_latency(results)
    print(f"Wrote optimized-only figures to {OUTPUT_ROOT}")


if __name__ == "__main__":
    main()
