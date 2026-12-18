---
title: "Design Book revisions for the final submission (Week 13)"
subtitle: "Few cases, long stays · Team MienTayDuo · ready-to-paste text, section by section"
---

# How to use this file

Each item names the place in the Stand-up 3 draft (page, section, table or figure), then gives the new text. Text in
`[TEAM: …]` is something only you can supply (the tutor's comments, your usability results, your own
contributions). Nothing in this file reports a usability result: those must come from your sessions.

New figures are in `figures/` (PNG, 2× resolution). File names start with the figure they replace.

Priority, highest mark impact first:

1. **Section 4.2 and Appendix C:** run the five sessions and report results (Iteration and Validation, 5 marks).
2. **Section 5 (missing):** the template requires *Conclusion and Future Improvements*; the draft has none.
3. **Sections 3.1 to 3.4:** bring the text and figures in line with the site as built in Week 13.
4. **Table 17:** fill the two `[To be added]` cells and add rounds 8 and 9.
5. **References and Appendix A:** add the new sources, the photos and the Week 13 GenAI use.

---

# Title page (page 1)

Replace the second line and the two link lines:

> COS30045 Data Visualisation
> **Project Design Book**
> Few cases, long stays
> Pedestrian road injuries and the hidden hospital burden in Australia
> …
> GitHub: https://github.com/Bryan-tran-ivc/COS30045-MienTayDuo-Project-Design-Book-and-Website
> Website (Mercury): http://mercury.swin.edu.au/cos30045/s106212681/`[TEAM: folder]`/index.html
> Word count: `[TEAM: recount after the edits]` (main text and tables; excluding references and appendices)

Also change the running header on every page from "Project Design Book – Stand-up 3" to "Project Design Book".

---

# 2.1 Data Source and Governance (pages 2–3)

**Table 2, BITRE state and territory workbook row, "Role" column.** Replace "Planned check (not yet in KNIME)" with:

> Reviewed, not used. Its 6-monthly counts with suppressed small cells ("n.p.") cannot be reconciled with the monthly
> national file, and the story is national.

**Security, privacy and ethics.** Replace "Licence terms will be confirmed on each release page before final
submission." with:

> BITRE and ABS release these data under `[TEAM: copy the licence named on each release page, e.g. Creative Commons
> Attribution 4.0 International]`; both are credited in the references and on the website's About page. The website's
> photographs are used under the Unsplash License and credited where they appear.

**Reference URL.** The BITRE page now redirects to `https://www.bitre.gov.au/resource/road-safety/hospitalised-injury`;
use that address in the BITRE (2023a) reference.

---

# 2.3 Data Processing: KNIME workflow (pages 5–6)

Replace the workflow name and add one sentence after "Each part has an annotation that states what it does and how its
results should be read.":

> All of the processing above is built in one KNIME workflow, MienTayDuo_DataProcessing_Final, in KNIME Analytics
> Platform 5.12 (KNIME AG, n.d.). … Each part has an annotation that states what it does and how its results should be
> read, **and every one of the 114 nodes carries a short label under its icon (for example "Keep Traffic rows (86,140
> rows)", "Bed-day share without deaths (%)", "Write age_story_2021.csv") and a description that states its purpose,
> so the workflow can be read node by node without opening any configuration.**

Retake **Figure 2** in KNIME after opening `MienTayDuo_DataProcessing_Final.knwf`, so the node labels show.

---

# 3.1 Website Design (pages 13–17)

**Table 11, row 1 (Home).** Replace "62 beds as 62 squares" and "drawn in three panels" with:

> 62 beds drawn as 62 bed pictograms, each with a patient in it; a guess at the bed-day share; two colour fields sized to
> 5.9% and 11.4%; "Where do the 62 beds come from?" in three panels (people as person figures, days as squares, beds as
> bed pictograms); the age picker and the four stories

**Table 11, rows 3–6 (stories).** Add to the end of each "Headline and content" cell:

> … ; a scene photograph (stories 2–4); "What can be done" with sources and a before-and-after photo comparison

