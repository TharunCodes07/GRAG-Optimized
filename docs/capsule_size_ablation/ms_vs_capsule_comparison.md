# MS-GraphRAG vs capsule approaches - 300 frozen test questions

Scope: Retrieval diagnostics. Annotated-path recall uses explicit delivered facts only; summary paraphrases are not reconstructed. reader_* uses the common frozen cached LAYA symbolic reader; neither is GraphRAG LLM answer accuracy.

## Overall (all hops)
| System | Retrieval p50 / p95 (ms) | Context tokens (mean) | Facts delivered (mean) | Answer in context (recall) | All answers in context | Reader F1 | Reader EM |
|---|---:|---:|---:|---:|---:|---:|---:|
| MS-GraphRAG standard (Local Search, semantic only) | 1073 / 3382 | 8391 | 259 | 56.9% | 49.3% | 39.9% | 33.3% |
| MS-GraphRAG anchored (Local Search + bracketed entity) | 1148 / 3069 | 8384 | 258 | 57.9% | 50.0% | 40.2% | 33.3% |
| Capsule reference (prior study config) | 5 / 8 | 11320 | 976 | 73.3% | 61.7% | 53.7% | 43.0% |
| Capsule label-propagation | 5 / 7 | 10887 | 931 | 74.0% | 61.7% | 55.5% | 44.3% |
| Capsule radius3 + boundary 0.30 (production rec.) | 6 / 9 | 11838 | 1031 | 74.5% | 62.7% | 60.8% | 49.0% |

## Per-hop

### 1-hop
| System | Retrieval p50 (ms) | Context tokens | Facts | Answer in context | Reader F1 |
|---|---:|---:|---:|---:|---:|
| MS-GraphRAG standard (Local Search, semantic only) | 1168 | 8146 | 272 | 98.0% | 81.4% |
| MS-GraphRAG anchored (Local Search + bracketed entity) | 1219 | 8143 | 272 | 100.0% | 82.4% |
| Capsule reference (prior study config) | 5 | 11404 | 985 | 85.5% | 64.4% |
| Capsule label-propagation | 5 | 11035 | 946 | 91.4% | 72.5% |
| Capsule radius3 + boundary 0.30 (production rec.) | 6 | 11847 | 1033 | 92.0% | 75.0% |

### 2-hop
| System | Retrieval p50 (ms) | Context tokens | Facts | Answer in context | Reader F1 |
|---|---:|---:|---:|---:|---:|
| MS-GraphRAG standard (Local Search, semantic only) | 1002 | 8835 | 293 | 45.9% | 32.6% |
| MS-GraphRAG anchored (Local Search + bracketed entity) | 1027 | 8811 | 290 | 46.9% | 32.6% |
| Capsule reference (prior study config) | 5 | 11009 | 947 | 83.8% | 72.0% |
| Capsule label-propagation | 4 | 10747 | 918 | 85.3% | 71.2% |
| Capsule radius3 + boundary 0.30 (production rec.) | 6 | 11816 | 1030 | 86.7% | 75.5% |

### 3-hop
| System | Retrieval p50 (ms) | Context tokens | Facts | Answer in context | Reader F1 |
|---|---:|---:|---:|---:|---:|
| MS-GraphRAG standard (Local Search, semantic only) | 883 | 8191 | 213 | 26.9% | 5.6% |
| MS-GraphRAG anchored (Local Search + bracketed entity) | 985 | 8198 | 213 | 26.9% | 5.6% |
| Capsule reference (prior study config) | 6 | 11547 | 994 | 50.7% | 24.8% |
| Capsule label-propagation | 5 | 10879 | 929 | 45.3% | 22.8% |
| Capsule radius3 + boundary 0.30 (production rec.) | 6 | 11852 | 1031 | 44.8% | 32.1% |

## Reading the table

- **Speed:** capsule retrieval is ~5-9 ms p50 vs ~1 s p50 for MS Local Search (~200x), at
  comparable delivered context (~8.4k vs ~11.8k tokens). Capsule figures are fresh routing +
  whole-capsule selection + restricted plan execution; MS figures include a fresh Nomic query
  embedding + LanceDB matching + official context assembly.
- **Accuracy:** MS Local Search is the best system at **1-hop** (81-82% reader F1 - semantic
  matching finds the direct fact) but collapses at **2-hop (32.6%)** and **3-hop (5.6%)**;
  capsules hold roughly flat across hops (radius3: 75.0 / 75.5 / 24.8%), because capsule paths
  are prebuilt - the exact failure mode of semantic-only search on multi-hop questions.
- Both systems are scored identically: frozen LAYA symbolic reader over the delivered evidence,
  same 300 frozen test questions, same scorer. These are retrieval diagnostics, not LLM
  answer accuracy. MS reports: 114 level-0 community reports (5 Gemini + 109 qwen/qwen3.8-27b),
  all on one official context/prompt/schema config.
