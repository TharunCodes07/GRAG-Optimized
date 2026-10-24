# MetaQA thesis

Based on the supplied Amrita thesis template: A4, 12-point text, 0.8-inch margins, and one-and-a-half line spacing. The thesis contains the template's front matter, eight chapters, a compact experimental-configuration appendix, references, and eleven editable TikZ/PGFPlots figures. All reported results concern MetaQA.

## Compile

Upload this folder's contents to Overleaf, select `mythesis.tex` as the main document, and use pdfLaTeX. Locally, run:

```powershell
latexmk -pdf -interaction=nonstopmode -halt-on-error mythesis.tex
```

The `figures/`, `data/`, and `images/` folders contain all figure sources, chart tables, and the university logo needed to compile.

## Administrative details

Edit `metadata.tex` for author names, roll numbers, guide, department, and submission date. The supplied author and guide details are already filled in. Signatures, examination date, and countersigning official remain blank.

The PDF was compiled with Tectonic 0.17.0 and visually checked. All fonts are embedded; references and citations resolve.
