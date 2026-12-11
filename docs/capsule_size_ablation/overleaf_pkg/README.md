# Overleaf Setup Instructions

1. Create a new project in Overleaf (Blank Project).
2. Upload `ieee_paper.tex`.
3. In **Menu → Settings**, set **Compiler** to **pdflatex** (not XeLaTeX).
4. In **Menu → Project → Settings → Packages**, ensure these are enabled (most come preinstalled on Overleaf):
   - `pgfplots` (Compatibility 1.18)
   - `tikz` with libraries `arrows.meta`, `positioning`, `shapes.geometric`, `calc`, `fit`, `backgrounds`, `decorations.pathreplacing`
   - `booktabs`, `multirow`, `colortbl`
   - `IEEEtran`
   - `hyperref`
5. Set **Main document** to `ieee_paper.tex`.
6. Click **Recompile**.

All figures are inline TikZ — no external image files needed.

# Paper Structure
- Figure 1: Capsule structure with overlapping subgraphs
- Figure 2: End-to-end pipeline (offline + online)
- Figure 3: Hop-wise F1 bar chart with MS baseline line
- Figure 4: Capsule ablation bar chart (h4/h5/h6 + 12k/24k/32k/48k)
- Figure 5: Latency breakdown and p50 comparison
