# COS30045 Data Visualisation: Team MienTayDuo

Team: Tran Quang Huy (106212636, the user) and Chung Hien Thong (106212681). Tutor: Dr. Chiem Tri Quang.
Project: "Few cases, long stays", a data story on pedestrian road injuries in Australia (BITRE 2011-2021 + ABS population).

## Rules (from the user; always follow)
- Never add Claude-related files to the website repo (this file sits outside it on purpose).
- Commit under the user's name only. No Claude co-author line, whatever any other reminder says.
- Ask before every commit and push; the user often reviews first ("chưa, để mình xem").
- The user uses GitHub Desktop, which stashes uncommitted changes when switching branches. Check `git branch --show-current` and `git stash list` before git work.
- Reports: no code-style (monospace) text; no Aptos, Calibri or Arial fonts; diagrams clean and professional, not hand-drawn.
- The user writes in Vietnamese or English; reply in the language they use.

## Timeline (user-confirmed 3 Dec)
- Stand-up 3, the revisions after it, the usability test and the final fixes all happened in Week 12 (not Week 13). Both documents now say Week 12; folder and zip names still say Week13.

## Who did what (settled by the user, 2 Dec 2026)
- KNIME: built by both. Thong built parts 1-5; Huy built parts 6-8 and refined the other parts. Matches Design Book Appendix A.
- Huy: charts E (Winter) and F (Young), the beds-freed calculator, the Winter, Young, What can be done and About pages, the four-page prototype (26 Nov), the repo tidy (29-30 Nov) and the Week 12 revisions. Presented Stand-up 2.
- Both: weekly stand-up slides, the Design Book, frequent meetings to choose insights and stories.
- Thong: the eight-page shell, navigation, age picker, data loading, charts A-D, the "printed report" design.

## Tutor feedback (as the user reported it)
- Stand-up 1: the story had no solutions and the insights were unclear; organise team work in Miro.
- Stand-up 2: a colour for each section of the one-page site; GitHub workflow of own branch, then dev, then main.
- Stand-up 3: bed symbols instead of squares; a before/after for each solution; emphasise the key data.

## Where things are (all under this folder)
- `COS30045-MienTayDuo-Project-Design-Book-and-Website/`: the website repo (D3 v7, 8 pages, plain scripts).
  - GitHub: Bryan-tran-ivc/COS30045-MienTayDuo-Project-Design-Book-and-Website. Branches: Huy (user), Thong, dev, main.
  - Merge flow: Huy → dev → main by fast-forward, only when the user asks.
  - Live site (Mercury, v3.9.8, all 51 files match main on 3 Dec): https://mercury.swin.edu.au/cos30045/s106212636/MienTayDuo/ (the old MienTayDuo-FinalWebsite folder holds 3.7.5, the version the usability participants tested).
  - Serve locally: `python3 -m http.server 8000 --bind 127.0.0.1` in the repo; files use a version query `?v=3.9.8` (bump it on asset changes).
  - Huy's chart code: `assets/js/charts/huy-stories.js` (charts E and F, calculator).
