# 3. Datasets Field by Field

This chapter shows what each local dataset actually contains, what the adapter
creates, and how missing values are handled.

## 3.1 Common output objects

All dataset-specific code ends by creating:

```python
Document(id: str, text: str, metadata: dict)
EvaluationSample(id: str, question: str, answers: list[str], metadata: dict)
DatasetBundle(
    name: str,
    documents: list[Document],
    eval_samples: list[EvaluationSample],
    graph_nodes: list[GraphNode],
    graph_edges: list[GraphEdge],
    metadata: dict,
)
```

Their `__post_init__` methods coerce IDs/text/answers to strings and metadata to
a copied dictionary. This protects later code from receiving integers or a
shared mutable mapping where strings/dicts are expected.

## 3.2 MetaQA

### Stored layout

The local download is split across several archive directories. The resolver
searches recursively and chooses the first sorted path whose trailing path
segments match the requested hop, variant, split, and filename.

The knowledge base file has:

```text
subject|relation|object
```

Real local rows:

```text
Kismet|directed_by|William Dieterle
Kismet|written_by|Edward Knoblock
Kismet|starred_actors|Marlene Dietrich
```

The QA files have:

```text
question<TAB>answer1|answer2|...
```

Real local 2-hop row:

```text
which person directed the movies starred by [John Krasinski]<TAB>Nancy Meyers|Sam Mendes|George Clooney|Ken Kwapis|Luke Greenfield
```

The literal file contains a tab character. Square brackets around the seed
entity are raw data, not inserted by the adapter.

Question-type files have one string per QA line, such as
`movie_to_actor_to_movie`.

### Local counts

The shared KB contains 134,741 nonblank rows; every row has exactly three
pipe-separated parts in the current local copy. It produces 40,124 unique
normalized nodes in the checked-in artifact.

Vanilla QA counts:

| Hop | Train | Dev | Test |
|---|---:|---:|---:|
| 1-hop | 96,106 | 9,992 | 9,947 |
| 2-hop | 118,980 | 14,872 | 14,872 |
| 3-hop | 114,196 | 14,274 | 14,274 |

The local NTM paraphrase variant has matching counts for the available
train/dev/test files. The canonical evaluation uses vanilla test questions.

### Triple transformation, one value at a time

For:

```text
Kismet|directed_by|William Dieterle
```

the adapter:

1. strips blank lines;
2. splits on `|`;
3. keeps the line only when `len(parts) == 3`;
4. normalizes `Kismet` to node ID `kismet`;
5. normalizes `William Dieterle` to `william_dieterle`;
6. normalizes relation type to `DIRECTED_BY`;
7. upserts two `GraphNode` objects keyed by normalized ID;
8. creates one uniquely indexed `GraphEdge`;
9. creates one readable `Document`.

Created objects:

```python
GraphNode(
    id="kismet",
    labels=("MovieOrEntity",),
    properties={"name": "Kismet", "dataset": "MetaQA"},
)

GraphEdge(
    id="metaqa:0:kismet:directed_by:william_dieterle",
    source_id="kismet",
    target_id="william_dieterle",
    type="DIRECTED_BY",
    properties={"dataset": "MetaQA", "relation": "directed_by"},
)

Document(
    id="metaqa:kb:0",
    text="Kismet directed by William Dieterle.",
    metadata={
        "dataset": "MetaQA",
        "subject": "Kismet",
        "relation": "directed_by",
        "object": "William Dieterle",
    },
)
```

The graph relation keeps direction. Traversal may inspect both directions.

### QA transformation

For each nonblank line:

- without a tab: skip the row;
- with a tab: split only at the first tab;
- split the answer side on `|`;
- discard empty answer strings;
- build a stable ID containing hop, variant, split, and line index;
- attach question type by the same index if available.

If the question-type file is not found, `qtypes=[]`. If it is shorter than the
QA file, `question_type=None` for unmatched rows. Retrieval still runs because
question type is descriptive/gold metadata, not a runtime input.

### Missing/error behavior

- Missing `kb.txt`: recursive search; if still absent, `FileNotFoundError`.
- Relative root not found from current directory: search upward for
  `pyproject.toml`, then resolve relative to project root.
- Requested QA file absent: `FileNotFoundError` naming hop/variant/split.
- Empty lines: ignored.
- Malformed KB rows: silently skipped.
- QA rows without tab: silently skipped.
- Empty answer segments: removed.
- ID collision after normalization: later `GraphNode` overwrites the dictionary
  entry, retaining the latest readable name/properties for that normalized ID.
- An empty normalized ID is technically possible for punctuation-only values;
  the checked-in artifact metadata contains an empty node ID, which is a
  limitation worth acknowledging.

### What is gold-only?

QA answers and question type. KB facts/documents are retrieval corpus. The
bracketed entity is part of the question and therefore legitimate runtime
input.

## 3.3 2WikiMultiHopQA

### Stored Arrow schema and counts

Local split counts:

| Split | Rows |
|---|---:|
| train | 167,454 |
| validation | 12,576 |
| test | 12,576 |

Fields:

| Raw field | Shape | Meaning |
|---|---|---|
| `id` | string | question/example ID |
| `question` | string | question |
| `answer` | string | gold answer |
| `type` | string | compositional/comparison category |
| `evidences` | list of lists of strings | relation-style gold reasoning facts |
| `supporting_facts.title` | list of strings | supporting page titles |
| `supporting_facts.sent_id` | list of integers | zero-based sentence positions |
| `context.title` | list of strings | candidate page titles |
| `context.sentences` | list of list of strings | sentences aligned to titles |

