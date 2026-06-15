# 07 Roadmap

## MVP roadmap

### Milestone 1: Working graph QA baseline

- Load MetaQA triples.
- Load MetaQA questions.
- Build NetworkX graph.
- Implement k-hop BFS retrieval.
- Answer simple 1-hop questions.

Exit condition:

```text
At least 20 sample questions answered with evidence triples.
```

### Milestone 2: Subgraph registry

- Create relation-slice subgraphs.
- Create entity ego subgraphs.
- Create Louvain communities.
- Add boundary expansion.
- Store subgraph metadata.

Exit condition:

```text
Every subgraph has ID, edge set, node set, type, metadata, hash.
```

### Milestone 3: Gold label builder

- Extract gold paths for MetaQA.
- Compute subgraph coverage.
- Create router training records.

Exit condition:

```text
At least 80% of training questions mapped to a positive subgraph.
```

### Milestone 4: Classifier router

- Generate question embeddings.
- Train MLP classifier.
- Evaluate top-k accuracy.

Exit condition:

```text
Top-3 routing accuracy is meaningfully better than random and seed-only baseline.
```

### Milestone 5: Graph encoder + embedding router

- Train R-GCN GAE.
- Pool subgraph embeddings.
- Train embedding projector.
- Compare with classifier.

Exit condition:

```text
Embedding router works, even if classifier remains the main production path.
```

### Milestone 6: Product mode

- Add FastAPI.
- Add Neo4j adapter.
- Add Qdrant adapter.
- Add Docker Compose.
- Add metrics/logging.

Exit condition:

```text
A user can run docker compose and query the system through HTTP.
```

## Research roadmap

### Experiment A: Subgraph granularity

Compare:

- large Louvain communities
- relation slices
- entity ego graphs
- hybrid fine-grained registry

Hypothesis:

```text
Hybrid fine-grained registry improves answer coverage with fewer retrieved edges.
```

### Experiment B: Boundary expansion

Compare:

- no expansion
- 1-hop expansion
- 2-hop expansion

Hypothesis:

```text
1-hop boundary expansion improves gold path coverage without too much noise.
```

### Experiment C: Router objective

Compare:

- classifier
- embedding projector
- hybrid

Hypothesis:

```text
Classifier is more stable. Hybrid improves recall@k.
```

### Experiment D: Hard negatives

Compare training with and without hard negatives.

Hypothesis:

```text
Hard negatives improve fine-grained relation/entity discrimination.
```

## Final report structure

1. Introduction
2. Problem statement
3. Existing GraphRAG limitations
4. Proposed latent subgraph router
5. Architecture
6. Dataset and preprocessing
7. Subgraph construction
8. Graph encoder
9. Router model
10. Retrieval and answer generation
11. Experiments
12. Results
13. Ablation studies
14. Limitations
15. Conclusion
16. Future work

## Strong claims you can safely make

You can safely claim:

- The system reduces traversal space by routing to compact subgraphs.
- Supervised router training is possible when KGQA datasets provide reasoning supervision.
- Latent graph representations help compare natural-language questions with structured graph regions.
- Fine-grained subgraph registry improves controllability and debuggability.

Avoid overclaiming:

- Do not claim it beats all GraphRAG systems unless measured.
- Do not claim graph reconstruction is exact.
- Do not claim enterprise-ready without security/load testing.
- Do not claim it removes the need for entity linking entirely.

## Future upgrades

- Query-aware dynamic subgraph pooling.
- Reinforcement learning router based on answer correctness.
- GNN-based entity linker.
- Cross-dataset router generalization.
- Multi-modal graph nodes.
- Incremental graph updates without full retraining.
- Human feedback loop for bad routes.