**Paragraph before Table 12 ("Each story ends with a closing block …").** Replace it with:

> Each story ends with the same closing block, "What can be done": two or three measures, each linked to its source,
> and a before-and-after photo comparison of a street without and with the measure. Table 12 shows the message of each
> story and the response it points to; the responses come from road-safety research, not from the BITRE data.

**Table 12, rows 3 and 4.** Replace the "What can be done" and "Source" cells:

| Part | What can be done | Source |
|---|---|---|
| 1. Older people | Longer walk phases and countdown timers; refuge islands on wide roads; pedestrian detection and awareness for drivers and older people | Western et al. (2025); Federal Highway Administration (n.d.) |
| 3. Winter | Lighting at crossings; headlights on earlier once daylight saving ends; campaigns timed for autumn and winter, with lighting and design | Beyer and Ker (2009); RAA (2025); Phillips et al. (2011) |
| 4. Children and young people | 40 km/h school zones and lower residential limits; footpaths and supervised crossings on routes to school; phone-distraction messages for teenagers and young adults | Hussain et al. (2019); Australian Government (2021); Simmons et al. (2020); Phillips et al. (2011) |

**Wireframes (Figure 9).** In the Home wireframe change "one orange square per bed (unit chart)" to "one bed pictogram
per bed (unit chart)" and "1 how many people (blue squares)" to "1 how many people (person figures)". In the story
template change box 12 to "closing block: What can be done (cols 1–4) · measures with linked sources (cols 5–11) ·
before/after photo comparison (full width)", and add a box between 5 and 6: "scene photograph (stories 2–4)".

**Figure 11 (phone).** Replace with `fig-11a-phone-home.png` and `fig-11b-phone-chart-f.png`.

---

# 3.2 Visualisation Design (pages 18–23)

**Table 13, row F.** Replace the chart and the reasoning:

> **F · RQ7 · Rows of 100 people, switching to bars.** One row of 100 person figures per age group stands for 100 of
> that group's road-injury admissions; the pedestrians stand first, in blue. Rows share one length, so "17 in 100" for
> children aged 0–7 is compared with "6 in 100" for all ages by position along a common scale, and a dashed line through
> every row marks the all-ages count. This replaced eight 10 × 10 waffles (Week 12), which made the reader compare
> areas across eight separate squares and gave no common baseline. The rate view keeps bars, because a rate per 100,000
> is not a part of a whole.

**Paragraph after Table 13 ("Four further pictures …").** Replace with:

> Four further pictures are drawn from the data rather than decorated (Figure 12): the 62 beds as a unit chart of 62
> bed pictograms; the three-panel figure on Home (one person figure per 20 admissions, one square per day of stay, then
> the beds); the answer bars of each guess; and the calculator's ward, in which every bed freed by the chosen cut is
> drawn as the same bed without its patient, in grey. Pictograms that look like what they count (Haroz et al., 2015)
> make an abstract rate countable ("62 beds, full every day"), which suits the secondary audience; each pictogram
> still stands for exactly one unit, so the count is unchanged.

> **Optional reference to add if you keep the Haroz sentence:** Haroz, S., Kosara, R., & Franconeri, S. L. (2015).
> ISOTYPE visualization: Working memory, performance, and engagement with pictographs. In *Proceedings of the 33rd
> Annual ACM Conference on Human Factors in Computing Systems* (pp. 1191–1200). ACM.
> https://doi.org/10.1145/2702123.2702275 (verified: resolves to this paper, pages 1191–1200)

**Figure 12.** Replace with `fig-12a-home-hero-beds.png`, `fig-12b-home-where-beds-come-from.png` and
`fig-12c-calculator-ward.png`.

**Visual encoding, first paragraph.** Delete "and colour is the only use of colour on the site: the page itself is
black, white and a light warm grey." Replace with:

> One colour rule runs through the whole site; apart from the story photographs, the page itself is black, white and a
> light warm grey.

