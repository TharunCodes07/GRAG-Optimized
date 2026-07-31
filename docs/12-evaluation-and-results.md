# 12. Evaluation and Results

## 12.1 Why retrieval and answer metrics are separate

A system can retrieve correct evidence but generate the wrong phrase. It can
also guess the correct phrase without retrieving proper support. The evaluation
layer stores a common `RetrievalRecord` for both systems and calculates:

- evidence recall/ranking;
- answer presence in evidence/context;
- generated exact match/F1;
- boolean accuracy;
- latency and size/cost proxies.

## 12.2 RetrievalRecord

Fields:

- system/sample/question;
- final context;
- optional generated answer;
- ordered `EvidenceUnit`s;
- selected capsule IDs;
- seed IDs;
- measured latency;
- details.

`retrieval_record_from_output` adapts normal/optimized return shapes. For normal
GraphRAG it extracts vector and graph units. For optimized it extracts paths and
rendered source snippets, plus capsules/seeds.

## 12.3 Text normalization

Metrics use lowercase `[a-z0-9]+` tokens joined by spaces.

Consequences:

- punctuation/accents outside ASCII can be lost;
- article removal/stemming is not performed;
- `Sam Mendes` and `sam, mendes` match;
- more sophisticated alias/entity equivalence is absent.

## 12.4 Answer kind

- all normalized accepted answers in `{yes,no}` -> boolean;
- any contains `insufficient information` -> null;
- otherwise span.

An empty answer list becomes span because the boolean/null conditions fail.

## 12.5 Generated-answer metrics

### Exact match

Empty prediction -> `None`, not zero. Otherwise 1 when normalized prediction
equals any normalized answer.

### Token F1

Empty prediction -> `None`. Empty normalized prediction -> 0. For each answer,
count multiset token overlap, compute precision/recall/harmonic mean, and keep
the best accepted answer score.

### Boolean accuracy

Nonboolean gold or empty prediction -> `None`. Extract every yes/no token:

- none or both yes and no -> invalid -> 0;
- exactly one distinct boolean -> compare to gold set.

## 12.6 Context-answer recall

Only span questions. Normalize entire context and ask whether any nonempty
accepted answer is a substring.

This measures answer presence, not whether reasoning evidence is sufficient.
Common answers can cause optimistic matches.

## 12.7 Gold evidence construction by dataset

Priority:

1. MultiHop-RAG `evidence_list`;
2. 2Wiki `supporting_facts.title`;
3. 2Wiki `evidences`;
4. span answers as MetaQA endpoint proxy;
5. otherwise none.

Because these are `if`/return priorities, a sample with both supporting facts
and evidences is evaluated against supporting titles, not both representations.

MultiHop evidence identifiers use URL/title, texts use title/fact.
2Wiki supporting titles become individual gold items. Evidence lists become
joined text items.

MetaQA lacks explicit supporting-fact annotation, so every gold answer endpoint
is treated as evidence proxy. This is weaker than path-level ground truth.

## 12.8 Evidence matching

A retrieved unit matches a gold item when:

- normalized unit ID or metadata document ID/URL/title matches an identifier;
  or
- a normalized gold text of at least four characters occurs in unit text.

The four-character threshold reduces very short accidental text matches.

Supporting evidence recall:

```text
number of gold items matched by any retrieved unit / gold item count
```

Evidence MRR finds the first retrieved unit matching any gold item and returns
`1/rank`.

Recall@K slices the ordered units first.

Answer Recall@K concatenates top-K unit texts and searches for any span answer.

## 12.9 Capsule metrics

They are only meaningful when sample metadata contains
`relevant_capsule_ids`. Standard adapters do not add these at runtime, so
capsule MRR/recall are normally `None` in end-to-end reports. Standalone
projector evaluation mines labels separately.

## 12.10 Aggregate metrics

Numeric nonboolean metrics are averaged, excluding `None`.

Additional summaries:

- query count;
- p50/p95 latency using nearest rounded index, not interpolated percentile;
- mean context characters;
- mean retrieved units;
- mean selected capsules;
- cache hit rate;
- answer kind counts.

Because `None` values are excluded, compare denominators carefully.

## 12.11 Corpus coverage guard

Configured MetaQA runs require at least 99% of selected samples to have any gold
answer string somewhere in the normalized corpus.

The corpus is normalized once. Per sample, any nonempty normalized answer match
counts as covered. Coverage below threshold raises `RuntimeError`.

This catches an invalid corpus/test pairing before expensive evaluation. It
does not prove every required reasoning edge is present.

## 12.12 Canonical target sizes

Default CLI:

- MetaQA loads full 134,741 fact corpus;
- default evaluates 500 test questions;
- `--full-eval` uses all selected test questions;
- 2Wiki loads 800 document rows/200 eval rows, evaluates 40 by default;
- MultiHop-RAG requests 1,000 documents but local corpus has 609, loads 200
  samples, evaluates 40.

`--full-eval` and `--max-questions` together are rejected.

## 12.13 Verified saved MetaQA 2-hop comparison

The saved
`reports/production_comparison_verified/metaqa_2hop_vanilla_test/summary_metrics.json`
contains a retrieval-only 500-question result:

| Metric | Normal GraphRAG | Optimized GraphRAG |
|---|---:|---:|
| mean latency | 36.71 ms | 13.19 ms |
| p95 latency | 43.40 ms | 23.03 ms |
| context-answer recall | 0.94 | 0.82 |
| evidence MRR | 0.097 | 0.526 |
| answer Recall@1 | 0.012 | 0.478 |
| answer Recall@10 | 0.180 | 0.736 |
| mean context chars | 11,965.8 | 5,591.5 |
| mean retrieved units | 252.0 | 9.694 |
| selected capsules | 0 | 12 |

Interpretation:

- optimized was about 64.1% faster by mean latency;
- optimized ranked answer-bearing evidence much earlier and used smaller
  context;
- normal retained the answer somewhere in context more often;
- neither statement means “optimized is universally more accurate”;
- generation was not run, so EM/F1 are absent;
- cache hit rate in the saved report is 1 because records were reused when the
  report was read/written, while stored latency is original measured latency.

## 12.14 Standalone projector results

For 500 held-out questions per hop, label coverage and projector any-positive
MRR saved in reports:

| Hop | Labeled examples | Label coverage | Any-positive MRR |
|---|---:|---:|---:|
| 1 | 483 | 0.966 | 0.287 |
| 2 | 428 | 0.856 | 0.304 |
| 3 | 435 | 0.870 | 0.408 |

The high seed-conditioned metrics show that exact seed capsule sets are tiny
and usually contain valid launches. This supports the runtime decision to
prefer exact routing.

Projector full-corpus mean positive ranks remain large for many failures, so
the fallback router is not solved.

## 12.15 Fair comparison rules

- same held-out samples;
- same embedding semantics;
- same query-time maximum hop ceiling;
- do not change offline capsule radius for only one evaluated run;
- retrieval-only claims must not be called answer accuracy;
- distinguish cached indexing skip from query latency;
- preserve run config/fingerprints/hardware context;
- report both efficiency and recall.
