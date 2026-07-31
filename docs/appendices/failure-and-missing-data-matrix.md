# Failure and Missing-Data Matrix

| Layer | Condition | Exact behavior | Consequence |
|---|---|---|---|
| dataset path | absolute path | use directly | no project-root search |
| dataset path | relative path exists | resolve it | notebook cwd supported |
| dataset path | relative missing | search upward for `pyproject.toml` | repo-relative recovery |
| dataset path | no project root | return unresolved relative path | later load may fail |
| HF loader | `datasets` missing | `ImportError` with install command | fail fast |
| HF loader | requested split absent | `KeyError` | fail fast |
| MetaQA | `kb.txt` direct missing | recursive search | archive layout tolerated |
| MetaQA | no recursive KB match | `FileNotFoundError` | fail fast |
| MetaQA KB | blank line | ignore | no object |
| MetaQA KB | not exactly 3 parts | skip | malformed fact lost |
| MetaQA QA | file missing | `FileNotFoundError` with config | fail fast |
| MetaQA QA | row without tab | skip | malformed question lost |
| MetaQA QA | empty answer segment | filter it out | answers may become empty |
| MetaQA qtype | file not found | empty list | every qtype becomes `None` |
| MetaQA qtype | shorter than QA | `None` for extra rows | retrieval unaffected |
| 2Wiki | limit absent | document limit reuses eval limit | avoids huge smoke corpus |
| 2Wiki | missing ID | generated fallback ID | stable within load order |
| 2Wiki | missing question | empty string | query may retrieve poorly |
| 2Wiki | missing answer | `answers=[""]` | metrics have weak/empty gold |
| 2Wiki | missing context subfield | empty list/dict | document can be empty |
| 2Wiki | title/sentence lengths differ | `zip` truncates longer side | trailing raw context lost |
| MultiHop corpus | URL missing | generated ID | no external identity |
| MultiHop corpus | title/body missing | join only truthy parts | empty if both absent |
| MultiHop QA | answer missing | `answers=[""]` | empty gold retained |
| MultiHop QA | evidence missing | `[]`, count 0 | no explicit evidence metric |
| document normalization | string | generated ID | supported shorthand |
| document normalization | dict field missing | fallback ID/empty text/metadata | continue |
| chunker | invalid size/overlap | `ValueError` | prevents nonprogress |
| chunker | empty text | no chunks | document not vector indexed |
| simple extractor | no entities | empty nodes/edges | possible sparse fallback |
| LLM extractor | fenced JSON | strip fences | tolerant parse |
| LLM extractor | invalid prefix/suffix | parse first-to-last braces | tolerant parse |
| LLM extractor | non-object | `ValueError` | fail fast |
| LLM relation | missing endpoint ID | skip relation | edge lost |
| LLM relation | endpoint not listed | add minimal node | graph remains valid |
| graph construction | native nodes+edges | use native graph | no text extraction |
| graph construction | one native collection empty | build from documents | partial native graph ignored |
| graph extraction | edges below threshold | replace with document chain | minimal artificial structure |
| graph store | edge endpoint absent | create minimal node | edge accepted |
| graph BFS | no seeds/depth<1 | empty neighborhood | source-only context possible |
| vector store | empty vector | error in concrete local stores | fail fast |
| vector store | dimension mismatch | `ValueError` | prevents mixed embeddings |
| NumPy cache | any required file missing | ignore cache | rebuild |
| NumPy cache | bad version/shape/JSON | ignore cache | rebuild |
| embedding cache | no texts | empty result | no delegate call |
| embedding cache | cache miss | delegate/embed/store | fresh work |
| embedding cache | duplicate missing text | embed once | restore duplicates in order |
| embedding cache | vector count mismatch | `ValueError` | fail fast |
| Ollama | timeout | translated `TimeoutError` | lower batch/increase timeout |
| Ollama | URL failure | `ConnectionError` | start/fix server |
| plain NormalRAG | no documents/chunks | early empty report | no vectors |
| plain NormalRAG | vector count mismatch | `zip` truncates silently | implementation limitation |
| GraphRAG | existing vector IDs | skip embeddings | cached count increases |
| GraphRAG | returned vector count mismatch | `ValueError` | fail fast |
| GraphRAG query | top_k `None` | configured top-k | default |
| GraphRAG query | top_k 0 | zero results | explicit disable |
| query extraction | entity ID not in graph | not a seed | fallback/vector seeds |
| capsule builder | anchor missing | return `None` | caller skips |
| capsule builder | node/edge/hop budget | stop expansion | possible recall loss |
| capsule validator | empty after repair | return `None` | caller skips |
| capsule coverage | node uncovered after fallback | `RuntimeError` | invariant failure |
| trained artifact | files missing/NumPy missing | empty vectors | fallback encoder |
| trained artifact | fingerprint/match failure | disable trained space | safe fallback |
| projector | PyTorch missing/load files absent | projector `None` | trained space disabled |
| exact capsule route | no seed memberships | `[]` | indicates stale index if seed exists |
| exact route | disconnected supergraph | region then global fill | fixed count, possible noise |
| fallback route | no capsules/limit<=0 | `[]` | no context paths/snippets |
| path search | exact seeds available | direct full graph | preferred mode |
| path search | no exact seeds | merge capsules | fallback |
| path search | merged graph empty | `[]` | no paths |
| path search | no valid seeds | anchors then first 3 nodes | heuristic start |
| path search | too many seeds | truncate to path budget | some seeds lost |
| path search | high fan-out | relation-first hard cap | bounded work |
| source snippets | node has no `text` | skip | graph-only capsule has no snippet |
| context | next block exceeds cap | stop/skip block | late evidence absent |
| update | embed disabled | mark skipped | graph only |
| update | rebuild skip | leave capsules/index unchanged | stale optimized index risk |
| update | no pipeline/index/embedding | mark appropriate skip | partial refresh |
| evaluation | no generated answer | EM/F1/boolean `None` | retrieval-only |
| evaluation | no gold evidence | evidence metrics `None` | excluded from mean |
| evaluation | corpus coverage below threshold | `RuntimeError` | invalid benchmark stopped |
| evaluation cache | refresh | execute afresh | overwrite/append new cache |
| evaluation cache | worker error | propagate after prior checkpoints | resumable partial progress |

For literal code-level coverage of every explicit branch, use
[Runtime Branch Atlas](branch-atlas.md).

