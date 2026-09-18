"""Render traceable research figures and the final results Markdown from saved runs."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/final_project"
FIG = OUT / "figures"
BASE = ROOT / "reports/corrected_v6"
SOURCES: dict[str, dict] = {}
DATA: dict = {}
BLUE, ORANGE, GREEN = "#245b92", "#c56b27", "#287a60"


def remember(path: Path) -> None:
    SOURCES[path.relative_to(ROOT).as_posix()] = {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }


def read_json(path: Path):
    remember(path)
    return json.loads(path.read_text(encoding="utf8"))


def report(relative: str, system: str | None = None) -> dict:
    folder = BASE / relative
    summaries = read_json(folder / "summary_metrics.json")["systems"]
    read_json(folder / "run_config.json")
    for name in ("retrieval_records.jsonl", "query_metrics.csv"):
        remember(folder / name)
    key = system or next(iter(summaries))
    summary = summaries[key]
    with (folder / "query_metrics.csv").open(encoding="utf8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["system"] == key]
    assert len(rows) == summary["queries"], folder
    # Cross-check headline plot values against the per-question records.
    for metric in (
        "exact_match",
        "answer_set_f1",
        "supporting_evidence_recall",
        "latency_seconds",
    ):
        values = [float(r[metric]) for r in rows if r.get(metric) not in (None, "")]
        if metric in summary and values:
            assert abs(float(np.mean(values)) - summary[metric]) < 1e-8, (
                folder,
                metric,
            )
    DATA[f"{relative}:{key}"] = summary
    return summary


def style(ax, ylabel="", percent=False):
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dfe5ea", linewidth=0.7)
    ax.set_ylabel(ylabel)
    if percent:
        ax.set_ylim(0, 110)
        ax.set_yticks([0, 25, 50, 75, 100])


def labels(ax, bars, suffix="%", digits=1):
    ax.bar_label(
        bars,
        labels=[f"{b.get_height():.{digits}f}{suffix}" for b in bars],
        padding=4,
        fontsize=9,
    )


def finish(fig, filename, footnote):
    fig.text(0.06, 0.025, footnote, fontsize=9, color="#43515d", va="bottom")
    fig.tight_layout(rect=(0, 0.10, 1, 0.87 if fig.legends else 0.96))
    for extension in ("png", "pdf"):
        fig.savefig(FIG / f"{filename}.{extension}", dpi=220, facecolor="white")
    plt.close(fig)


def table(headers, rows):
    return (
        "| "
        + " | ".join(headers)
        + " |\n|"
        + "|".join(["---"] * len(headers))
        + "|\n"
        + "\n".join("| " + " | ".join(map(str, row)) + " |" for row in rows)
    )


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "figure.titlesize": 16,
            "legend.frameon": False,
        }
    )
    planned, restricted = [], []
    for h in (1, 2, 3):
        root = "native_final/test/betweenness_coverage"
        planned.append(report(f"{root}/planned/{h}hop"))
        restricted.append(report(f"{root}/capsule_only/{h}hop"))
    x = np.arange(3)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    fig.suptitle("MetaQA: native symbolic answers and capsule attribution")
    for ax, metric, title in zip(
        axes,
        ("exact_match", "answer_set_f1"),
        ("Full answer-set exact match", "Answer-set F1"),
    ):
        a = ax.bar(
            x - 0.19,
            [100 * m[metric] for m in planned],
            0.36,
            color=BLUE,
            label="Planner + capsules + portals",
        )
        b = ax.bar(
            x + 0.19,
            [100 * m[metric] for m in restricted],
            0.36,
            color=ORANGE,
            label="Planner + selected capsules only",
        )
        labels(ax, a)
        labels(ax, b)
        ax.set_xticks(x, ["1 hop", "2 hops", "3 hops"])
        ax.set_title(title)
        style(ax, "Percent", True)
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.92),
        ncol=2,
        fontsize=10,
    )
    finish(
        fig,
        "01_native_answers",
        "500 stratified official test questions per hop; no LLM or query embedding.\nHigh 3-hop accuracy requires portal facts and supervised relation planning; this is not a capsule-only gain.",
    )

    pairs = [
        (
            "MetaQA 3-hop",
            "cardinality_final/metaqa_normal",
            "cardinality_final/metaqa_optimized",
        ),
        (
            "MultiHop-RAG",
            "generation_final/multihop_normal",
            "generation_final/multihop_optimized",
        ),
        (
            "2Wiki (small corpus)",
            "generation_final/2wiki_normal",
            "generation_final/2wiki_optimized",
        ),
    ]
    generated = [(name, report(left), report(right)) for name, left, right in pairs]
    # Verify that every compared pair used identical question IDs in identical order.
    for _, left, right in pairs:
        ids = []
        for relative in (left, right):
            records = [
                json.loads(line)
                for line in (BASE / relative / "retrieval_records.jsonl")
                .read_text(encoding="utf8")
                .splitlines()
            ]
            ids.append([r["sample_id"] for r in records])
        assert ids[0] == ids[1] and len(ids[0]) == 20
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    fig.suptitle("Generated answers: the same local LLM in each pair")
    a = ax.bar(
        x - 0.19,
        [100 * v[1]["exact_match"] for v in generated],
        0.36,
        color=ORANGE,
        label="Repository baseline",
    )
    b = ax.bar(
        x + 0.19,
        [100 * v[2]["exact_match"] for v in generated],
        0.36,
        color=BLUE,
        label="Optimized retrieval",
    )
    for bars in (a, b):
        ax.bar_label(
            bars,
            labels=[
                f"{v.get_height():.0f}% ({round(v.get_height()/5)}/20)" for v in bars
            ],
            padding=5,
            fontsize=10,
        )
    ax.axhline(70, linestyle="--", color="#666", linewidth=1)
    ax.text(2.43, 71.5, "70% target", ha="right", fontsize=9)
    ax.set_xticks(x, [v[0] for v in generated])
    style(ax, "Exact match (%)", True)
    ax.legend(loc="upper left", fontsize=10)
    finish(
        fig,
        "02_generated_answers",
        "20 questions per dataset; exploratory smoke tests, not full benchmark results. Qwen3:4b-instruct, temperature 0.\nBoth systems use the same contract within each pair: set for MetaQA, auto for documents. 2Wiki uses 180 articles.",
    )

    comparisons = [
        (
            h,
            report(f"comparison/metaqa_{h}hop_vanilla_test", "normal_grag"),
            report(f"comparison/metaqa_{h}hop_vanilla_test", "optimized_grag"),
        )
        for h in (2, 3)
    ]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.3))
    fig.suptitle("MetaQA: matched retrieval latency")
    for ax, metric, title in zip(
        axes,
        ("latency_seconds", "latency_p95_seconds"),
        ("Mean latency", "95th-percentile latency"),
    ):
        xx = np.arange(2)
        a = ax.bar(
            xx - 0.19,
            [1000 * v[1][metric] for v in comparisons],
            0.36,
            color=ORANGE,
            label="Repository baseline",
        )
        b = ax.bar(
            xx + 0.19,
            [1000 * v[2][metric] for v in comparisons],
            0.36,
            color=BLUE,
            label="Optimized retrieval",
        )
        labels(ax, a, " ms", 2)
        labels(ax, b, " ms", 2)
        ax.set_xticks(xx, ["2 hops", "3 hops"])
        ax.set_ylim(0, 280)
        ax.set_title(title)
        style(ax, "Milliseconds")
    axes[0].legend(loc="upper right", fontsize=9)
    finish(
        fig,
        "03_native_retrieval_latency",
        "200 matched test questions per hop; query embedding included, offline indexing and answer generation excluded.\nOptimized retrieval uses a supervised planner; baseline does not. This is not a Microsoft GraphRAG benchmark.",
    )

    docs = [
        (
            name,
            report(f"documents_fast/{folder}", "normal_grag"),
            report(f"documents_fast/{folder}", "optimized_grag"),
        )
        for name, folder in [
            ("MultiHop-RAG\n40 questions", "multihop_rag_test_sample"),
            ("2Wiki small corpus\n20 questions", "2wiki_validation_sample"),
        ]
    ]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))
    fig.suptitle("Document retrieval: evidence recall and latency")
    for ax, metric, scale, title in [
        (
            axes[0],
            "supporting_evidence_recall",
            100,
            "Annotated supporting-fact recall",
        ),
        (axes[1], "latency_seconds", 1000, "Mean retrieval latency"),
    ]:
        xx = np.arange(2)
        a = ax.bar(
            xx - 0.19,
            [scale * v[1][metric] for v in docs],
            0.36,
            color=ORANGE,
            label="Repository baseline",
        )
        b = ax.bar(
            xx + 0.19,
            [scale * v[2][metric] for v in docs],
            0.36,
            color=BLUE,
            label="Optimized retrieval",
        )
        suffix = "%" if scale == 100 else " ms"
        labels(ax, a, suffix, 2)
        labels(ax, b, suffix, 2)
        ax.set_xticks(xx, [v[0] for v in docs])
        ax.set_title(title)
        style(ax, "Percent" if scale == 100 else "Milliseconds", scale == 100)
        if scale == 1000:
            ax.set_ylim(0, 85)
    axes[1].legend(loc="upper right", fontsize=9)
    finish(
        fig,
        "04_document_retrieval",
        "Full 609-document MultiHop-RAG corpus; 180-article 2Wiki diagnostic corpus. No document path enumeration.\nSupport recall excludes 4 null MultiHop-RAG questions (n=36); latency includes all 40. Recall is not QA accuracy.",
    )

    ablations = {
        strategy: [
            report(f"ablation_final/dev/{strategy}/capsule_only/{h}hop")
            for h in (1, 2, 3)
        ]
        for strategy in ("degree", "betweenness_coverage")
    }
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    fig.suptitle("Anchor ablation: degree versus sampled betweenness + coverage")
    a = ax.bar(
        x - 0.19,
        [100 * m["answer_set_f1"] for m in ablations["degree"]],
        0.36,
        color=ORANGE,
        label="Degree",
    )
    b = ax.bar(
        x + 0.19,
        [100 * m["answer_set_f1"] for m in ablations["betweenness_coverage"]],
        0.36,
        color=BLUE,
        label="Betweenness + coverage",
    )
    labels(ax, a)
    labels(ax, b)
    ax.set_xticks(x, ["1 hop", "2 hops", "3 hops"])
    style(ax, "Answer-set F1 (%)", True)
    ax.legend(loc="upper right")
    finish(
        fig,
        "05_anchor_ablation",
        "200 matched development questions per hop; selected-capsule-only traversal with the same learned planner.\nAll-fact planned answers were identical across strategies. Betweenness shows no consistent advantage here.",
    )

    training = {
        name: read_json(
            ROOT / f"artifacts/rgcn/{name}_corrected_v6/capsule_rgcn_metadata.json"
        )
        for name in ("metaqa", "multihop_rag")
    }
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.3))
    fig.suptitle("Corrected R-GCN training: recorded losses over 30 epochs")
    for ax, (name, meta) in zip(axes, training.items()):
        history = meta["history"]
        assert len(history) == 30 and meta["duplicate_split_overlap"] == 0
        ax.plot(
            [r["epoch"] for r in history],
            [r["train_loss"] for r in history],
            color=BLUE,
            label="Training loss",
            linewidth=2,
        )
        ax.plot(
            [r["epoch"] for r in history],
            [r["val_loss"] for r in history],
            color=ORANGE,
            label="Validation loss",
            linewidth=2,
        )
        best_epoch = min(history, key=lambda row: row["val_loss"])["epoch"]
        ax.axvline(
            best_epoch,
            color=GREEN,
            linestyle=":",
            linewidth=1,
            label=f"Best epoch: {best_epoch}",
        )
        ax.set_title("MetaQA" if name == "metaqa" else "MultiHop-RAG")
        ax.set_xlabel("Epoch")
        style(ax, "Link-reconstruction loss")
        ax.legend(fontsize=9)
    finish(
        fig,
        "06_training_curves",
        "Facts deduplicated before splitting; validation facts excluded from message passing; known true tails filtered from negatives.\nThese are link-reconstruction losses, not QA accuracy. R-GCN is not responsible for the native symbolic fast path.",
    )

    transport = read_json(BASE / "transport_latency.json")
    values = {
        host: [
            r["outside_server_seconds"] for r in transport["rows"] if r["host"] == host
        ]
        for host in ("localhost", "127.0.0.1")
    }
    fig, axes = plt.subplots(
        1, 2, figsize=(12, 5.4), gridspec_kw={"width_ratios": [1, 1.5]}
    )
    fig.suptitle("Implementation evidence: connection overhead and test output")
    bars = axes[0].bar(
        [0, 1], [np.mean(v) for v in values.values()], color=[ORANGE, BLUE], width=0.5
    )
    labels(axes[0], bars, " s", 3)
    for i, group in enumerate(values.values()):
        axes[0].scatter([i] * len(group), group, color="#172b3a", zorder=4, s=28)
    axes[0].set_xticks([0, 1], list(values))
    axes[0].set_ylim(0, 2.6)
    style(axes[0], "Wall time minus server time (seconds)")
    axes[0].set_title("ABBA generation requests; same answer")
    verification = FIG / "verification.txt"
    remember(verification)
    raw = verification.read_text(encoding="utf8")
    assert "52 passed" in raw and "Exit code: 0" in raw
    axes[1].axis("off")
    axes[1].set_title("Actual verification output (rendered text)")
    # Preserve all characters while wrapping long pytest progress lines for legibility.
    import textwrap

    wrapped = "\n".join(
        textwrap.fill(line, 59, replace_whitespace=False) if len(line) > 59 else line
        for line in raw.splitlines()
    )
    axes[1].text(
        0.02,
        0.82,
        wrapped,
        family="DejaVu Sans Mono",
        fontsize=10,
        va="top",
        transform=axes[1].transAxes,
        bbox={
            "facecolor": "#f0f4f7",
            "edgecolor": "#d7e0e7",
            "boxstyle": "round,pad=1",
        },
    )
    finish(
        fig,
        "07_verification",
        "Connection result is specific to this Windows environment; n=2 requests per hostname. Points are individual observations.\nRight panel renders the actual saved command output, with line wrapping for readability.",
    )

    DATA["training"] = {
        k: {
            key: v[key]
            for key in (
                "history",
                "validation_metrics",
                "unique_train_triples",
                "unique_validation_triples",
                "capsule_metadata",
            )
        }
        for k, v in training.items()
    }
    DATA["transport"] = transport
    (FIG / "evidence_data.json").write_text(json.dumps(DATA, indent=2), encoding="utf8")
    remember(Path(__file__).resolve())
    manifest = {
        "purpose": "Provenance of plotted experimental evidence; SHA-256 identifies exact input bytes, not independent certification",
        "inputs": SOURCES,
    }
    manifest["outputs"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(FIG.glob("*"))
        if p.suffix in {".png", ".pdf", ".json"} and p.name != "source_manifest.json"
    }
    (FIG / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf8"
    )

    native_table = table(
        ["Hop", "Questions", "Symbolic set EM", "Set F1", "Mean / p95 query latency"],
        [
            [
                h,
                m["queries"],
                f"{m['exact_match']:.1%}",
                f"{m['answer_set_f1']:.2%}",
                f"{m['latency_seconds']*1000:.2f} / {m['latency_p95_seconds']*1000:.2f} ms",
            ]
            for h, m in enumerate(planned, 1)
        ],
    )
    generation_table = table(
        [
            "Dataset / contract",
            "Baseline EM",
            "Optimized EM",
            "Baseline / optimized F1",
        ],
        [
            [
                name + (" / set" if "MetaQA" in name else " / auto"),
                f"{left['exact_match']:.0%}",
                f"{right['exact_match']:.0%}",
                f"{left.get('answer_set_f1', left.get('token_f1')):.2%} / {right.get('answer_set_f1', right.get('token_f1')):.2%}",
            ]
            for name, left, right in generated
        ],
    )
    comparison_table = table(
        ["MetaQA hop", "Baseline mean", "Optimized mean", "Mean ratio"],
        [
            [
                h,
                f"{a['latency_seconds']*1000:.2f} ms",
                f"{b['latency_seconds']*1000:.2f} ms",
                f"{a['latency_seconds']/b['latency_seconds']:.1f}x",
            ]
            for h, a, b in comparisons
        ],
    )
    document_table = table(
        [
            "Dataset",
            "Baseline / optimized support recall",
            "Baseline / optimized mean latency",
        ],
        [
            [
                name.replace("\n", " - "),
                f"{a['supporting_evidence_recall']:.2%} / {b['supporting_evidence_recall']:.2%}",
                f"{1000*a['latency_seconds']:.2f} / {1000*b['latency_seconds']:.2f} ms",
            ]
            for name, a, b in docs
        ],
    )
    training_table = table(
        [
            "Corpus",
            "Train / validation unique facts",
            "Duplicate split overlap",
            "Sampled-tail MRR",
            "Sampled Hits@10",
        ],
        [
            [
                name,
                f"{m['unique_train_triples']:,} / {m['unique_validation_triples']:,}",
                0,
                f"{m['validation_metrics']['sampled_tail_mrr']:.4f}",
                f"{m['validation_metrics']['sampled_tail_hits_at_10']:.1%}",
            ]
            for name, m in training.items()
        ],
    )
    text = f"""# Experimental results and supporting evidence