Real train example:

```text
question:
Are director of film Move (1970 Film) and director of film
Mediterranee (1963 Film) from the same country?

answer: no
type: bridge_comparison

evidences:
[Move (1970 film), director, Stuart Rosenberg]
[Mediterranee (1963 film), director, Jean-Daniel Pollet]
[Stuart Rosenberg, country of citizenship, American]
[Jean-Daniel Pollet, country of citizenship, French]
```

The raw `context` also includes distractor pages. Retrieval is not given only
the gold pages.

### Exact adapter transformation

`document_limit` is `limit_documents` when supplied; otherwise it reuses
`limit_eval_samples`. This prevents a small smoke evaluation from
unintentionally loading every training row as a document.

For each selected row, one `Document` is created:

```text
for title, sentences in zip(context.title, context.sentences):
    block = title + newline + join(sentences with spaces)
Document.text = join(blocks with two newlines)
```

Important: `zip` stops at the shorter list. If titles and sentence lists are
misaligned, unmatched trailing entries are discarded, not padded or rejected.

The adapter copies `question`, `answer`, and `type` into `Document.metadata`.
Current retrieval ranking does not inspect the `answer` key and context
renderers do not print arbitrary metadata, so the answer is not currently
leaked. It is still unnecessary gold metadata on a retrievable object and
should be treated as a future leakage risk if ranking/rendering changes.

One `EvaluationSample` is created from the same row:

- missing `id` -> `2wiki:doc:{index}` for the document and
  `2wiki:{split}:{index}` for the sample;
- missing question -> empty string;
- missing answer -> `answers=[""]`;
- missing supporting facts -> `{}`;
- missing evidences -> `[]`.

Empty answers are not filtered in this adapter. Evaluation normalization then
treats them as span answers but cannot find a nonempty answer. The local test
sample inspected during the audit has an empty answer/evidence annotation,
showing why missing-label handling matters.

### Gold-only versus retrieval input

- Raw candidate `context` becomes searchable text.
- `answer`, `supporting_facts`, and `evidences` are gold-only.
- `type` is descriptive/gold metadata.

Projection supervision may use gold evidence offline. Runtime retrieval receives
only the question.

## 3.4 MultiHop-RAG

### Stored tables and counts

It is two Hugging Face `DatasetDict` objects, each with a `train` split:

| Table | Rows |
|---|---:|
| corpus | 609 |
| QA | 2,556 |

Corpus fields:

| Field | Meaning |
|---|---|
| `category` | article category |
| `author` | author; may be null |
| `published_at` | timestamp string |
| `body` | article body |
| `title` | article title |
| `url` | source URL |
| `source` | publisher/source |

QA fields:

| Field | Meaning |
|---|---|
| `query` | question |
| `answer` | gold answer |
| `question_type` | category such as inference query |
| `evidence_list` | list of evidence dictionaries |

Each evidence dictionary can contain `author`, `category`, `fact`,
`published_at`, `source`, `title`, and `url`.

### Corpus transformation

Document ID:

```text
row.url if truthy
else "multihop-rag:doc:{index}"
```

Document text:

```text
join every truthy value among title and body with two newlines
```

Therefore:

- missing title but present body -> body only;
- present title but missing body -> title only;
- both missing/empty -> empty `Document.text`, later chunking returns no chunks;
- `author=None` remains `None` in metadata;
- no value is invented for missing descriptive metadata.

### QA transformation

- question is `str(row.query or "")`;
- answers is a one-item list containing `str(row.answer or "")`;
- missing evidence list becomes `[]`;
- `evidence_count` is the length of that list;
- the full evidence dictionaries remain in sample metadata for evaluation and
  offline supervision.

Unlike 2Wiki, documents come from a global corpus table, not per-question
candidate contexts.

## 3.5 Hugging Face split loader behavior

`load_dataset_split(path, split)` imports `datasets` lazily:

- package missing -> actionable `ImportError`;
- loaded object is `DatasetDict` and split exists -> return that split;
- `DatasetDict` but split missing -> `KeyError`;
- loaded object is a plain `Dataset` -> only `""` or `"train"` is accepted;
- other requested split on a plain dataset -> `KeyError`.

Dataset limits use:

```text
if limit is None: return the dataset view unchanged
else: select range(0, min(limit, len(dataset)))
```

Large limits therefore do not cause out-of-range selection.

## 3.6 Adapter registry

Input names are lower-cased and hyphens/spaces become underscores.

- `multihop_rag` or `multihoprag` -> MultiHop-RAG adapter
- `2wiki`, `2wiki_multihop_qa`, `wiki_multihop_qa` -> 2Wiki adapter
- `metaqa` -> MetaQA adapter
- anything else -> `ValueError`

## 3.7 Missing-data principles used by the repository

The code intentionally uses three strategies:

1. **Default and continue** for optional descriptions (`author`, qtype,
   evidence list, metadata).
2. **Skip malformed record** when one bad text row should not stop a load
   (blank lines, malformed MetaQA triples/QA rows).
3. **Fail fast** when the requested dataset/split/corpus is unusable
   (missing files, missing dependency, absent split, insufficient benchmark
   coverage).

The failure matrix gives every concrete case.

