# End-to-End Trace Cards

## Trace A: MetaQA native fact

Raw:

```text
Kismet|directed_by|William Dieterle
```

Created:

```text
Document metaqa:kb:0
  text: Kismet directed by William Dieterle.
  metadata.subject: Kismet
  metadata.object: William Dieterle

GraphNode kismet
GraphNode william_dieterle
GraphEdge DIRECTED_BY
```

Normal GraphRAG:

```text
fact document -> one short chunk -> embedding -> NumPy row
query -> source candidate -> metadata entity IDs
-> graph seeds -> neighborhood -> ranked edge -> context
```

Optimized:

```text
native graph -> offline capsule membership
query exact entity -> inverted capsule route
-> direct local graph paths -> graph path context
```

## Trace B: 2Wiki nested context

Raw:

```text
context.title = ["Page A", "Page B"]
context.sentences = [["A0.", "A1."], ["B0."]]
```

Adapter document:

```text
Page A
A0. A1.

Page B
B0.
```

Then:

```text
character chunks
-> capitalized/bracket entity extraction
-> Chunk nodes with text previews
-> MENTIONS edges
-> consecutive entity CO_OCCURS_WITH edges
-> NEXT_CHUNK edges within same document
-> capsules
```

Gold supporting titles/sentence positions remain only in
`EvaluationSample.metadata`.

## Trace C: MultiHop-RAG missing author

Raw corpus row:

```text
author = null
title = "..."
body = "..."
url = "https://..."
```

Adapter:

```text
Document.id = URL
Document.text = title + blank line + body
metadata.author = None
```

Nothing fills an unknown author. Retrieval can proceed because author is not a
required field.

## Trace D: empty source text

```text
Document.text = ""
-> chunk_document strips -> empty
-> no Chunk
-> no source vector
-> no extracted chunk graph
```

If the whole document graph has fewer than two edges and fallback is enabled:

```text
Document node may still be created in document chain
```

So “not vector searchable” does not always mean “absent from fallback graph.”

## Trace E: exact optimized query

```text
question -> extractor -> seed exists
-> exact_seed_capsule_routing branch
-> one capsule reserved per seed
-> supergraph/region/global fill
-> direct_exact_seed path mode
-> budget split across seeds
-> budget split across depths
-> relation-first bounded neighbors
-> final seed/depth coverage
-> snippets + paths + capsule overview
```

Projector is not used in this trace.

## Trace F: unlinked optimized query

```text
question -> extracted names do not match graph IDs
-> learned_projection_fallback
-> projected or raw semantic query/capsule matrix scores
-> entity-token/source first-stage score
-> structural/proximity rerank
-> no seed: merged capsules
-> anchors as path seeds
-> bounded paths/context
```

When trained artifact compatibility fails, the same route uses fallback feature
projection and/or freshly embedded capsule summaries.

## Trace G: cached evaluation

```text
dataset/code/config/model/artifact inputs
-> run fingerprint
-> cache file exists with system:sample IDs
-> needs_execution false if all requested records present
-> skip pipeline/index construction
-> reconstruct records
-> mark cache_hit true
-> reuse original latency
-> write current report files
```

## Trace H: interrupted evaluation

```text
execute questions
-> every 25 completed records append checkpoint
-> later question raises
-> exception propagates
-> previous checkpoints stay on disk
-> rerun loads them and executes only missing keys
```

