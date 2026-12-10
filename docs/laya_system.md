# LAYA — Symbolic GraphRAG Multi-Hop QA

One-page system note: **what it does, how it works, why it works, and what it
scores against Microsoft GraphRAG.** All numbers are measured on the frozen
300-question MetaQA test split with a shared frozen LAYA reader, so every system
is scored identically.

---

## 1. TL;DR

LAYA answers multi-hop graph QA by **planning a symbolic path, then executing it
over the facts that were actually delivered to context** — instead of embedding
the question and hoping the right facts are near enough to match. It holds roughly
flat across hops where semantic search collapses, and at ~5–15 ms retrieval
latency it is **~70–200× faster** than Microsoft GraphRAG's Local Search (~1 s).

| Headline (test, 300 frozen Q) | 1-hop F1 | 2-hop F1 | 3-hop F1 | overall F1 | retrieval p50 |
|---|---:|---:|---:|---:|---:|
| MS-GraphRAG standard | 81.4% | 32.6% | 5.6% | 39.9% | ~1073 ms |
| MS-GraphRAG anchored | 82.4% | 32.6% | 5.6% | 40.2% | ~1148 ms |
| **LAYA DEEP (best)** | **83.4%** | **83.5%** | **47.1%** | **71.3%** | **15.4 ms** |

LAYA **beats MS-GraphRAG on all three hops** and is ~70× faster.

---

## 2. What the system is

Two pieces:

1. **A prebuilt capsule graph.** Before any question, the corpus graph is clustered
   into *capsules* — small, densely connected subgraphs (Louvain / label-prop /
   radius-3 boundary) with a token budget. Each capsule is a self-contained pocket
   of related facts, and the cluster containing a question's seed entity is the
   one the system can serve.
2. **A frozen symbolic reader (LAYA).** Given a question it parses the seed
   entity, runs a trained **path-planner** to get a relation sequence (the "plan"),
   and then *executes* that plan by walking only over delivered facts. There is no
   LLM in the retrieval diagnostic — the reader is a fixed program, so every
   system is scored by the same one.

The query flow:

```mermaid
flowchart LR
  Q["Question"] --> S["Parse seed entity<br/>(the [bracketed] subject)"]
  S --> P["Path planner<br/>→ relation sequence (plan)"]
  S --> C["Retrieve: seed → its capsule<br/>(prebuilt graph, exact id match)"]
  C --> B["Pack capsule into token budget<br/>(12k or 24k)"]
  B --> E["Execute plan over delivered facts"]
  P --> E
  E --> A["Answer set → F1 / EM vs gold"]
```

Two independent things can go wrong, and the work **measures both**:

- **Delivery** — did the answer's facts ever make it into context?
- **Reading** — given the facts, could the plan execute to the answer?

That split is the whole point: it tells us whether a miss is a *retrieval* bug
(fixable by better capsules/budget) or a *reading* bug (fixable by a better
reader).

---

## 3. How it works, stage by stage

```mermaid
flowchart TD
  subgraph build["Offline (once, per dataset)"]
    G["Corpus graph<br/>nodes + typed edges"] --> CL["Cluster into capsules<br/>Louvain / label-prop / radius-3"]
    CL --> PK["Per capsule: index facts,<br/>record token cost"]
  end
  subgraph query["Per question"]
    Q2["Question"] --> S2["seed = [bracketed entity]"]
    S2 --> RT["Route seed → candidate capsule pool<br/>(exact id match, top-N)"]
    RT --> PACK["Pack capsule under token budget<br/>→ allowed facts + relations"]
    S2 --> PL["Planner → plan = [(rel, dir), …]"]
    PACK --> EX["Reader: walk plan over delivered facts"]
    PL --> EX
    EX --> OUT["Predicted entity set → score"]
  end
```

- **Capsule generation** — the graph is split so each capsule is a coherent region
  with a known fact inventory. Deeper/larger arms (e.g. `deep_h4_750`,
  `size_1000`) build bigger, longer-reaching capsules so *intermediate* multi-hop
  facts land inside one.
- **Routing** — the seed entity id is looked up exactly; its capsule is the
  candidate. (This exact-match is why *candidate-pool width* matters — see §4: a
  too-narrow pool silently evicts the one capsule that actually contains the
  path.)
- **Delivery (packing)** — the capsule's facts are packed under a token budget
  (12,000 or 24,000). Bigger budget → more delivered facts → more of the multi-hop
  chain is present.
- **Reading (execution)** — the planner emits a relation sequence; the reader
  walks it, step by step, over delivered facts. Three reader modes:
  - **plain** — execute the plan literally; if a step finds no delivered fact, stop.
  - **graceful** — if the plan is null/short, fall back to a 1-step route-all over
    the delivered seed relations.
  - **repair** — *the 3-hop lever.* When a plan step finds no delivered fact, beam
    over **every** delivered relation at the frontier instead of dying; the
    remaining plan suffix continues from the union. Rescues questions whose
    intermediate fact the budget dropped.

---

## 4. Why it works (and where it loses)

**Why it beats semantic search on multi-hop.** Microsoft GraphRAG *Local Search*
never traverses a path: it embeds the query, matches the top-10 entities, and
pulls the top-10 relations *directly incident* to them (plus community-report
prose). It has no mechanism to *chain* A→B→C→D. So each added hop multiplies the
probability that **every** link's fact survives in a top-10 neighborhood or a
report mention — which is why its accuracy decays ~0.4× per hop (81% → 33% → 6%).
LAYA's reader *is* a symbolic chain, so it holds flat across hops; its loss mode
is **delivery**, not reading.