**Snapshot:** corrected schema-6 implementation and final answer-cardinality contracts, 14 September 2026. **Platform:** local Windows system with an RTX 4050 Laptop GPU (6 GB), Python 3.12, and CPU-based native symbolic retrieval.

The figures below are generated from saved experiment outputs. They are **empirical evidence**, not mathematical proof of general accuracy, optimality or superiority. Every chart has a PNG and a vector PDF, and every source file is identified by SHA-256 in the [source manifest](figures/source_manifest.json). [Plotted data](figures/evidence_data.json) and [actual test output](figures/verification.txt) are included alongside the figures.

## 1. What was evaluated

| Experiment | Data and protocol | What it establishes |
|---|---|---|
| Native MetaQA QA | 500 stratified official test questions per hop; 1,500 total | Answer-set quality of the learned planner plus symbolic execution |
| Capsule-only test ablation | Same questions and planner; selected capsule edges only | Dependence on facts outside selected capsules |
| Matched MetaQA retrieval | 200 identical questions per hop for 2 and 3 hops; same full KB and 12,000-character ceiling | Repository baseline versus complete optimized system query costs |
| Anchor ablation | 200 matched development questions per hop | Degree versus sampled betweenness + coverage |
| MultiHop-RAG retrieval | 40 sampled held-out-partition questions; all 609 documents | Shared document-pipeline diagnostic |
| 2Wiki retrieval | 20 validation questions; 180 deduplicated articles from 20 context rows | Small-corpus diagnostic, not full-corpus performance |
| LLM answer checks | Same 20 questions within each pair; each system's respective saved contexts | Generated-answer accuracy with the same local Qwen model |