**New paragraph after the three colour bullets ("Blue … Orange … Grey …"):**

> **Emphasis.** Each chart shows first the data the story is about, using a pre-attentive difference in colour
> (Knaflic, 2015; Cairo, 2012): that data keeps its full ink and everything else steps back to a light grey or a pale
> tint of the same hue. Chart B draws the lines of people aged 65 and over as thick orange lines and the other age
> groups as thin pale grey lines; chart C keeps the highest age group (75+) in orange and the others in grey; chart D
> keeps the two longest stays (trucks or buses, and trains) in orange, and in its share view fades every vehicle except
> trucks and buses; chart E puts a pale band behind winter and enlarges the two winter points; chart F keeps the
> pedestrians aged 0–7 (and the reader's own age group) in full blue and the other ages in a pale blue, and in its rate
> view keeps only the highest rate in blue. The fading never removes data: every faded mark keeps its value as text in
> dark grey, and the legend names both the emphasised and the faded marks.

**Colour and accessibility paragraph.** Replace the grey figures:

> … the contrast ratios are 6.8:1 for blue, 4.8:1 for orange and 3.7:1 for grey (darkened in Week 13 from #858c90 to
> #7f868a so that it also passes 3:1, at 3.2:1, on the light grey of the guess cards) …

and add:

> The faded marks introduced for emphasis are deliberately below 3:1 against white (1.4:1 to 1.9:1). WCAG 2.1 asks
> for 3:1 only for graphics *required* to understand the content (W3C, 2018); here every faded mark also carries its
> value as text at 7.5:1, and emphasised and faded marks differ from each other by at least 3:1 (orange against faded
> grey 3.0:1, blue against pale blue 3.6:1, blue against faded grey 4.3:1), so the emphasis itself is not carried by
> hue alone.

`[TEAM: re-run your CAM02-UCS colour-vision check with the new grey #7f868a and the faded colours #cfcdc7 and #a9bedc,
and replace "23.6" with the new smallest difference.]`

**Typefaces sentence.** Replace "Text is set in two open-licence typefaces stored with the site, Young Serif for
headings and Source Serif 4 for text, so the site looks the same offline and on Mercury." with:

> Headings and text use two open-licence typefaces stored with the site, Young Serif and Source Serif 4. The navigation
> uses Nunito (Adams, n.d.), a rounded sans-serif chosen in Week 13 because readers found the serif menu formal; it is
> loaded from Google Fonts and falls back to the system's sans-serif when offline.

**New paragraph after "Annotations and tooltips":**

> **Photographs.** Photographs appear only where they carry part of the story: a scene photograph opens stories 2–4
> (a heavy truck sharing a road with people on foot, a wet street at night, a child on a zebra crossing), and each story's closing block
> pairs a street without a measure and a street with it. They are never used to show data. Each has alt text that
> describes what it shows, a caption, and a credit linked to its source page; all are high-resolution, colour
> photographs from Unsplash, stored with the site (Section 3.4).

**Figures 14–18.** Replace with the new captures:

| Figure | New file | New caption |
|---|---|---|
| 14 | `fig-14-chart-b-slope-emphasis.png` | Chart B: the lines of people aged 65 and over are emphasised in orange; the other age groups step back to grey. |
| 15 | `fig-15-chart-c-highest-emphasis.png` | Chart C: the highest age group (75+) keeps its colour; the others are grey. |
| 16 | `fig-16a-chart-d-days-per-case.png`, `fig-16b-chart-d-share.png` | Chart D: the two longest stays in orange (left); trucks and buses in full colour in the share view (right). |
| 17 | `fig-17a-chart-e-winter-band.png` (keep the old heatmap capture on the right) | Chart E: a band and larger points mark winter in the seasonal cycle (left); the heatmap (right). |
| 18 | `fig-18a-chart-f-people-rows.png`, `fig-18b-chart-f-rate-emphasis.png` | Chart F: 100 road-injury admissions per age group as person figures (left); the rate view with the highest rate emphasised (right). |
| New | `fig-new-slider-story1.png` | The before-and-after comparison at the end of Story 1. |

---

# 3.3 Interaction Design (pages 23–25)

**New paragraph before Table 14:**

> The interactions follow Shneiderman's (1996) mantra, "overview first, zoom and filter, then details on demand",
> within each page rather than across a dashboard. The overview is the page opening and the chart's first state, which
> already shows the finding. Filtering is limited to the one or two choices that answer the reader's next question
> (measure, order, age group, view) instead of a filter for every variable. Details on demand are the tooltips, the
> reading box and the "Show data table" button. The before-and-after comparison adds direct manipulation: the reader
> drags the divider and sees the change continuously.

**Table 14, new rows:**

| Where | Method | Expected user behaviour | System response | Supports |
|---|---|---|---|---|
| Stories 1–4, closing block | Drag the divider across the photo, or focus it and press the arrow keys | Compares a street without and with the measure | The "before" photo is cut at the divider: left shows more of "after", right more of "before"; the slider's value says how much of each is showing | Responses |
| All charts | Move the pointer from a mark onto its tooltip | Wants to read or copy the exact value | The tooltip waits 300 ms after the pointer leaves the mark and stays while hovered; Escape closes it (WCAG 1.4.13) | Access |

---

# 3.4 Implementation (pages 25–27)

**First paragraph, last sentence about branches.** Replace with:

> … where each member works on their own branch and merges into dev, and dev into main, through pull requests; the final
> Week 13 release was merged by fast-forward after the team reviewed it.

**Table 16, new rows:**

| File | Job |
|---|---|
| assets/img/photos/ | The eleven story photographs (Unsplash License), 1,800 to 2,400 pixels wide, stored with the site so it does not depend on another server |
| assets/js/helpers.js (added) | The bed, empty-bed and person pictograms as one hidden SVG sprite per page, drawn with `<use>`; the hoverable tooltip |
| assets/js/interactions.js (added) | The before-and-after comparison: pointer dragging and the keyboard range input |

**Comments paragraph.** Replace with:

> Every JavaScript, CSS and HTML file starts with a header comment that gives its name, purpose and project; blocks are
> commented with the reason for them, and accessibility code is marked with A11Y comments so it can be found. The README
> explains how to run, test and deploy the site. As the tutor directed, the use of generative AI is declared in this
> book (Appendix A) rather than in the code.

---

# 4.1 Testing and Refinements (pages 27–34)

**Table 17, round 3 and round 4 cells.** Replace both `[To be added …]` cells with what actually happened:
`[TEAM: the tutor's comments at Stand-up 2 and the change each led to]`. If there were no comments, delete the round
and renumber.

**Table 17, new rows:**

| Round | Source of feedback | What it found | What changed |
|---|---|---|---|
| 8. Team review of the built site (Week 13) | Huy's review of the eight-page site, page by page | Squares did not look like what they counted (beds, people); the age-group waffles were hard to compare; nothing told the reader where to look first in a chart; two stories ended with "What the data can say" instead of a response; the navigation font felt formal | Beds and people drawn as pictograms (Figure 12); chart F redrawn as rows of 100 people with an all-ages line (Figure 18); the data each chart is about emphasised in colour and the rest faded (Section 3.2); every story ends with "What can be done", with sources and a before-and-after photo comparison; credited photographs; Nunito for the navigation |
| 9. Rubric and lecture review (Week 13) | Review of the draft against the marking rubric and the Week 7, 9, 10 and 11 lectures | Tooltip not hoverable (WCAG 1.4.13, Partial); grey at 3.0:1 on the guess cards; KNIME nodes without labels; a reference line crossing value labels in chart C; no written consent or demographic questions in the usability plan | Hoverable tooltip; darker grey (3.2:1); every KNIME node labelled and described; value labels drawn above the line with a white halo; consent form, explanatory statement and demographic questions added (Appendix B) |

**New before-and-after paragraph and figures** (after "Before and after: phone widths"):

> **Before and after: the Week 13 review.** Figure X compares the Week 12 build with the final site: the 62 squares
> became 62 bed pictograms, the eight waffles of chart F became rows of 100 people sharing one baseline, and charts B and
> C now show first the group the story is about.

Use the old Figure 12 / Figure 18 captures (from the Stand-up 3 draft) on the left and `fig-12b-…`,
`fig-18a-…` and `fig-15-…` on the right.

**Table 18, new rows:**

| Planned | Problem found in code | Adjustment |
|---|---|---|
| Before-and-after divider starting at 50% | The two photos show different streets, so at 50% each photo's subject was half hidden (Story 1's walker disappeared behind the divider) | Each comparison starts where both subjects show (62%, 50%, 84% and 55%); the reader can still drag the full width |
| Value labels above bars | Chart C's dashed all-ages line was drawn after the labels and crossed "81", "78" and "85" | The line is drawn first and every value label has a white halo |
| Tooltip hidden on pointer leave | A pointer could not reach the tooltip, so WCAG 1.4.13 was only partly met | The tooltip waits 300 ms and stays while hovered; it does not take the pointer while a mark is hovered, so chart A's scrubbing is unaffected |

**Table 19 (accessibility).** Change two rows:

- **1.4.11 Non-text contrast:** "Blue 6.8:1, orange 4.8:1, grey 3.7:1 on white and 3.2:1 on the guess cards. Faded
  marks are decorative emphasis; each carries its value as text (7.5:1)." · Computed · **Pass**
- **1.4.13 Content on hover or focus:** "Tooltip stays while the mark or the tooltip is hovered, waits 300 ms when the
  pointer leaves the mark, and closes with Escape." · Script · **Pass**

**Paragraph after Figure 22.** Replace "Four accessibility checks remain …" with:

> Two accessibility checks remain for the usability sessions: viewing the site at 200% zoom and a full pass with a
> screen reader (NVDA on Windows, or VoiceOver on macOS). `[TEAM: report both results here after the sessions.]`

---

# 4.2 Usability Evaluation (pages 34–35)

Delete the "Status for Stand-up 3" box. Keep Aim, Participants, Method, Measures and Analysis, with these changes from
the Week 9 lecture (all materials are in `02-Usability-kit.md`):

**Participants and set-up**, replace the consent sentence:

> Participants read a one-page explanatory statement, which they keep, and sign a consent form, which the team keeps
> (Appendix B.1–B.2). They are identified only by code (P1–P5); notes contain no names, and no audio, video or screen is
> recorded. Before the tasks each completes a short demographic questionnaire (Appendix B.3) so the results can be read
> against age group, device and familiarity with data charts.

**Method and tasks**, add one sentence and reword task T4 so it no longer tells participants which control to use
(Hartson & Pyla, 2018):

> Tasks are written in the participant's words and do not say which control to use.
>
> T4: "Which age group spends the most days in hospital after being hit while walking, relative to its population?
> About how many times the average is that?"

**New paragraph: inspection evaluation.**

> Before the user sessions, both team members inspected the site separately against the information-visualisation
> heuristics of Zuk et al. (2006), recording each violation with its page, heuristic and severity (Appendix B.6), then
> merged their lists. `[TEAM: report the number of issues found, the most severe two or three and what you changed.]`

**New subsection: Results** (write after the sessions; this is the part that moves the mark most):

> **Results.** `[TEAM: table of completion per task (from Appendix C), mean time and mean SEQ per task, SUS per
> participant and mean, against the pass criteria in "Measures and criteria".]`
>
> **Problems found.** `[TEAM: each problem with tasks, participants affected and severity (Appendix C, Table 22).]`
>
> **Changes made.** `[TEAM: each high and repeated-medium problem, the change, and a before-and-after screenshot. Add
> each change to Table 18.]`

---

# 5 Conclusion and Future Improvements (new section, before References)

> **5 Conclusion and Future Improvements**
>
> **Key findings.** In 2021 pedestrians were 5.9% of road-injury admissions in Australia but 11.4% of the days those
> patients spent in hospital, about 62 hospital beds filled on an average day. The gap is present in every year from
> 2011 to 2021 and is not explained by the bed days of patients who died. Splitting bed days into cases and days per case
> shows where it comes from: stays are long because older pedestrians stay longest (people aged 75 and over use 236 bed
> days per 100,000, 2.7 times the all-ages rate) and because heavier vehicles cause longer stays (22.0 days per case for
> trucks and buses against 10.2 for cars); cases are many because pedestrian admissions rise every winter (12% above an
> average season) and because walking is a large share of the road injuries of young children (17.4% at ages 0–7).
> Ranking road users by admissions alone therefore under-ranks pedestrians.
>
> **Lessons learnt.** `[TEAM: two or three in your own words. Candidates from this book: reading the data dictionary
> before analysing (the July 2015 bed-day break would otherwise look like a trend); making the KNIME workflow the single
> source of the site's data; designing each chart around one question and showing that answer first; testing at phone
> width early, because drawing charts at their real width exposed label collisions; what the usability sessions
> taught you.]`
>
> **Future improvements.**
>
> - Add the state and territory workbook, converting its suppressed "n.p." cells, to check the gap in every
>   jurisdiction, with population rates so states of different sizes can be compared.
> - Extend the age rates to every year from 2011, marking the series breaks, to show whether the 75+ burden is growing
>   as that age group grows.
> - Replace the photo pairs with true before-and-after photographs of the same street, from a road authority's
>   published project evaluations.
> - Load the Nunito typeface from the site's own files so the whole site works offline.
> - Repeat the usability test with road-safety practitioners, the primary audience, after the fixes from Section 4.2.

---

# References (pages 35–37) — add, in alphabetical order

Adams, V. (n.d.). *Nunito* [Typeface]. Google Fonts. https://fonts.google.com/specimen/Nunito

Baxter, K., Courage, C., & Caine, K. (2015). *Understanding your users: A practical guide to user research methods*
(2nd ed.). Morgan Kaufmann.

Cairo, A. (2012). *The functional art: An introduction to information graphics and visualization*. New Riders.

Federal Highway Administration. (n.d.). *Medians and pedestrian refuge islands* [Proven safety countermeasure]. U.S.
Department of Transportation. https://highways.dot.gov/safety/proven-safety-countermeasures/medians-and-pedestrian-refuge-islands

Hartson, R., & Pyla, P. S. (2018). *The UX book: Agile UX design for a quality user experience* (2nd ed.). Morgan
Kaufmann.

Knaflic, C. N. (2015). *Storytelling with data: A data visualization guide for business professionals*. Wiley.

Shneiderman, B. (1996). The eyes have it: A task by data type taxonomy for information visualizations. In
*Proceedings 1996 IEEE Symposium on Visual Languages* (pp. 336–343). IEEE. https://doi.org/10.1109/VL.1996.545307

Ware, C. (2013). *Information visualization: Perception for design* (3rd ed.). Morgan Kaufmann.

Zuk, T., Schlesier, L., Neumann, P., Hancock, M. S., & Carpendale, S. (2006). Heuristics for information visualization
evaluation. In *Proceedings of the 2006 AVI Workshop on BEyond Time and Errors: Novel Evaluation Methods for
Information Visualization* (pp. 1–6). ACM. https://doi.org/10.1145/1168149.1168162

**Photographs** (APA 7 image references; put them in References or in a "Photograph credits" list):


Klavins, R. (2022, February 13). *A red bus driving down a street next to a group of people* [Photograph]. Unsplash.
https://unsplash.com/photos/a-red-bus-driving-down-a-street-next-to-a-group-of-people-LhtyKS_kIvQ

Kondrasyuk, V. (2025, December 6). *Woman crossing a wet city street at night* [Photograph]. Unsplash.
https://unsplash.com/photos/woman-crossing-a-wet-city-street-at-night-XYbgjFIbJmw

Hu, J. (2026, September 29). *City street with apartment buildings* [Photograph]. Unsplash.
https://unsplash.com/photos/city-street-with-apartment-buildings-numQwpOXsaU

Khairuddin, S. (2025, October 26). *Person with umbrella crosses dark street at night* [Photograph]. Unsplash.
https://unsplash.com/photos/person-with-umbrella-crosses-dark-street-at-night-7HOyPF9sDHk

Lau, G. (2026, August 11). *Children walking on paved sidewalk* [Photograph]. Unsplash.
https://unsplash.com/photos/children-walking-on-paved-sidewalk-3-lUpnQcmKo

Oleg. (2026, August 25). *Older couple walking across city crosswalk* [Photograph]. Unsplash.
https://unsplash.com/photos/older-couple-walking-across-city-crosswalk-GXJmMzmi59Y



Rokka, S. (2025, October 6). *Child walks down a rural road with trees* [Photograph]. Unsplash.
https://unsplash.com/photos/child-walks-down-a-rural-road-with-trees-xzK4LC26bgQ

Rouiller, A. (2025, December 9). *People cycling and walking on a city street* [Photograph]. Unsplash.
https://unsplash.com/photos/people-cycling-and-walking-on-a-city-street-7QEcvh0COCQ

Sakamoto, T. (2026, July 4). *A child with a backpack crossing a zebra print crosswalk* [Photograph]. Unsplash.
https://unsplash.com/photos/a-child-with-a-backpack-crossing-a-zebra-print-crosswalk-1ZX8ooEIm4s

Wu, Y. (2025, November 26). *Elderly man with cane crossing busy street* [Photograph]. Unsplash.
https://unsplash.com/photos/elderly-man-with-cane-crossing-busy-street-m2CYNtnHGPw

Zhou, S. (2026, March 5). *People crossing a wet zebra crossing at night* [Photograph]. Unsplash.
https://unsplash.com/photos/people-crossing-a-wet-zebra-crossing-at-night-XG3jTOIpdac

Unsplash. (n.d.). *Unsplash license*. https://unsplash.com/license

---

# Appendix A: Gen AI Declaration — replace with

> Codex was used for the first working draft: summarising the BITRE workbook and dictionary, drafting prose and
> sketches, and a first data-extraction script. Claude (Anthropic) was used to check every figure in the book against
> the raw data, produce the exploratory charts and summary tables, generate and configure the KNIME workflow nodes (then
> executed in KNIME Analytics Platform on the team's computer), typeset the report in LaTeX and suggest wording
> corrections after internal reviews.
>
> In Week 13, Claude (in Claude Code) was also used on the website, from prompts written by Huy: drawing beds and people
> as pictograms, redrawing chart F as rows of people, emphasising the key data in each chart, adding a "What can be
> done" block with a before-and-after photo comparison to every story, choosing and crediting the photographs, changing
> the navigation typeface, linking citations to their sources, fixing two accessibility issues (hoverable tooltip, grey
> contrast), labelling and laying out the KNIME nodes, and reviewing this book against the rubric. Both students
> reviewed and tested every change and are responsible for the content.
>
> **Contributions.** `[TEAM: confirm or edit. Drafted from the repository history:]`
> Tran Quang Huy: KNIME parts 6–8 (seasons, vehicles, ages with ABS population); charts E and F, the beds-freed
> calculator, and the Winter, Young, What can be done and About pages; the Week 13 revisions; the usability
> `[TEAM: role]`.
> Chung Hien Thong: KNIME parts 1–5; the eight-page site shell, navigation, age picker and data loading; charts A–D; the
> "printed report" design system; the specification; the usability `[TEAM: role]`.

---

# Appendix B and C

Replace Appendix B with the materials in `02-Usability-kit.md` (B.1 explanatory statement, B.2 consent form, B.3
demographic questionnaire, B.4 tasks, B.5 SEQ, B.6 SUS, B.7 debrief, B.8 heuristic checklist), and fill Appendix C
from your sessions.
