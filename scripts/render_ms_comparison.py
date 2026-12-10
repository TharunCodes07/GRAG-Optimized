"""Render a clean comparison table from comparison_metrics.json.

Reads the scorer output (5 approaches x overall + per-hop rows) and prints a
markdown table: speed (retrieval p50/p95), delivered context, and retrieval
accuracy diagnostics. Pure read/stdlib - no model or API.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METRICS = ROOT / 'artifacts/cache/microsoft_graphrag/comparison_metrics.json'

LABELS = {
    'microsoft_standard': 'MS-GraphRAG standard (Local Search, semantic only)',
    'microsoft_anchor': 'MS-GraphRAG anchored (Local Search + bracketed entity)',
    'capsule_reference': 'Capsule reference (prior study config)',
    'capsule_label_propagation': 'Capsule label-propagation',
    'capsule_radius3_boundary30': 'Capsule radius3 + boundary 0.30 (production rec.)',
}
ORDER = ['microsoft_standard', 'microsoft_anchor',
         'capsule_reference', 'capsule_label_propagation', 'capsule_radius3_boundary30']


def main():
    data = json.loads(METRICS.read_text(encoding='utf8'))
    rows = {(r['approach'], r['hop']): r for r in data['summary']}
    print(f"# MS-GraphRAG vs capsule approaches - 300 frozen test questions\n")
    print(f"Scope: {data['metrics_scope']}\n")
    print("## Overall (all hops)")
    print("| System | Retrieval p50 / p95 (ms) | Context tokens (mean) | Facts delivered (mean) | "
          "Answer in context (recall) | All answers in context | Reader F1 | Reader EM |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for approach in ORDER:
        r = rows.get((approach, 0))
        if r is None:
            continue
        print(f"| {LABELS[approach]} | {r['retrieval_p50_ms']:.0f} / {r['retrieval_p95_ms']:.0f} "
              f"| {r['context_tokens']:.0f} | {r['selected_facts']:.0f} "
              f"| {100*r['answer_presence_recall']:.1f}% | {100*r['all_answers_present']:.1f}% "
              f"| {100*r['reader_f1']:.1f}% | {100*r['reader_em']:.1f}% |")
    print("\n## Per-hop")
    for hop in (1, 2, 3):
        print(f"\n### {hop}-hop")
        print("| System | Retrieval p50 (ms) | Context tokens | Facts | Answer in context | Reader F1 |")
        print("|---|---:|---:|---:|---:|---:|")
        for approach in ORDER:
            r = rows.get((approach, hop))
            if r is None:
                continue
            print(f"| {LABELS[approach]} | {r['retrieval_p50_ms']:.0f} | {r['context_tokens']:.0f} "
                  f"| {r['selected_facts']:.0f} | {100*r['answer_presence_recall']:.1f}% | "
                  f"{100*r['reader_f1']:.1f}% |")


if __name__ == '__main__':
    main()
