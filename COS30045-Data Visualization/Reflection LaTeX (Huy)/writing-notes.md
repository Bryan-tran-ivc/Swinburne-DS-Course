# Reflection writing notes (Huy)

Facts for each prompt box in main.tex, taken from git log, the Design Book (Week 13) and the KNIME workflow.
These are notes, not text to paste. Each section ends with the questions only you can answer: that part is
what the rubric marks ("why", "what I learned", "what I would change").

Word budget: the boxes add up to 2,450, too close to the 2,500 cap. Aim for about 2,200 in the body.

---

## 1. Introduction (~150)

Facts
- Your parts (Design Book, Appendix A "Contributions"): KNIME parts 6-8 (seasons, vehicles, ages with ABS
  population); charts E and F; the beds-freed calculator; the Winter, Young, What can be done and About pages;
  all Week 13 revisions to the site, workflow and book.
- Thong: KNIME parts 1-5, the eight-page shell, navigation, age picker, data loading, charts A-D, the
  "printed report" design system, the spec.
- Commits: 27 yours, 23 Thong's (git shortlog).

Only you can answer
- What did you expect from the unit in Week 1? What did you think "data visualisation" meant then?

---

## 2.1 Choosing charts for Winter and Young (~300)

Facts
- Story 3 asks RQ6: do pedestrian admissions follow a seasonal pattern other road injuries do not?
  (task: Identify).
- Chart E has two views: a seasonal cycle as an index (100 = average season) and a year x season heatmap
  with a year slider and Play.
- Why an index: it puts pedestrians and all road injuries on one scale without a second y-axis. Trade-off:
  an index does not start at zero, so a dashed line at 100 marks "average".
- Result: winter (June-August) pedestrian admissions 12% above an average season, summer 13% below; all
  road injuries slightly below average in winter. Pedestrian share higher in winter than summer in every
  year 2011-2021.
- Why the heatmap: the average hides the years; the heatmap lets the reader check winter is high every
  year, not just on average.
- Alternative you dropped: monthly data (Round 2 review: "monthly data did not fit the winter response",
  so months became seasons).
- Chart F (Young): rows of 100 people with an all-ages line (after Stand-up 3); before that, waffles of
  squares that were "hard to compare" across age groups (your own Week 13 review).

Lecture links to name
- Chart selection by task (Identify / Compare), Munzner-style what-why-how.
- Encoding: position on a common scale beats colour or area for comparison (why the cycle view, not a
  coloured map, carries the main claim).

Only you can answer
- Which did you try first? Did you sketch anything else (a bar per season, a line per year)?
- Did the index confuse you or Thong at first? Would a plain reader understand "index 112"?

---

## 2.2 Squares to pictograms (~300)

Facts
- Stand-up 3 (tutor, Round 8 in the book): replace the squares with a bed symbol so readers understand
  them at once; add a before/after transition for each solution; emphasise the data the reader should see.
- Your own review added: squares did not look like what they counted (beds, people); nothing told the
  reader where to look first.
- Changes: 62 beds on Home drawn as bed pictograms (old-fig-12 vs site-home-ward); chart F redrawn as
  people (old-fig-18 vs site-chart-f-people). Commit 9ded44e, 1 Dec.

Concept to discuss
- Unit charts / isotype: a pictogram is decoded by recognition, a square has to be read via the legend.
- Trade-off: a pictogram is wider and less precise for partial units (what happens to 0.4 of a bed?); more
  ink per mark; harder to fit on a phone.

Only you can answer
- What did you think when the tutor said it? Did you agree straight away?
- Did anything get worse after the change (space, partial units, mobile)?

---

## 2.3 Emphasis, colour, accessibility (~250)

Facts
- Colour rule kept site-wide (from Stand-up 2 response): orange = bed days / days per case (Part A),
  blue = cases (Part B).
- Round 6: original orange and blue were too light for text (orange 3.1:1); darker versions now pass 4.5:1.
- Round 9: grey on the guess cards was 3.0:1, darkened.
- Heatmap labels: axe-core could not test SVG text; measuring in the browser found chart E heatmap labels
  at 3.4:1 on mid-blue cells (WCAG asks 4.5:1). Fix: each label picks white or black, whichever contrasts
  more. Commit e888776, 2 Dec.
- Week 13 tests: axe-core 4.10.2, 0 violations on 8 pages; 200% zoom OK; colour-vision check, smallest
  difference 21.8.
- Emphasis: the data each chart is about in colour, the rest faded (pre-attentive processing; tutor asked
  for it at Stand-up 3).

Only you can answer
- Lesson: automated tools said "0 violations" yet a real failure was there. What does that teach you?
- What would you do differently (pick colours with contrast in mind from the start?)

---

## 2.4 Interaction and the reader (~250)

