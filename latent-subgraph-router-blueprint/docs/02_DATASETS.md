# 02 Datasets and Benchmark Strategy

## Dataset selection principle

For this project, a dataset is useful only if it can give at least one of these:

- Clean triples / KG.
- Question-answer pairs.
- Gold reasoning path, SPARQL, logical form, or program.
- Enough supervision to map `question -> correct subgraph`.

A plain knowledge graph is not enough. The router needs question-to-subgraph labels.

## Recommended order

```text
1. MetaQA       -> MVP, easiest, movie KG, hop-based QA
2. KQA Pro      -> serious supervised training, SPARQL + program
3. LC-QuAD 2.0  -> Wikidata/DBpedia SPARQL generalization
4. GrailQA      -> hard Freebase generalization benchmark
5. WebQSP/CWQ   -> optional advanced Freebase benchmarks
```

## Dataset table

| Dataset | Use | Supervision | Difficulty | Link |
|---|---|---|---:|---|
| MetaQA | MVP | KG + 1/2/3-hop questions | Easy | https://github.com/yuyuz/MetaQA |
| KQA Pro | Main research dataset | KG + SPARQL + KoPL program | Medium | https://github.com/shijx12/KQAPro_Baselines |
| LC-QuAD 2.0 | Generalization | Natural language + SPARQL | Medium/Hard | https://github.com/AskNowQA/LC-QuAD2.0 |
| GrailQA | Hard generalization | Answers + logical forms/SPARQL/S-expressions | Hard | https://dki-lab.github.io/GrailQA/ |
| WebQSP | Smaller Freebase benchmark | SPARQL parses for many questions | Medium | https://www.microsoft.com/en-us/research/publication/the-value-of-semantic-parse-labeling-for-knowledge-base-question-answering-2/ |
| ComplexWebQuestions | Complex question decomposition | Answers + snippets + SPARQL | Hard | https://aclanthology.org/N18-1059/ |

## Why MetaQA first

MetaQA is best for the first working product because:

- It has a small movie KG.
- It has 1-hop, 2-hop, and 3-hop questions.
- The domain is understandable.
- You can quickly test routing, traversal, and answer extraction.
- It avoids the initial pain of huge Freebase/Wikidata setup.

MVP goal on MetaQA:

```text
question -> top-3 subgraphs -> answer path covered -> correct answer
```

## Why KQA Pro second

KQA Pro is better for the final-year research claim because it provides explicit reasoning supervision using programs and SPARQL.

Use KQA Pro to show:

```text
natural language question -> program/SPARQL -> gold path -> subgraph label
```

This makes your router supervision stronger and more defensible.

## Why not start with GrailQA

GrailQA is strong, but Freebase setup is heavy. It is excellent for benchmarking after your system works. It is bad as the first milestone because you may spend weeks just handling preprocessing.

## Dataset adapter requirements

Every dataset adapter must output the same internal format:

```python
QuestionExample(
    id="q_001",
    question="Who directed Titanic?",
    topic_entities=["Titanic"],
    answers=["James Cameron"],
    gold_triples=[("Titanic", "directed_by", "James Cameron")],
    program={"type": "sparql_or_kopl_or_path", "raw": "..."},
    split="train"
)
```

Every dataset adapter must also output triples:

```python
KnowledgeTriple(
    subject="Titanic",
    relation="directed_by",
    object="James Cameron",
    properties={"source_dataset": "metaqa"}
)
```

## Label generation strategy

### MetaQA

Possible methods:

1. Use hop count and topic entity.
2. Use answer entity.
3. Search paths between topic entity and answer entity with exact hop count.
4. Treat the found path as the gold path.
5. Assign the question to subgraphs containing most/all gold path edges.

Gold subgraph score:

```text
score(question, subgraph) = gold_path_edges_inside_subgraph / total_gold_path_edges
```

If score is 1.0, the subgraph fully covers the gold path.

### KQA Pro

Use KoPL program/SPARQL to extract operations and relation/entity references.

Then:

```text
program/SPARQL -> gold logical path -> edge set -> subgraph overlap
```

### LC-QuAD 2.0

Use SPARQL to extract triple patterns. Then map those triple patterns to DBpedia/Wikidata relation IDs. This is more complex because entity linking and endpoint availability can be painful.

### GrailQA/WebQSP

Use logical form/SPARQL when available. Treat them as advanced benchmarks, not MVP inputs.

## Dataset processing pipeline

```mermaid
flowchart TD
    A[Raw Dataset] --> B[Dataset Adapter]
    B --> C[Normalize Entities]
    B --> D[Normalize Relations]
    C --> E[Internal Triple Store]
    D --> E
    B --> F[Question Examples]
    F --> G[Gold Path Extractor]
    E --> G
    G --> H[Question-to-Subgraph Labels]
    H --> I[Router Training Records]
```

## Data versioning

Version every dataset conversion:

```text
data/raw/metaqa/v1/
data/interim/metaqa_normalized/v1/
data/processed/metaqa_router_records/v1/
models/router/metaqa_mlp_classifier/v1/
models/graph_encoder/rgcn_gae/v1/
```

Never overwrite processed data without a new version.

## Minimum dataset checklist

Before training, verify:

- Number of triples.
- Number of entities.
- Number of relations.
- Train/validation/test question counts.
- Percentage of questions with detected topic entity.
- Percentage of questions with found gold path.
- Percentage of questions mapped to at least one subgraph.
- Distribution of subgraph sizes.
- Distribution of labels per subgraph.
