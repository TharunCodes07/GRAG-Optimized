# 05 Training and Evaluation

## Training records

A router training record should contain:

```json
{
  "question_id": "q_001",
  "question": "Who directed Titanic?",
  "question_embedding": [0.12, -0.33],
  "positive_subgraph_ids": ["sg_17", "sg_22"],
  "hard_negative_subgraph_ids": ["sg_19", "sg_41"],
  "gold_triples": [["Titanic", "directed_by", "James Cameron"]],
  "answer": ["James Cameron"],
  "split": "train"
}
```

## Gold path coverage

For every question, measure whether retrieved subgraphs contain the gold path.

```text
coverage@k = gold_path_edges_inside_top_k_subgraphs / total_gold_path_edges
```

This is more important than just subgraph classification accuracy, because multiple subgraphs may be valid.

## Graph encoder training

Recommended initial model:

```text
R-GCN encoder + DistMult decoder
```

Training data:

```text
positive triples: existing KG triples
negative triples: corrupted subject/object triples
```

Loss:

```text
binary cross entropy / margin ranking loss
```

Output:

```text
entity embeddings
```

Subgraph embedding:

```text
subgraph_vector = concat(
    mean_pool(entity_embeddings),
    max_pool(entity_embeddings),
    relation_histogram_projection,
    structural_feature_projection
)
```

Structural features:

```text
node_count
edge_count
relation_count
average_degree
community_id embedding
boundary_hops
```

## Router training

### Classifier router

Input:

```text
question_embedding
```

Output:

```text
probability over subgraph IDs
```

Loss:

```text
cross entropy
```

Good for MVP.

### Embedding projector router

Input:

```text
question_embedding
```

Output:

```text
predicted graph-space vector
```

Search:

```text
nearest subgraph embeddings by cosine similarity
```

Loss options:

```text
cosine embedding loss
triplet loss
InfoNCE contrastive loss
```

Good for research claim.

### Hybrid router

Use both.

```mermaid
flowchart LR
    Q[Question Embedding] --> C[Classifier Head]
    Q --> P[Projection Head]
    P --> ANN[ANN Search over Subgraph Embeddings]
    C --> F[Score Fusion]
    ANN --> F
    EH[Entity Hint Score] --> F
    RH[Relation Hint Score] --> F
    F --> TOP[Top-k Subgraphs]
```

## Negative sampling

Use three kinds of negatives:

1. Random subgraphs.
2. Same entity but wrong relation.
3. Same relation but wrong entity.

Hard negatives make the router fine-grained.

Example:

```text
Question: Who directed Titanic?
Positive: Titanic-director subgraph
Hard negative 1: Titanic-actor subgraph
Hard negative 2: Avatar-director subgraph
```

## Evaluation metrics

### Routing metrics

| Metric | Meaning |
|---|---|
| Top-1 accuracy | Correct subgraph is first |
| Top-3 accuracy | Correct subgraph appears in top 3 |
| MRR | Ranking quality |
| Gold path coverage@k | Retrieved subgraphs contain required path |
| Compression ratio | full k-hop edges / retrieved edges |

### Answer metrics

| Metric | Meaning |
|---|---|
| Exact Match | exact answer match |
| F1 | partial answer overlap |
| Evidence precision | retrieved triples actually support answer |
| Evidence recall | all needed triples retrieved |
| Hallucination rate | answer not supported by triples |

### Product metrics

| Metric | Meaning |
|---|---|
| p50 latency | median response time |
| p95 latency | tail latency |
| average tokens sent to LLM | cost control |
| fallback rate | how often router fails |
| cache hit rate | graph/vector cache efficiency |

## Baselines

Compare against:

1. Full graph traversal.
2. Seed-node k-hop GraphRAG.
3. BM25 over triple text.
4. Dense vector search over triple text.
5. BM25 + dense hybrid retrieval.
6. Random subgraph retrieval.
7. Your latent router.

## Expected result shape

A good final table:

| Method | EM | F1 | Gold path coverage@3 | Avg retrieved edges | p95 latency |
|---|---:|---:|---:|---:|---:|
| Full 2-hop GraphRAG | 0.82 | 0.86 | 0.95 | 1500 | 900ms |
| Seed-node GraphRAG | 0.78 | 0.82 | 0.88 | 700 | 420ms |
| BM25 triples | 0.64 | 0.70 | 0.61 | 50 | 120ms |
| Latent Router top-3 | 0.80 | 0.85 | 0.91 | 180 | 180ms |

The exact values above are placeholders. Your experiment must report measured values.

## Ablation studies

Run these:

1. Classifier only.
2. Embedding projector only.
3. Hybrid router.
4. Louvain only.
5. Louvain + boundary expansion.
6. Relation slice + ego subgraphs.
7. With hard negatives.
8. Without hard negatives.
9. With relation histogram features.
10. Without relation histogram features.

## Failure analysis checklist

For failed questions, log:

- Was topic entity detected?
- Was gold path found during preprocessing?
- Did the correct subgraph exist?
- Was the correct subgraph in top-k?
- Did local traversal miss the answer?
- Did the answer generator ignore evidence?
- Was the subgraph too large/noisy?
- Was the subgraph too small/missing boundary nodes?

## Model publishing criteria

Promote a model to production only if:

```text
routing_top3_accuracy >= previous_model
AND gold_path_coverage@3 >= previous_model
AND p95_latency <= latency_budget
AND hallucination_rate <= threshold
```
