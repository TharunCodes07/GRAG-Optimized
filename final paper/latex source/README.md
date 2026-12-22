# CapsulePath IEEE manuscript

Eight-page target, IEEE conference format, with five explicit author placeholders.
This version supersedes the earlier experimental paper's results without altering it.

Build with `tectonic -X compile main.tex --keep-logs` or `latexmk -pdf main.tex`.
On Overleaf, upload the ZIP, select `main.tex`, and use pdfLaTeX.
The source includes editable TikZ figures, generated tables, bibliography, and
a small machine-readable evidence ledger. No API keys, datasets, model weights,
or private local absolute paths belong in the distributable source archive.

The generated table files are included, so compiling requires no experimental
caches or Python installation. Regenerating tables with `evidence/build_tables.py`
requires NumPy and the original repository's frozen `.worktrees/laya-final`
experiment caches. The ledger preserves their relative names and SHA-256 hashes.
`evidence/protocol_and_sources.md` explains the result panels and reference sources.

The experiments evaluate explicit retrieved evidence using a shared frozen
relation planner and symbolic reader. Microsoft rows are explicitly indexed
BFS extensions of GraphRAG 3.3.0, not native generated-answer measurements.
The additional 500-question cohort is disjoint from documented history only.

Replace the five names and affiliation placeholders and apply the eventual
venue's author, page-limit, and disclosure requirements before submission.