MultiHop-RAG has one physical local question split, so questions use a deterministic normalized-question hash partition (80/10/10). The document runs are exploratory: configuration and prompt decisions were inspected on these small samples. They are not untouched final evaluations for model selection. MetaQA templates make its relation-planning problem much narrower than arbitrary document QA.

## 2. Native answer accuracy and capsule attribution

![Native answer-set exact match and F1, with capsule-only ablation](figures/01_native_answers.png)

**Figure 1.** Exact match requires the complete normalized answer set; F1 measures set precision/recall. Both branches use the learned relation planner. The blue branch can access facts retained in portal indexes; the orange branch is restricted to selected capsules. [Vector PDF](figures/01_native_answers.pdf).

{native_table}

The native branch calls neither an LLM nor a query embedding model. Its timing includes query processing, routing, planning, traversal, context building and answer serialization; indexing is excluded. Background index preparation was active during this large native run, so timings can include hardware contention.

The 70% target is exceeded **on this sampled native-KB symbolic task**. The three-hop capsule-only result is much lower, so the gain cannot be attributed to capsule construction or R-GCN alone. Complete fact retention through portals also means the authoritative graph has not been compressed away.

**Raw evidence:** [native test runs](../../reports/corrected_v6/native_final/test/betweenness_coverage/). The planner trained on 30,000 training questions and used 3,000 development questions; runtime receives question text, not gold question types.