**The one bug that capped us (now fixed).** The reader used to receive a
candidate pool capped at the top-13 capsules. That cap *evicted the gold path's
own capsule* on 40 of 47 null-plan test cases — the plan was null not because the
model failed, but because the right capsule simply wasn't in the pool. Widen the
pool (cap-24) and nulls drop; no retraining needed.

**What the accuracy push bought.** With the pool widened, then a **repair
reader** and a **24k budget**, LAYA goes from 66.2% → **71.3%** overall and
35.0% → **47.1%** at 3-hop, at a cost of only p50 latency 5.6 → 15.4 ms (still
~70× faster than MS). The levers are independent and were dev-validated before
the single locked test read.

```mermaid
flowchart LR
  L1["Pool width<br/>(cap-24)"] --> L2["Delivery budget<br/>12k → 24k"]
  L2 --> L3["Repair reader<br/>(beam over frontier)"]
  L3 --> R["3-hop F1<br/>24.8 → 35.0 → 47.1"]
```

---

## 5. Results vs Microsoft GraphRAG (300 frozen test Q, shared frozen reader)

### 5.1 Accuracy — reader F1 per hop

| System | 1-hop | 2-hop | 3-hop | overall F1 | EM |
|---|---:|---:|---:|---:|---:|
| MS-GraphRAG standard | 81.4% | 32.6% | 5.6% | 39.9% | 33.3% |
| MS-GraphRAG anchored | 82.4% | 32.6% | 5.6% | 40.2% | 33.3% |
| LAYA radius3 (pre-fix) | 75.0% | 75.5% | 24.8% | 60.8% | 49.0% |
| LAYA fixed (cap24 + graceful, 12k) | 81.4% | 82.3% | 35.0% | 66.2% | 51.0% |
| **LAYA DEEP — deep_h4_750 / 24k / repair** | **83.4%** | **83.5%** | **47.1%** | **71.3%** | **54.3%** |
| LAYA DEEP — size_1000 / 24k / repair | 79.7% | 87.3% | 44.2% | 70.4% | 52.7% |

**LAYA is the only system that stays strong at 2- and 3-hop.** MS wins 1-hop
narrowly; everything multi-hop is LAYA's.

```mermaid
xychart-beta
    title "Reader F1 by hop — LAYA DEEP vs MS-GraphRAG anchored"
    x-axis ["1-hop", "2-hop", "3-hop"]
    y-axis "F1 %" 0 --> 100
    bar [83.4, 83.5, 47.1]
    bar [82.4, 32.6, 5.6]
```

(LAYA DEEP first series; MS-GraphRAG anchored second.) LAYA is flat-then-declining;
MS is the collapse.

### 5.2 Latency — retrieval p50 / p95 (ms)

| System | p50 | p95 |
|---|---:|---:|
| MS-GraphRAG standard | 1073 | 3382 |
| MS-GraphRAG anchored | 1148 | 3069 |
| LAYA radius3 (pre-fix) | 6 | 9 |
| LAYA fixed (12k) | 5.6 | 8 |
| **LAYA DEEP (24k / repair)** | **15.4** | **21.8** |

LAYA is ~200× faster pre-fix, still ~70× faster after the accuracy push.

### 5.3 Delivery — "answer in context" recall (the reading-vs-delivery split)

| System | 1-hop | 2-hop | 3-hop |
|---|---:|---:|---:|
| MS-GraphRAG anchored | 100% | 46.9% | 26.9% |
| LAYA radius3 (pre-fix) | 92.0% | 86.7% | 44.8% |

At 3-hop, MS rarely gets the answer endpoints into context at all (26.9%); LAYA's
3-hop losses are therefore mostly *delivery* of intermediate facts — which the
deeper capsules + 24k budget + repair reader directly target.

---

## 6. Reproducing

```bash
# Interpreter (project venv) + dataset
PYTHON=./.venv-msgraphrag/Scripts/python.exe
DATA="D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa"

# Dev screen of all 4 arms × {12k,24k} × {plain,graceful,repair}
$PYTHON scripts/capsule_deep_campaign.py --stage dev

# Locked test read of the dev-promoted top-2 (defaults from ranking_dev.json)
$PYTHON scripts/capsule_deep_campaign.py --stage test

# MS-GraphRAG baseline bridge + comparison
$PYTHON scripts/benchmark_microsoft_graphrag.py --stage retrieval   # + reports (44/114 done)
$PYTHON scripts/score_microsoft_comparison.py
```

- Cached capsule builds live under `artifacts/cache/capsule_generation/` and
  `artifacts/cache/capsule_size_study/` (seed 42). All numbers above are CPU-only
  and cached — a full re-run is minutes, no network.
- The frozen reader, scorer, and the 300-question test split are shared, so every
  row in the tables is apples-to-apples.

---

## 7. Caveats (read before citing)

- These are **retrieval/reading diagnostics**, not end-to-end LLM answer
  accuracy: MS-GraphRAG's own LLM pipeline would score a little higher than its
  reader F1 because it paraphrases. The locked comparison is the *reader*
  diagnostic on delivered evidence.
- MS community reports: **44 / 114 level-0 reports** generated (5 Gemini + 39
  Groq); the rest await a Gemini key or Groq's daily cap reset. Results use the
  44 present.
- 3-hop remains LAYA's open frontier (47.1%); next levers are 2-step reader
  composition and a `deep_h6_900` arm. MS's own multi-hop story is *Global Search
  over hierarchical reports*, which we have not benchmarked.

### Where the detail lives

- Full ablation + audit + all levers: `docs/capsule_size_ablation/`
- LAYA experiment reports + charts: `docs/laya_*`
  (followup / mixed / path_pilot / document_transfer)
- Full project report + figures: `docs/final_project/`
