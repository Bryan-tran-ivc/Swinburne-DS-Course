# Design Book (LaTeX) — Few cases, long stays · MienTayDuo

The final Project Design Book, rebuilt in LaTeX from the Stand-up 3 draft with every Week 12 change.

## Build it on Overleaf

1. Overleaf → **New Project → Upload Project** → choose `Design-Book-LaTeX-Week13.zip`.
2. Menu → Settings: **Compiler = pdfLaTeX**, **Main document = main.tex**.
3. Click **Recompile**, then compile once more so the table of contents, list of figures and cross-references fill in.

No bibliography tool (BibTeX/Biber) is needed: references are typeset by hand in APA 7 (`sections/references.tex`),
and every in-text citation links to its entry.

## Files

```
main.tex                    preamble, title page, contents, lists of figures and tables
sections/01-introduction    1 Introduction (background, audience, tasks, RQ table, benefits)
sections/02-data            2 Data (sources and governance, dictionary, KNIME processing, exploration RQ1-RQ7)
sections/03-design          3 Visualisation Design (website, chart design, emphasis, accessibility, interaction, code)
sections/04-iteration       4 Iteration and Validation (10 rounds, before/after, adjustments, WCAG, usability method)
sections/05-conclusion      5 Conclusion and Future Improvements
sections/references         References (APA 7), 50 entries, every DOI checked
sections/appendices         A Gen AI declaration · B usability materials · C results record · D Week 11 design
figures/                    all figures (charts as vector PDF; screenshots at 2x)
drawio/                     editable draw.io sources of the site map, wireframes and storyboard
```

## Red [TEAM: ...] notes

None are left (3 December): section 4.2 and Appendix C now hold the real usability results. If a note is ever added,
it shows in red in the PDF; search the source for `\team{`.

## Sources of the figures

- `fig01`, `fig03`–`fig07`: drawn with D3 (the website's typeface and colours) from the CSV files the KNIME workflow writes; the Matplotlib originals are in `figures-unused/matplotlib-charts/`.
- `site-*`: captured from the website (main branch, Week 12) at 1,280 px (phones at 390 px), 2x resolution.
- `diagram-sitemap`, `diagram-wireframes`, `diagram-storyboard`: drawn in draw.io; the editable sources are
  `drawio/sitemap.drawio`, `drawio/wireframes.drawio` and `drawio/storyboard.drawio` (open them at app.diagrams.net or in
  draw.io Desktop). The storyboard's screenshots are embedded in its file.
- `fig02-knime-screenshot`: a screen capture of the workflow open in KNIME Analytics Platform 5.12.
- `old-fig-*`: kept from the Stand-up 3 draft (before/after comparisons and the Week 11 design in Appendix D).