## 3. Generated answers across all three datasets

![Paired generated-answer exact match on three datasets](figures/02_generated_answers.png)

**Figure 2.** The same Qwen3:4b-instruct model, temperature 0, 512-token output budget and 8192-token context window are used within each pair. Labels show both percentages and correct-question counts. There are only 20 questions per dataset; a five-percentage-point difference is one question. [Vector PDF](figures/02_generated_answers.pdf).

{generation_table}

MetaQA F1 is **answer-set F1**; document F1 is **normalized token F1**. These metrics are not interchangeable. The two systems share the same answer contract within each dataset: complete sets for MetaQA, automatic whole-question answering for documents. The contract is configured explicitly and is available to any dataset.

The final set contract restored MetaQA LLM exact match from 65% in the automatic-cardinality diagnostic to 75%. The document prompt is unchanged. General document accuracy remains below 70%: 55% on MultiHop-RAG and 30% on the small 2Wiki sample. The baseline also outperforms optimized retrieval on this 2Wiki answer test despite lower supporting-fact recall.

**Raw evidence:** [MetaQA final contract](../../reports/corrected_v6/cardinality_final/), [document generation](../../reports/corrected_v6/generation_final/). Paired question IDs were checked for exact agreement. These are local evaluator scores, not official benchmark submissions. No confidence interval or significance claim is made from these small exploratory samples.

