> Schema-6 update: this detailed document describes the earlier architecture. The current run order and model attribution are in the repository-root `Run.md` and `README.md`. The notebooks now delegate to shared corrected CLIs; old reported metrics and projector instructions are historical.

# 10. Models and Training

There are four model roles:

1. text embedding model;
2. R-GCN structural model;
3. query projector;
4. answer LLM.

Confusing them is one of the most common viva mistakes.

## 10.1 Text embedding model

The canonical saved experiment uses `nomic-embed-text`.

It embeds:

- source chunks/fact documents;
- questions;
- capsule summaries when no trained routing space is active;
- capsule search text to create semantic projector targets.

Ollama and the bundled llama.cpp server are transports around local embedding
semantics. The cache namespace is:

```text
local:{model_name}:mean_pooling_v1
```

The repository states that the two transports were numerically verified for
the local model/pooling before sharing this namespace. A transport change
therefore does not intentionally force corpus re-embedding.

## 10.2 Embedding adapter branches

### Ollama

- no texts -> empty result without HTTP request;
- `batch_size=None` -> one unbatched request;
- batch size below 1 -> `ValueError`;
- each response must contain as many vectors as input texts;
- timeout -> translated `TimeoutError` with batch-size guidance;
- URL failure -> `ConnectionError`;
- old singular `embedding` response is accepted as one vector;
- neither response key -> `ValueError`.

### llama.cpp

- converts texts to strings;
- splits into request batches with minimum size 1;
- workers = min(configured positive workers, number of batches);
- one worker -> sequential;
- more -> thread pool `map`, which preserves input batch order;
- response entries sort by their `index`;
- count mismatch -> `ValueError`;
- non-object JSON -> `ValueError`.

## 10.3 Why R-GCN

A normal embedding sees text meaning. An R-GCN learns graph structure while
using separate transformations for relation types.

For relation `r`, a simplified message is:

```text
message(u -> v) = x_u W_r
```

Messages arriving at `v` are summed, divided by incoming degree, combined with
a learned self-loop projection, passed through ReLU and dropout.

## 10.4 RGCNLayer implementation

Constructor rejects `message_batch_size < 1`.

Naively indexing a `[relations, D, D]` tensor once per edge creates an
`[edges,D,D]` temporary. At MetaQA scale with `D=64`, that can exceed a 6 GB
GPU. The implementation:

1. loops over unique relation IDs;
2. finds positions of that relation;
3. processes positions in batches (default 16,384);
4. computes `[batch,D]` messages;
5. uses `index_add_` into destination rows.

Degree is `bincount(dst)`, clamped to at least 1 before division.

## 10.5 CapsuleRGCN

Components:

- trainable node embedding table;
- configurable sequence of RGCN layers (notebook uses two);
- relation diagonal embeddings for DistMult scoring.

The message graph contains forward and inverse edges. If there are `R` original
relations, inverse message relation ID is `relation + R`, so each RGCN layer has
`2R` transformation matrices.

Output node embeddings are L2-normalized.

Triple score:

```text
sum(node_left * relation_diagonal * node_right)
```

This is relation-aware DistMult.

## 10.6 Edge split and leakage control

`split_edges`:

- deterministic `random.Random(seed)` shuffle;
- validation size `max(1, int(edge_count*ratio))`;
- if validation size would consume all edges, force it to one;
- return train then validation rows.

Training must build message tensors from training edges, not validation edges.
Otherwise validation edges leak into node messages.

For a pathological one-edge input, the helper returns an empty train set and
one validation edge. Notebook code must handle that dataset choice sensibly.

## 10.7 Pooling nodes into capsule structural vectors

After R-GCN training, node embeddings belonging to a capsule are pooled into a
capsule vector and exported with exact capsule IDs/membership/search text/graph
edges in the v4 manifest.

The runtime loads the manifest named by metadata, defaulting to a legacy file
when metadata lacks it. Missing file or NumPy package -> no trained vectors.

Every loaded vector is converted to float and L2-normalized.

## 10.8 Feature structural fallback

When trained structural artifacts are absent/incompatible, each capsule gets an
8-dimensional hand-built feature vector:

```text
log1p(node count)
log1p(edge count)
density
connected component ratio
hub ratio
overlap ratio
log1p(relation type count)
log1p(source document count)
```

It is padded/truncated to configured dimension and normalized.

Query vectors are “folded”: embedding component `i` is added to output
component `i mod dimension`, then normalized. Empty query -> all zeros.

This is a usable deterministic fallback, not a trained semantic alignment.

## 10.9 Runtime artifact compatibility

`TrainedStructuralEncoder.bind_capsules` computes:

- runtime capsule fingerprint;
- fraction of runtime IDs with structural vectors;
- fraction with routing vectors when present;
- equality of structural artifact fingerprint;
- equality of projector fingerprint;
- projector object availability.

Trained space enables only when:

```text
structural vectors exist
and projector loaded
and all fingerprints match
and structural ID match rate >= 0.95
and routing ID match rate >= 0.95
```

Otherwise capsule encoding falls back. The code does not silently apply a
projector trained for a mostly different capsule set.

## 10.10 Semantic capsule target artifact

`scripts/build_capsule_semantic_artifact.py` embeds capsule search text and
writes an `.npz` target matrix keyed by capsule IDs. It also fingerprints
source manifest/model settings.

Why semantic targets? The query starts as a text embedding. Training a residual
projector toward capsule text embeddings gives both sides the same 768-D target
space. R-GCN remains separately available for structure rather than forcing
text queries directly into a 64-D structural space.

## 10.11 What query projection learns

The projector does not generate a question. It transforms a question embedding
so valid routing capsules rank higher.

MetaQA has exact bracket seeds at runtime, so exact routing often bypasses it.
It remains important for:

