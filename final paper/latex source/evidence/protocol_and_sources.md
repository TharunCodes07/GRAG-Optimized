# Evidence notes

This manuscript reports existing frozen experiments. Authoring the paper did
not retrain the planner, alter capsule payloads, or run another selection round.
F1 is macro answer-set F1, not the fraction of questions answered completely.

## Result panels

| Panel | Size | Purpose |
|---|---:|---|
| Development, Round I | 100 questions per hop | C → P → B: complete-witness packing, then bounded frontier acquisition |
| Development, Round II | Same 300 questions | B → D → H: diversified postings, then offline inventory repair |
| Historical regression | 100 questions per hop | Fixed-depth Microsoft comparison and selected capsule configurations |
| Separate confirmation | 500 three-hop questions | B/H comparison on deterministic identities disjoint from documented history |

The development stages are nested ablations, not a full factorial experiment.
Historical regression questions had appeared in earlier project work. The
confirmation inventory cannot rule out unavailable or unlogged historical use.
The two evaluation panels must not be pooled or described as a full MetaQA test.

All main table values are generated from frozen JSON. The result ledger includes
compact numeric summaries, source hashes, the selection fingerprints, the run
manifest, and the saved independent cohort/proof audit summaries. F1 and EM in
the ledger are fractions; manuscript tables express percentages.

Query-stage timing includes retrieval and one shared evidence-restricted reader
call. It excludes planner inference, loading, offline preparation, scoring, audit
hashing, and final answer generation. The Microsoft rows are indexed BFS-depth
extensions of GraphRAG 3.3.0 local-context construction using a shared reader;
they are not Microsoft's native generated-answer scores. Capsules additionally
use predicted relation plans during acquisition. The comparison does not isolate
that information advantage from the capsule architecture.

The paper does not claim lower energy/FLOPs, a graph-size-independent end-to-end
bound, compression of the underlying graph, or general dominance of GraphRAG.
The measured benefit is bounded evidence acquisition and a favorable observed
accuracy/query-stage-latency tradeoff, at additional offline and memory cost.

## Reference verification

Primary bibliographic/documentation sources checked on 17 December 2026:

1. Lewis et al., NeurIPS 2020: https://papers.nips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html
2. Edge et al., GraphRAG, arXiv 2404.16130 (2024, revised February 2025): https://arxiv.org/abs/2404.16130
3. Microsoft local-search documentation: https://microsoft.github.io/graphrag/query/local_search/
4. Zhang et al., Variational Reasoning, AAAI 2018: https://arxiv.org/abs/1709.04071
5. Official MetaQA repository: https://github.com/yuyuz/MetaQA
6. Microsoft custom-graph documentation: https://microsoft.github.io/graphrag/index/byog/
7. Cai et al., SimGRAG, Findings of ACL 2025, pp. 3139–3158: https://aclanthology.org/2025.findings-acl.163/
8. He et al., G-Retriever, NeurIPS 2024: https://proceedings.neurips.cc/paper_files/paper/2024/hash/efaf1c9726648c8ba363a5c927440529-Abstract.html
9. Nemhauser, Wolsey, and Fisher, Mathematical Programming 14 (1978), pp. 265–294: https://doi.org/10.1007/BF01588971
10. Warner et al., ModernBERT, arXiv 2412.13663 (2024): https://arxiv.org/abs/2412.13663

## Submission preparation

Replace five author names and the affiliation/contact placeholders. Apply the
selected venue's current page limit, author anonymity, disclosure, and PDF-check
requirements. The manuscript uses the standard IEEEtran conference layout with
eight US-letter pages including references; it has no venue-specific copyright
notice or acceptance metadata.