## 4. Matched native retrieval latency

![Mean and p95 retrieval latency on matched MetaQA questions](figures/03_native_retrieval_latency.png)

**Figure 3.** Offline indexing and generation are excluded; uncached question-embedding inference is included for the baseline. A generic embedding warmup is recorded separately. Both systems use the same questions and context ceiling. [Vector PDF](figures/03_native_retrieval_latency.pdf).

{comparison_table}

This is a **system-level comparison against this repository's dense-plus-graph baseline**, not Microsoft GraphRAG and not a controlled experiment differing only in capsule construction. The optimized system has task-supervised relation planning and skips native query embeddings; the baseline does not. Those differences explain much of the speed gain. The ratios are retrieval-only and must not be advertised as end-to-end LLM speedups.

**Raw evidence:** [matched comparisons](../../reports/corrected_v6/comparison/).

## 5. Document retrieval: quality and latency trade-off

![Document supporting-fact recall and retrieval latency](figures/04_document_retrieval.png)

**Figure 4.** Supporting-fact recall measures annotated facts inside rendered evidence units. A source title alone does not establish that a fact was retrieved. The fast document default skips co-occurrence path enumeration and retains semantic capsule routing plus dense/capsule source fusion. [Vector PDF](figures/04_document_retrieval.pdf).