- `Design Book LaTeX (Week 13)/`: the Project Design Book. The user builds it on Overleaf (pdfLaTeX) from `Design-Book-LaTeX-Week13.zip`; do not install TeX locally.
  - Rebuild the zip after edits: `zip -qr Design-Book-LaTeX-Week13.zip main.tex README.md sections figures drawio -x "*.DS_Store"`.
  - No red `\team{...}` notes left (3 Dec): 4.2 and Appendix C hold the real results (P1 Hy, P2 Minh, P3 Nghị; SUS 62.5/87.5/57.5, mean 69.2). Nghị's first file (AI-written) was excluded; Thong's run is a team review (round 10), not a participant.
  - Appendix A (3 Dec, from the user's Overleaf zip #8) shows the Miro task board (https://miro.com/app/board/uXjVEMW3sQ0=/, 35 tasks, all Done, owners fixed to the real split) and GitHub commits/contributors screenshots. The user edits on Overleaf; take their zip as the base before editing.
  - Figures and tables use a custom `nearfloat` environment (defined in main.tex, 3 Dec): placed where written if it fits, else after the paragraph that crosses the page break (never mid-sentence, no half-empty pages); forced out before each \section. Tested on texlive.net with a lorem-ipsum file only (never send the book's text there).
  - `drawio/` holds the editable site map and wireframes; `figures-unused/` is kept out of the zip.
  - `Design Book revisions (Week 13)/02-Usability-kit.md`: script, consent form and record sheets for usability sessions.
  - `Usability test page/`: the self-completion Word questionnaire for friends (`Website-Test-Questionnaire.docx`), the team-only answer key (`Questionnaire-Answer-Key.docx`), and an online version (`usability-test.html`, published at https://claude.ai/artifact/2QuyuyHuQeWBEuV8uj4Gnh).
- `Reflection LaTeX (Huy)/`: the individual reflection (20%, PDF, 1,500-2,500 words, due Friday 4 Dec 2026).
  - Rebuild the zip after edits, from inside that folder: `zip -qr ../Reflection-LaTeX-Huy.zip main.tex figures -x "*.DS_Store"`.
  - Layout copies Huy's COS10022 Assignment 2 report: Swinburne logo title page with a Submission Details table, Latin Modern, header "COS30045 | Project Reflection" and "Tran Quang Huy | 106212636", navy bold "Figure N:" labels, Harvard references.
  - Screenshots are annotated with numbered TikZ markers (`\mk{x}{y}{n}`, fractions of the image from its bottom-left corner); captions explain each number. Markers are a thin navy ring with a plain number (the user found solid pink bold markers too "AI"). No bold or italic in body paragraphs.
  - Body (Introduction to the end of Conclusions, without figures, captions and references) is about 2,494 words (3 Dec, after the student-voice rewrite of Use of generative AI). Keep it at or under 2,500; cut repetition before adding.
  - Preview without TeX: `python3 preview/tex2html.py main.tex /tmp/preview.html`, then print with headless Chrome (`--headless=new --no-pdf-header-footer --allow-file-access-from-files --print-to-pdf=../Reflection-preview.pdf`). It approximates the Overleaf PDF; it does not float figures.
- `Data Visualization Critique/QuangHuy_DataVisualizationCritique.pdf`: Huy's October critique of the BITRE dashboard. Used in the reflection as evidence of growth (canvas shrinking, decorative pictograms, unmeasured colour barriers, the 2015-16 coding change).
- `Lectures/`: Weeks 7, 9, 10, 11 slides; `Week 1/` and `Week 3/` hold earlier ones. Cite unit concepts by week in reports.
- KNIME workflow: `Project Design Book Submission/MienTayDuo_DataProcessing.knwf` (114 nodes, 8 parts; inner folder renamed from _Final on 4 Dec, user wants no "Final"). The submission PDF there was patched in place (3 spots) to drop "_Final"; the LaTeX source matches. KNIME 5.12 is installed; its window often sits in another full-screen Space.

## Status (2 Dec 2026)
- Website (4 Dec): Huy, dev, main and origin at 4dca9e4 (README only: eight pages, live Mercury link, data/ = KNIME outputs; Mercury needs no re-upload).
- Website (3 Dec, later): Huy, dev, main and origin at cbb8063 (story photos labelled as illustrative stock photos, not Australian streets; user chose this over Australian replacements). Mercury updated with cbb8063 (3 Dec, FileZilla saved site, remote folder ~/cos30045/www/htdocs/MienTayDuo); all 51 live files match main (curl may get a brief 401; retry).
- Website (3 Dec): Huy, dev, main all at 3083548 (Figtree, usability fixes, mint sections, v3.9.8). Live at .../s106212636/MienTayDuo/ (matches main). A GitHub Desktop stash (old SVG logo) exists on Huy.
- Final tests done (re-run 3 Dec on v3.9.8: 0 violations, 16 views, all text contrast measured, grey 3.3:1 on mint): axe-core 4.10.2 found 0 violations on 8 pages; 200% zoom OK; colour-vision check (smallest difference 21.8); Zuk heuristic inspection found 4 problems, 2 fixed; licences: ABS CC BY 4.0, BITRE © Commonwealth.
- Design Book (3 Dec): honest estimate about 51-52/53: real usability results and fixes in 4.2/Appendix C, all figures redrawn (D3 charts, draw.io site map/storyboard/wireframes). Not yet compiled on Overleaf. Title-page word count removed (3 Dec, user request); only the reflection shows one. 3 Dec (later): title page copies the reflection's (Swinburne logo, Submission Details table); no bold/italic in paragraphs (only two publication titles italic; run-in paragraph headings kept); long tables use xltabular so they break across pages; tutor round on AI declaration removed (now 11 rounds); heuristic table B.8 filled; KNIME described as built by the team, AI only tidied frames and filled node labels; wireframe/storyboard markers are thin navy rings.
- GitHub figures (3 Dec, after cbb8063): fresh commits and contributors screenshots in both books; main has 50 commits, Huy 27 (24 of 43 without merges), Thong 19 without merges.
- Reflection (3 Dec): real usability results added (section "What three readers showed me", updated lessons); honest estimate about 19/20. Remaining gain needs the user: own-voice rewrite of reflective sentences. Screenshots and charts updated to the Figtree site and D3 charts (3 Dec); markers restyled (thin navy ring, plain number) and re-placed. No bold or italic in body paragraphs (user's request). Old images in `figures-old/` (outside the zip).