Facts
- Guess first: the reader guesses the bed-day share before being told (Home, and before each story).
- Before/after slider: each story's "What can be done" with a before photo and an after photo, dragged
  with a divider (tutor's Stand-up 3 request for a "before-and-after transition").
- Beds-freed calculator: its own page; the ward drawn as a unit chart.
- Chart E: toggle Average seasons | Year by year, series buttons, year slider and Play.
- Shneiderman's mantra discussed in the book (Round 9).

Only you can answer
- Which reader question does each answer? (e.g. calculator: "what would change if...?")
- Which one was not worth it or harder to use than expected? (Play button? slider on a phone?)
- Honest limit: no usability sessions with real users yet, so you cannot claim readers liked any of these.

---

## 3.1 KNIME parts 6-8 (~300)

Facts
- Parts 6-8: 48 nodes (parts 1-5: 34). Built for Stand-up 2. Final workflow 114 nodes.
- Part 6 (winter): Rule Engine maps month to season (southern hemisphere: summer = Dec-Feb). Seasons are
  kept inside one calendar year, so each year's summer combines its Jan, Feb and Dec. Second branch keeps
  2011-2019 (before COVID changed travel), adds pedestrian share and seasonal index.
  Outputs season_by_year.csv, season_2011_2019.csv.
- Part 7 (vehicle): pedestrians 2016-2021 (4,371 rows), starting 2016 because of the July 2015 bed-day
  counting change. GroupBy by counterparty, bed days per case, shares of cases and bed days. Second file
  by age x vehicle checks the vehicle effect is not an age effect. Groups under 20 cases dropped.
- Part 8 (age): second Excel Reader for ABS Table 59, June 2021 row; seven Expression nodes sum single
  years into BITRE's seven age groups; check total 25,685,412. Joiner adds population; rates per 100,000,
  pedestrian share, bed days per case. Output age_story_2021.csv.
- Round 7: the site was still loading CSVs from a Python script; switched to the KNIME outputs; every
  number on the 8 pages compared before and after, none changed. KNIME files are byte-identical to
  the repo's data folder.
- Round 9: nodes had no labels and frames overlapped; every node labelled, 8 frames re-laid out.
- The GenAI appendix says Claude generated and configured KNIME nodes, which were executed in KNIME.
  Be honest about this here: your part was deciding the rules (season mapping, the 2016 start, the
  age sums) and checking the outputs.

Only you can answer
- Which part was hardest? What went wrong first (a season split across years? an age sum off)?
- How did you check the numbers? (the 25,685,412 total; comparing with the Python files)
- What did the July 2015 change teach you about trusting a time series?

---

## 3.2 Programming the charts in D3 (~300)

Pick ONE problem and tell it step by step. Candidates with evidence:
- Labels colliding at phone and tablet widths (Round 4) -> drawing charts at the container width.
- Heatmap label contrast (above): measure, see 3.4:1, change rule from "white below a fixed lightness" to
  "white or black by contrast", re-run the 16-view check.
- Switching data source from Python CSVs to KNIME CSVs without changing any number.
- Repo restructure on 30 Nov: styles, scripts, fonts and D3 moved into assets/, chart scripts grouped in
  assets/js/charts/ (d4c0689, b1b876e); your charts E, F and the calculator are in huy-stories.js.

Only you can answer
- What did you try first that did not work? How long did it take? What would you do from the start next time?

---

## 3.3 Teamwork and version control (~150)

Facts
- Branches Huy, Thong, dev, main; pull requests #14-#20; merge flow Huy -> dev -> main.
- You merged Thong's PR #14. Thong put your prototype stylesheet and markup on every page (3d04318,
  26 Nov), then redesigned every page as a "printed report" (2f3a2a5, 29 Nov).
- GitHub Desktop stashes uncommitted changes when switching branches (there is still a stash on Huy now).
- The duplicate-commit and force-push episode in the skeleton prompt: no trace in the current history,
  so write it only from your own memory.

Only you can answer
- What went badly, honestly? What did you learn about working on branches?

---

## 4. Use of generative AI (~250)

Facts (from Design Book Appendix A)
- Codex: first draft, summarising the BITRE workbook, prose and sketches, first extraction script.
- Claude: checked figures against raw data, exploratory charts, generated KNIME nodes, LaTeX typesetting.
- Claude Code (Week 13): from your prompts, pictograms, emphasis colours, What can be done + slider,
  photos, nav font, rubric review, LaTeX rebuild, draw.io diagrams, axe-core/zoom/colour checks.
- Where AI was wrong: first photos not relevant or sharp, one black and white, two in Story 2 did not show
  the problem; a hand-drawn-style wireframe that looked unprofessional; AI declarations put in code headers,
  which the tutor said should not be there (Round 10).
- What you decided: what to change (from tutor and your own page-by-page review), which photos to accept,
  and you tested every change.

Important
- The skeleton ends this section with "this reflection itself was written without AI". If you use these
  notes, change it to something true, e.g. "AI helped me collect facts from my commits and the Design Book
  for this reflection; the text is my own."
- A lot of the Week 13 code was produced by AI from your prompts. Saying so plainly, and showing what
  you judged and checked, scores better than leaving it vague (rubric: "inappropriate AI use" is the
  Unsatisfactory band).

Only you can answer
- One time AI saved you real time, one time it cost you time. How did you know its output was wrong?

---

## 5. Lessons (~200)

Possible lessons tied to moments (pick 2-3 that are true for you)
- A chart needs one answer: the tutor's Stand-up 1 comment that the story offered no solution.
- Marks should look like what they count: squares to beds.
- "0 violations" is not "accessible": the 3.4:1 heatmap labels.
- A pipeline you can show beats one you trust: moving from Python CSVs to KNIME outputs.

Gaps to admit
- No usability sessions with real users yet; do not claim results.
- Safari and Firefox not tested.

---

## Figures already in figures/

Each needs YOUR annotation (arrows or numbered callouts saying what changed and why): the rubric's
Excellent band asks for "annotated screenshots/sketches". Plain screenshots only reach Good.
- site-chart-e-cycle.png, site-chart-e-heatmap.png (Winter)
- old-fig-18.png -> site-chart-f-people.png (squares to people)
- old-fig-12.png -> site-home-ward.png (62 beds)
- site-slider-story1.jpg, site-calculator.png (interactions)
- fig02-knime-screenshot.png (mark parts 6-8)
- unused so far: site-chart-d-days.png, site-chart-f-rate.png, diagram-wireframes.png