{document_table}

MultiHop-RAG support recall has 36 eligible questions because four null questions have no supporting facts; latency uses all 40. All 20 2Wiki questions contribute to both metrics. Full documents contain all 100 annotated MultiHop-RAG facts and all 48 2Wiki supporting sentences in these samples, so missing corpus files do not explain the shortfall. Strict matching can nevertheless miss a fact split across rendered chunk boundaries.

MultiHop-RAG shows **no speed or supporting-recall advantage** here. The 2Wiki diagnostic improves support recall at roughly similar typical latency, but this does not translate into better LLM answers. Its small corpus makes extrapolation to full-corpus 2Wiki inappropriate. The MetaQA speedup does not generalize to these document measurements.

**Raw evidence:** [document runs](../../reports/corrected_v6/documents_fast/), [full-corpus fact-availability check](../../reports/corrected_v6/document_fact_coverage.json). The earlier path-enabled runs remain under `reports/corrected_v6/documents/` and are not substituted for the final configuration.

## 6. Does betweenness outperform degree?

![Degree versus betweenness and coverage anchor ablation](figures/05_anchor_ablation.png)

**Figure 5.** The same 200 development questions per hop, planner, graph and capsule budgets are compared with selected-capsule-only traversal. All-fact planned answers were identical between anchor strategies. [Vector PDF](figures/05_anchor_ablation.pdf).

Betweenness did not provide a consistent advantage. It should be presented as an evaluated construction option, not an established improvement over degree. The ablation changes the strategy-dependent centrality inputs used by construction, not merely the name of the first anchor. Offline wall times overlapped different background loads and are not a controlled centrality-cost comparison.

**Raw evidence:** [final development ablations](../../reports/corrected_v6/ablation_final/dev/). The earlier failed `native/dev/degree` run is superseded and is excluded from these figures.

## 7. Training evidence

![Recorded training and validation loss curves for two R-GCN models](figures/06_training_curves.png)

**Figure 6.** Both corrected R-GCN models trained for 30 epochs, using 64-dimensional embeddings and two layers. Optimizer: AdamW, learning rate 0.002, weight decay 0.0001. The checkpoint is selected by validation loss. [Vector PDF](figures/06_training_curves.pdf).

