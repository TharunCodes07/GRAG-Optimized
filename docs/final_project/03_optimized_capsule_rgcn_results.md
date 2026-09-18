# Optimized Capsule GraphRAG — PPT-Ready Summary

## Experiment overview

- **Dataset:** MetaQA official test split.
- **System shown:** optimized Capsule GraphRAG only.
- **Evaluation:** 500 stratified questions at each difficulty level: 1-hop, 2-hop, and 3-hop.
- **Answering path:** a learned directed relation plan is executed symbolically over the capsule and portal indexes.

## Capsule generation — key points

- The knowledge graph is reorganized into small, connected subgraphs called **capsules**.
- Capsules keep related entities and relations together, making query-time graph access focused and predictable.
- **8,102 capsules** were generated from **40,124 nodes** and **134,741 edges** in **42.05 seconds**.
- Capsule membership covers **100% of graph nodes**.
- Capsules directly contain **82.90% of graph edges**.
- The remaining **23,036 edges** are retained as portal edges, producing **100% total edge availability**.
- A query selects at most **12 relevant capsules**, reducing unnecessary graph exploration.

## R-GCN training — key points

- A **2-layer, 64-dimensional Relational Graph Convolutional Network** was trained for **30 epochs**.
- Training loss improved from **0.6972** to **0.6275**.
- Validation loss improved from **0.6922** to **0.6390**.
- Link-reconstruction results were **MRR 0.2736**, **Hits@1 19.7%**, **Hits@3 27.9%**, and **Hits@10 42.6%**.
- The R-GCN learns relation-aware structural representations and is stored as an optional structural artifact.
- The QA accuracy below is produced by directed relation planning and symbolic execution; R-GCN link-reconstruction scores are not QA accuracy.

## Optimized accuracy

![Bar chart of optimized 1-hop, 2-hop, and 3-hop accuracy](optimized_only_figures/optimized_accuracy.png)

- **1-hop:** **93.4%** answer-set exact match and **97.8%** answer-set F1.
- **2-hop:** **97.2%** answer-set exact match and **99.4%** answer-set F1.
- **3-hop:** **97.0%** answer-set exact match and **99.8%** answer-set F1.
- Accuracy remains above **93% exact match** across all three hop levels.

## Optimized latency

![Bar chart of optimized 1-hop, 2-hop, and 3-hop latency](optimized_only_figures/optimized_latency.png)

- **1-hop:** **4.74 ms mean**, 4.92 ms p50, and 9.45 ms p95.
- **2-hop:** **5.36 ms mean**, 5.50 ms p50, and 9.47 ms p95.
- **3-hop:** **5.55 ms mean**, 5.33 ms p50, and 10.45 ms p95.
- Mean query latency stays below **5.6 ms**, including relation prediction and context construction.
- Offline capsule creation, embedding work, and LLM generation are not included in these query-latency measurements.

## PPT takeaway points

- **Complete graph coverage:** all nodes and edges remain available through capsules and portal edges.
- **Strong multi-hop performance:** exact-match accuracy remains stable from 1-hop through 3-hop questions.
- **Low query cost:** mean processing time increases by less than 1 ms from 1-hop to 3-hop.
- **Scalable retrieval:** only a small set of relevant capsules is selected for each query.
- **Clear model roles:** R-GCN captures graph structure, while directed planning and symbolic execution produce the reported QA results.

## Result sources

- [Optimized 1-hop, 2-hop, and 3-hop test outputs](../../reports/corrected_v6/native_final/test/betweenness_coverage/planned/)
- [Capsule-generation and R-GCN training metadata](../../artifacts/rgcn/metaqa_corrected_v6/capsule_rgcn_metadata.json)
