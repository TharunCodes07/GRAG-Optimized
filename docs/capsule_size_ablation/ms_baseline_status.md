# MS-GraphRAG baseline: status

Separate track from the capsule-size ablation — it produces the *official
Microsoft GraphRAG* baseline (its own indexing pipeline, `graphrag==3.3.0`)
against the frozen MetaQA question splits, so the capsule study's token-12,000
context arm can be compared to the official system rather than to a re-implementation.

Committed: `src/msgraphrag/`, `scripts/{prepare,msgraphrag_bridge,benchmark_microsoft_graphrag,score_microsoft_comparison}.py`,
`scripts/complete_reports_groq.py`, `docs/microsoft_graphrag_protocol.md`
(commit 8c7a83a).

## What's done

- **Indexing pipeline complete.** Official GraphRAG index over the MetaQA KB:
  `entities.parquet`, `relationships.parquet`, `communities.json` (114 level-0
  communities), `embedding_manifest.json` (nomic-embed-text, 768-d).
  Fact-token study `fact_tokens.json` (per-fact tokens + header) underpins the
  capsule study's token-12,000 arm.
- **44 / 114 level-0 community reports written.** 5 by Gemini
  (`gemini-3.5-flash-lite`, the original run), 39 by Groq (`qwen/qwen3.8-27b`,
  the fallback after Gemini returned 503s). Same official
  `sort_context` / `COMMUNITY_REPORT_PROMPT` / `CommunityReportResponse` schema
  throughout, so all 114 share one context/prompt config.

## What's blocked and why

The Groq fallback runner (`scripts/complete_reports_groq.py`) stopped on its own
at **44/114** on Groq's **free-tier daily tokens-per-day cap** (TPD 200,000;
197,799 used at last write) — it did not complete and wrote no done marker.
Watchdog: `groq_watchdog_status.json` → `runner_stopped`, 44 reports present,
0 corrupt, 13 tagged `context_truncated` (the 4,000-token fallback communities;
auditable, not a data error).

The 70 remaining reports are **not yet generated**. Two options, in order:

1. **Gemini first** (user preference): `gemini-3.5-flash-lite` via the
   `generativelanguage.googleapis.com` REST endpoint (same path the original 5
   used). **No Gemini key is present locally** — the original 5 used a
   one-shot secure key file that was intentionally not saved. A key is required
   before Gemini can resume.
2. **Groq fallback later**: re-run `complete_reports_groq.py` (skips the 44
   existing, resumes the rest) after the daily TPD cap resets (~next UTC day),
   or with a new Groq key.

After all 114 reports exist, the remaining step is the `reports` stage of
`scripts/benchmark_microsoft_graphrag.py` (retrieval + QA on the frozen splits),
which is what finally puts the official baseline's accuracy on the same footing
as the capsule study's numbers.

## To resume Gemini (once a key is available)

The report-completion runner is model-agnostic in shape; the only Gemini-specific
gap is that `complete_reports_groq.py` hard-codes the Groq model/URL. To resume
the *remaining* 70 on Gemini instead, point a completion runner at the same
`reports/` dir + `communities.json` with the Gemini endpoint
(`https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent`,
`x-goog-api-key` header, `responseMimeType=application/json` + the
`CommunityReportResponse` JSON schema) and the same skip-existing + ungrounded
("Verdant Oasis Plaza") guard. That keeps every report on one context/prompt
config. This is a small, self-contained script change — do it after the Gemini
key is confirmed available so we don't burn the fallback.