{training_table}

Facts are deduplicated before splitting. Validation facts are absent from message passing. Known true tails are filtered from negative candidates. Ranking uses 1,000 validation examples with up to 99 unique filtered negative tails each; these are **sampled-tail**, not full-ranking, metrics.

R-GCN losses and ranking scores are not answer accuracy. DistMult remains a symmetric reconstruction decoder, and incremental QA benefit from these R-GCN artifacts has not been demonstrated. The native fast path uses the separate lightweight relation planner. Document and training chunk/capsule configurations can differ; incompatible artifacts are not silently substituted into a runtime index.

**Raw evidence:** [MetaQA training metadata](../../artifacts/rgcn/metaqa_corrected_v6/capsule_rgcn_metadata.json), [MultiHop-RAG training metadata](../../artifacts/rgcn/multihop_rag_corrected_v6/capsule_rgcn_metadata.json).

## 8. Connection overhead and verification

![Measured local connection overhead and actual passing test output](figures/07_verification.png)

**Figure 7.** Left: four generation requests in ABBA hostname order, with identical answers. Subtracting server-reported processing time isolates time outside the model server. Right: actual captured command output rendered as text with line wrapping. [Vector PDF](figures/07_verification.pdf).

Using IPv4 loopback removed approximately 2.06 seconds of connection overhead per request on this Windows machine: mean outside-server time fell from 2.071 seconds with `localhost` to 0.012 seconds with `127.0.0.1`. This is a transport fix, not faster model computation. Two observations per hostname do not establish a universal platform-wide performance result.

The final MetaQA set-contract rerun used the corrected URL: optimized generation-only mean 1.58 seconds, median 1.20 seconds and p95 4.74 seconds. The baseline's first request took 47.83 seconds including a cold model load; comparing its mean with the warm optimized mean would be misleading. The large native CPU benchmark measures a different execution path.

All **52 tests pass**. Recorded verification covers the corrected implementation, including dataset-general retrieval and explicit answer-cardinality configuration. A passing suite is evidence for the tested cases, not proof that every possible graph or query is correct.

**Raw evidence:** [transport measurements](../../reports/corrected_v6/transport_latency.json), [verification output](figures/verification.txt).

## 9. Reproduce and reuse the figures

Run from the repository root:

```powershell
python scripts/build_final_project_evidence.py
```

The script reads saved summaries, cross-checks headline values against per-question CSV records, verifies paired generation IDs, plots the figures and writes this Markdown file. It does not retrain or regenerate answers. The existing `figures/verification.txt` is a captured successful `python -m pytest -q` run. See [Run.md](../../Run.md) to reproduce the actual experiments.

Each image is provided as **220-DPI PNG** for Markdown and **vector PDF** for a thesis or presentation. Keep the `figures` directory next to this Markdown file when sharing it. The bundled `evidence_data.json` preserves plotted summary values; `source_manifest.json` records exact source hashes. Original raw records are linked within the repository and are needed for full independent reanalysis. A hash establishes file identity, not independent verification of the experiment.

## 10. Defensible conclusion

The project implements a shared capsule pipeline with connected, budgeted subgraphs and retained portal facts, without Leiden or PageRank. On sampled native MetaQA, supervised relation planning plus symbolic execution achieves high answer-set accuracy and much lower retrieval latency than the repository baseline. Those results do not establish a capsule-only gain, a benefit from R-GCN, or a universally superior centrality strategy.

General document QA remains the main unresolved research problem: the current small-sample accuracy is below the desired 70%, MultiHop-RAG retrieval is slower than the baseline, and high 2Wiki support recall does not translate into reliable generated answers. Future changes should be selected on development data and measured on larger untouched evaluation samples before claiming general improvements.

See [Capsule generation algorithm](01_capsule_generation_algorithm.md) for the implementation-matched pseudocode and guarantees.
"""
    (OUT / "02_results_and_evidence.md").write_text(text, encoding="utf8")
    print(f"Wrote {OUT / '02_results_and_evidence.md'}")
    print(f"Rendered 7 PNGs and 7 PDFs; recorded {len(SOURCES)} input files.")


if __name__ == "__main__":
    main()
