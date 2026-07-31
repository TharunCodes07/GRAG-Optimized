# Local Data Audit

This appendix records the repository state inspected for this documentation.
Counts can change when the local datasets are replaced.

## MetaQA

- KB path selected by recursive resolver:
  `data/datasets/metaqa/MetaQA-20260620T102858Z-3-006/MetaQA/kb.txt`
- nonblank KB rows: 134,741
- rows with exactly three pipe-separated fields: 134,741
- malformed rows observed: 0
- unique graph nodes in checked-in artifact: 40,124
- artifact graph edges: 134,741

### Vanilla QA

| Hop | Split | Rows | Rows with tab | Missing-tab rows |
|---|---|---:|---:|---:|
| 1 | train | 96,106 | 96,106 | 0 |
| 1 | dev | 9,992 | 9,992 | 0 |
| 1 | test | 9,947 | 9,947 | 0 |
| 2 | train | 118,980 | 118,980 | 0 |
| 2 | dev | 14,872 | 14,872 | 0 |
| 2 | test | 14,872 | 14,872 | 0 |
| 3 | train | 114,196 | 114,196 | 0 |
| 3 | dev | 14,274 | 14,274 | 0 |
| 3 | test | 14,274 | 14,274 | 0 |

Qtype line counts match their corresponding vanilla QA counts in the inspected
files.

### Example transformations

```text
raw:
Kismet|directed_by|William Dieterle

node IDs:
kismet
william_dieterle

edge type:
DIRECTED_BY

document:
Kismet directed by William Dieterle.
```

## 2WikiMultiHopQA

| Split | Rows |
|---|---:|
| train | 167,454 |
| validation | 12,576 |
| test | 12,576 |

Schema:

```text
id: string
question: string
answer: string
type: string
evidences: list[list[string]]
supporting_facts:
  title: list[string]
  sent_id: list[int64]
context:
  title: list[string]
  sentences: list[list[string]]
```

The first local test row inspected has an empty answer, empty evidences, and
empty supporting-fact lists even though candidate context contains a likely
answer. The adapter preserves `answers=[""]`. This is a concrete missing-gold
annotation case.

## MultiHop-RAG

| Table/split | Rows |
|---|---:|
| corpus/train | 609 |
| qa/train | 2,556 |

Corpus schema:

```text
category, author, published_at, body, title, url, source
```

QA schema:

```text
evidence_list: list[author, category, fact, published_at, source, title, url]
answer, query, question_type
```

The first corpus row has `author=null`, confirming optional null metadata.

## Checked-in MetaQA capsule artifact

| Property | Value |
|---|---:|
| graph nodes | 40,124 |
| graph edges | 134,741 |
| hub threshold | 17 |
| hubs | 2,145 |
| regions | 3,895 |
| capsules | 13,717 |
| coverage fallback capsules | 6,460 |
| covered nodes | 40,124 |
| uncovered nodes | 0 |
| node coverage | 1.0 |

Capsule fingerprint:

```text
4431de56fb5f7c3cf5b61c4c0acb28ad7862ff0247138f65ec12d4eba6631a40
```

## Checked-in unified projector artifact

| Property | Value |
|---|---:|
| input/output dimensions | 768 / 768 |
| architecture | identity residual MLP |
| target space | semantic capsule text |
| training examples | 13,409 |
| positive cap | 16 |
| hard-negative cap | 20 |
| best validation any-positive MRR | 0.308307 |
| objective margin | 0.05 |
| temperature | 0.10 |