- unlinked/ambiguous queries;
- standalone ablation/evaluation;
- datasets without reliable bracketed entities.

## 10.12 MetaQA positive-label mining

Inputs:

- training `EvaluationSample`s;
- capsule search text;
- capsule edge memberships;
- graph edge endpoint rows;
- optional capsule node memberships.

Validation:

- `max_examples`/`max_positives` if supplied must be positive;
- `max_negatives` must be positive.

For each sample:

1. require a bracketed entity; otherwise skip `no_seed`;
2. normalize bracket value to seed ID;
3. normalize nonempty answers to answer IDs;
4. derive hop limit from sample metadata (`1`, `2`, `3`, default 3);
5. search undirected adjacency for first edges that can reach an answer within
   the hop limit;
6. if none, skip `no_path`;
7. label every capsule containing a valid first edge;
8. if an edge has no capsule and node membership is supplied, accept capsules
   containing both seed and first-neighbor endpoint;
9. if none, skip `no_capsule`.

Why first-edge capsules? The router needs a valid launch point, not necessarily
a capsule that already contains the final answer.

### Gold path search

For every first neighbor:

- neighbor is answer -> first edge valid;
- if hop limit >=2, inspect second neighbors except immediate return to seed;
- if hop limit >=3, inspect third neighbors;
- when any reaches an answer, retain the first edge.

The implementation does not keep a full visited set in this small bounded
label-mining walk. It can inspect cycles, but depth is capped at three.

## 10.13 Positive ranking and cap

Positive capsules sort by:

1. query-token overlap;
2. shorter capsule token set;
3. capsule ID.

All are valid positives before ranking. Training normally retains at most 16 to
bound tensor size. Evaluation uses no cap.

Checked-in unified metadata:

- input questions: 5,000 per hop selected in notebook;
- usable examples: 13,409;
- 1-hop: 4,674;
- 2-hop: 4,440;
- 3-hop: 4,295;
- skipped no path: 1;
- skipped no capsule: 1,590;
- mean all positives: 3.118;
- maximum all positives: 118;
- maximum retained: 16.

## 10.14 Hard-negative mining

Stopwords are removed. For query tokens present in the capsule inverted index,
sort by posting-list size and keep at most four rare/discriminative terms.
Candidate negatives are capsules containing those terms minus all positives.

Sort by:

- more query overlap;
- shorter token set;
- capsule ID.

Keep up to 20. If short, rotate the global sorted capsule list by sample number
and add nonpositive unused IDs. If no negatives remain, skip example.

These are lexical hard negatives: topically plausible, structurally wrong.

## 10.15 Generic 2Wiki/MultiHop-RAG supervision

Generic mining requires complete normalized answer/evidence phrases in capsule
search text.

Evidence extraction:

- MultiHop-RAG evidence title/source -> positive phrases;
- evidence fact -> ranking tokens;
- 2Wiki supporting titles -> positive phrases;
- 2Wiki evidence list first item -> phrase;
- remaining evidence items -> fact tokens.

Candidate positives are found by intersecting postings for every unique token in
a phrase. A capsule remains positive only if the complete normalized phrase is
actually a substring in normalized capsule text.

Missing gold phrases -> skip. No exact positive -> skip.

## 10.16 Projector architecture

Checked-in metadata:

```text
input_dim=768
hidden_dim=256 (notebook architecture)
output_dim=768
dropout=0.10
architecture=identity_residual_mlp
```

```text
base(x) = identity when dimensions match

residual(x) =
Linear(768,256)
-> LayerNorm
-> GELU
-> Dropout
-> Linear(256,768)

output = L2Normalize(base(x) + residual(x))
```

Final residual layer begins at zero in the notebook, so epoch zero behaves like
normalized raw semantic query embeddings. Training learns a correction.

## 10.17 Multi-positive contrastive objective

Let projected query be `[B,D]`, positives `[B,P,D]`, negatives `[B,N,D]`.
Normalized dot products are cosine similarities.

```text
positive_logit = positive_similarity / temperature
negative_logit = (negative_similarity + margin) / temperature

positive_mass = logsumexp(valid positive logits)
total_mass = logsumexp(valid positive and negative logits)
loss = total_mass - positive_mass
```

Checked-in settings:

- temperature 0.10;
- negative margin 0.05.

Adding margin to negative similarity makes separation harder. Padding positions
are masked with negative infinity.

## 10.18 Validation

Questions are projected and compared against every capsule target in batches.
For each example:

```text
best_positive_score = maximum score of valid positives
rank = 1 + count(all capsule scores > best_positive_score)
```

Equal ties do not count as beating the positive.

Metrics:

- any-positive MRR;
- Recall@1/5/10/20;
- mean best-positive rank;
- random-ranker expectations.

Best checkpoint is selected by validation any-positive MRR, not just loss.

Checked-in best validation MRR is approximately 0.3083. This is router ranking,
not final QA accuracy.

## 10.19 Answer LLM

`qwen3:4b-instruct` is used by the canonical CLI only when generation is
requested. Temperature is 0, output limit 160, keep-alive 30 minutes.

It receives question plus final context. It does not create capsules, train
R-GCN, or calculate retrieval metrics.

## 10.20 Artifact files

MetaQA structural directory:

```text
artifacts/rgcn/metaqa_shared_graph_train/
  capsule_rgcn.pt
  capsule_rgcn_embeddings_v4.npz
  capsule_rgcn_metadata.json
```

Unified projector directory:

```text
artifacts/rgcn/metaqa_unified_vanilla_train/
  query_projection_mlp.pt
  query_projection_metadata.json
  capsule_semantic_embeddings_nomic_embed_text.npz
```

The structural and projector directories are deliberately separate. 1/2/3-hop
evaluation shares them.

