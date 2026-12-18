# FraudLens — DESIGN.md

Design brief for generating FraudLens screens in Google Stitch. Each screen section below ends with a ready-to-paste Stitch prompt. Paste the **Global style prompt** first (or keep it at the top of every prompt), then one screen prompt at a time.

---

## 1. Product

**FraudLens** is an internal web app for bank fraud analysts. It scores a payment with a machine-learning model, explains in plain words why the score is high or low, and lets the analyst record a decision. It also has a review queue, a live monitor, model results, a threshold explorer and team management.

**Who uses it**
- **Analyst** (main user): checks payments, works through flagged payments, records decisions. Not a data scientist; must understand every screen in minutes.
- **Administrator**: everything an analyst does, plus managing people and reading the security log.

**Design goal:** a new analyst can check a payment and record a decision in under five minutes, with no training. The app should feel calm, trustworthy and modern, like a good banking app, not a data-science dashboard.

**Core principle: a flag means "someone should look at this", never "this is fraud".** The person decides; the model only suggests.

---

## 2. Brand and visual direction

Inspired by Australian banking apps (NAB-style): **black, white and one red**. Modern, flat, generous whitespace, human copy.

| Rule | Detail |
|---|---|
| Header | Solid black bar, white text, red underline on the current page |
| Page | Light grey background; content sits on white panels |
| Panels | White, 1px light-grey border, 8px corner radius, **no shadow** |
| Shadows | Only on things that float: menus, dialogs, the chat window, toasts |
| Red | Only for the **one main action** on a screen, the active-page underline and the logo. Never decoration, never a big red fill |
| Risk | Always a word + icon + soft tint. Never colour alone, never solid red |
| Avoid | Gradients, glass/blur, emoji, neon, dark dashboards, tiny grey text, eyebrow labels above titles, cards inside cards, coloured side borders, stock illustrations |

### Logo
A **split shield**: left half solid, right half outline only, with a small magnifying lens sitting on the centre seam. Word mark "FraudLens" in semibold sans next to it. On the black header the shield is white with a red lens; on white backgrounds the shield is red. The AI assistant ("Lens") uses the same shield with a small spark.

---

## 3. Design tokens

### Colour
| Token | Hex | Use |
|---|---|---|
| ink | `#141414` | Body text, black (secondary) buttons |
| ink-soft | `#3D3D3D` | Secondary text |
| muted | `#5C5C5C` | Hints, captions |
| header | `#111111` | Top bar, toasts |
| header-text-muted | `#D4D4D4` | Inactive nav words on black |
| page | `#F4F4F4` | Page background |
| panel | `#FFFFFF` | Panels, cards, dialogs |
| panel-alt | `#F7F7F7` | Table header row, hover, quiet fills |
| border | `#E3E3E3` | Panel and table borders |
| border-strong | `#8A8A8A` | Input borders |
| **accent (red)** | `#C8102E` | Primary button, active nav underline, logo |
| accent-dark | `#A50D25` | Primary hover/pressed |
| accent-tint | `#FCEAED` | Selected row, soft brand fill |
| focus | `#1D4ED8` | Keyboard focus ring (2px, white offset) |

**Risk levels** (chip = tinted background + dark text + icon + word):
| Level | Text | Background | Icon |
|---|---|---|---|
| High risk | `#8E0C1F` | `#FBE7EA` | alert circle |
| Medium risk | `#7A4A00` | `#FDF1DC` | warning triangle |
| Low risk | `#334155` | `#EEF1F5` | small dot / clock |

**Charts:** blue `#1D4ED8` for the main series, greys `#3D3D3D` / `#8A8A8A` / `#B8B8B8` for others, grid `#E8E8E8`. Heat maps from `#F4F6FB` (low) to `#1E3A8A` (high). Red is **not** used in charts except to mark "flagged".

### Typography
**IBM Plex Sans** (400, 500, 600). Numbers use tabular figures.

| Role | Size / line height | Weight |
|---|---|---|
| Page title | 28 / 36 | 600 |
| Section title | 20 / 28 | 600 |
| Panel title | 18 / 26 | 600 |
| Body | 15 / 24 | 400 |
| Tables, controls | 14 / 20 | 400–500 |
| Captions, hints | 13 / 18 | 400 |
| Big score number | 40 / 48 | 500 |

Sentence case everywhere ("Check a payment", not "Check A Payment").

### Spacing, size, motion
- 4px base grid: 4, 8, 12, 16, 24, 32, 48.
- Content max width **1200px**, centred; side gutter 32px desktop, 16px mobile.
- Header height 64px. Controls (inputs, buttons) **44px** tall.
- Radius: 4px small (chips, inputs), 8px panels and buttons.
- Motion: 150–200ms ease-out, only on hover, focus and open/close. Respect reduced motion.

---

## 4. Components

- **Top bar (desktop ≥1100px):** logo left · nav words (Start here, Check, Review queue, Live monitor, Models, Thresholds, People*) · right side: red **"Check a payment"** button + round avatar with initials opening an account menu (name, role, Your account, Sign out). *People only for admins. Current page = white bold word with 3px red underline.
- **Top bar (below 1100px):** logo · red Check button (icon only on phones) · outlined "Menu" button that opens a full-width white panel with every link, a left red bar on the current link, the account block and Sign out.
- **Page intro:** page title + **one plain sentence** saying what the page is for and what to do first. Optional back link above ("‹ Review queue"). Optional actions on the right.
- **First-visit tip:** white panel with blue info icon, short helpful text, "Got it" button on the right. Dismissed once, never shown again.
- **Term help "(?)":** a small circled question mark after jargon (risk score, review line, flagged, model, payment type, threshold, precision, recall). Opens a small popover with a two-sentence plain explanation.
- **Buttons:** Primary = red fill, white text (one per view). Secondary = white with 1px dark border. Ghost = text with underline. Danger = outlined red text (delete/deactivate). All verbs: "Check payment", "Open full result", "Record decision".
- **Risk chip:** pill, icon + "High risk" / "Medium risk" / "Low risk".
- **Score bar:** horizontal bar showing the score, with a vertical tick and label for the **review line**; Low / Medium / High zones as soft tints.
- **Verdict card:** plain sentence verdict ("Needs a second look: the score is above the review line." / "Looks normal: the score is below the review line."), risk chip top-right, score bar, one-line caption, "Main reasons" numbered list (top 3, e.g. "Amount pushed the score up"), action row.
- **Decision panel:** title "Your decision", hint "The model only suggests. What you record here is what counts.", current decision line, four buttons in a 2×2 grid (Confirm fraud, Clear, Escalate, Back to new), note textarea with 0/500 counter, primary "Save review", ghost "Delete result".
- **KPI tile:** label, big number, one-line caption ("At or above the review line").
- **Data table:** header row in panel-alt, 14px text, tabular numbers, row hover, sortable column headers with arrows, risk chip in first column, row opens a side drawer. Table scrolls inside its own panel on small screens.
- **Filters bar:** labelled selects in a row (wraps on small screens) + search field + "Clear filters".
- **Side drawer:** slides from the right (shadow), shows a payment summary and actions.
- **Dialog:** white, 8px radius, shadow, title, body, buttons right-aligned (Cancel secondary, main action primary or danger).
- **Toast:** black pill bottom-centre with white text, auto-hides.
- **Empty state:** icon, one sentence saying what is missing, one button saying what to do next.
- **Lens chat button:** round black floating button bottom-right with the shield logo. Opens a 380px chat window (white, border, shadow): header "Lens — Ask me how FraudLens works", greeting bubble, three suggested-question chips, message input with red send button.
- **Footer:** small text: "A flag means 'someone should look at this'. It never means 'this is fraud'. The decision stays with the person reviewing the payment." and "FraudLens · Demonstration environment. Models are trained on public research data; no real customer data is held here."

---

## 5. Data to use in mock-ups (sample, not real customers)

**Payment types** (grouped):
- Cards: *Credit cards · Europe* (masked card signals), *Credit cards · United States* (merchant, category, location)
- Online and mobile payments: *Online checkout* (device, identity, address), *Mobile wallet* (airtime, bills, transfers in UGX)
- Banking: *Debit payments* (bank account to merchant, EUR), *Account opening* (new account applications)

**Models** per payment type, e.g. "Tuned Random Forest (final model)", "XGBoost", "Logistic Regression", "Isolation Forest" (anomaly), "K-Means" (clustering). Each has a review line (threshold), e.g. 58.24%.

**Example results**
| Result | Risk | Score / review line | Ratio | Model | Checked | Source |
|---|---|---|---|---|---|---|
| Result 10 | Low risk | 35.38% of 58.24% | 0.61× | Tuned Random Forest | 26 Nov 2026, 6:15 am | Single check |
| Result 9 | High risk | 91.20% of 58.24% | 1.57× | Tuned Random Forest | 26 Nov 2026, 6:02 am | Batch upload |
| Result 8 | Medium risk | 62.10% of 58.24% | 1.07× | XGBoost | 25 Nov 2026, 4:40 pm | Live monitor |

**Example reasons:** "Amount pushed the score up." · "Payment provider pulled the score down." · "Hour of day pushed the score up."

**Example KPIs:** Payments scored 1,284 · Flagged for review 37 · Share flagged 2.9% · Time to score one payment 821 ms (typical).

**Decisions:** New (not reviewed), Confirmed fraud, Cleared, Escalated.

---

## 6. Screens

### 6.1 Sign in (`/login`)
Split screen. **Left (black):** logo, headline "Spot risky payments before they cause harm.", one sentence, then three icon rows: Check a payment / Review flagged payments / Watch payments arrive, each with one line. **Right (light grey):** white card "Sign in", hint "Use the account your team administrator gave you.", Username, Password with "Show password" checkbox, full-width red "Sign in", help line "Forgotten your password or need an account? Ask your team administrator." Below card: demo-environment note. Error state: red-tinted message above fields. Mobile: black block shrinks to logo + headline on top.

> **Stitch prompt:** Design a sign-in screen for FraudLens, an internal bank fraud-review web app. Split layout: left half solid black (#111111) with a white split-shield logo with red lens, headline "Spot risky payments before they cause harm.", a one-sentence description and three rows with small icons (Check a payment, Review flagged payments, Watch payments arrive). Right half light grey (#F4F4F4) with a centred white card (1px #E3E3E3 border, 8px radius, no shadow): title "Sign in", helper text, Username and Password fields (44px), "Show password" checkbox, full-width red (#C8102E) "Sign in" button, and a small help line. IBM Plex Sans, calm, modern banking look, no gradients.

### 6.2 Start here / Overview (`/`)
Page intro: "Good morning, Alex" + status sentence ("Here's what needs your attention today: 3 high-risk payments are waiting for review."). First-visit tip. **"What do you want to do?"** — three large white task cards in a row, each with an icon tile, title, one sentence and a link with chevron: *Check a payment → Start a check*, *Review flagged payments → Open the review queue*, *Watch payments arrive → Open the live monitor*. **"How FraudLens works"** — three numbered steps in a row (black number circles): 1 Pick the payment type, 2 Enter the details or try a sample, 3 Read the verdict and record your decision. Then a payment-type selector + date range, a row of four KPI tiles, and charts in panels, each with a plain-question title and one-line caption: "Scored and flagged over time" (line chart), "Where are the flags coming from?" (bar chart by category), "How close did payments come to being flagged?" (histogram with review line), "Are the big payments the risky ones?" (scatter: amount vs score ratio, dashed review line), plus a "Highest-risk payments waiting" list with risk chips.

> **Stitch prompt:** Design the home screen ("Start here") of FraudLens, a bank fraud-review web app. Black top bar with logo, nav words (Start here active with red underline, Check, Review queue, Live monitor, Models, Thresholds, People), red "Check a payment" button and avatar. Light grey page, max width 1200px. Greeting title "Good morning, Alex" with a one-line status. A dismissible info tip panel. Section "What do you want to do?" with three large white task cards (icon tile, title, one sentence, link with chevron). Section "How FraudLens works" with three numbered steps. Then four KPI tiles (Payments scored 1,284; Flagged for review 37; Share flagged 2.9%; Time to score 821 ms) and white chart panels with question titles: line chart over time, bar chart by category, histogram with a dashed review line, scatter plot. Blue/grey charts, red only for the main button. IBM Plex Sans, calm and spacious.

### 6.3 Check a payment (`/check`)
Intro: "Check a payment" + "Pick the payment type, enter the details or try a sample, then see in a few seconds whether the payment needs a second look." Tip. Two columns (main 2/3, side 1/3).

Main column — three **numbered step panels**:
1. **Payment type** — radio cards grouped by line (title, description, "Historic fraud rate 0.13%"), selected card has a dark border; then a **Model** select with a one-line description and its review line.
2. **Payment details** — two buttons: "Try a normal sample" (check icon) and "Try a suspicious sample" (warning icon); ghost links "Choose from the list" and "Fill example values". When a sample is loaded: grey banner "Sample 15 is loaded. This is demonstration data with a known outcome (fraud)…" with "Choose another" / "Clear sample". Form fields in two columns with unit suffixes and hints (Amount — UGX; Hour of day 0–23; Product category select; Payment provider select…).
3. **Check payment** — red "Check payment" button + secondary "Compare all models" + small hint.

After checking, the **verdict card** appears directly below (no page change) with actions "Open full result", "AI analyse", ghost "Check another".

Side column: "Recently checked" (mini scatter + list of results with risk chips) and "How this model did in testing" (precision / recall / F1 bars and a plain sentence: "On the test payments it raised 48 alerts. 48 of them were real fraud, and it missed 18 of the 66 frauds.").

> **Stitch prompt:** Design the "Check a payment" screen for FraudLens. Black top bar (Check active). Page title and one plain sentence. Left wide column with three numbered white step panels: (1) "Payment type" with grouped radio cards (Credit cards · Europe, Credit cards · United States, Online checkout, Mobile wallet selected, Debit payments, Account opening) each showing a short description and historic fraud rate, then a Model dropdown; (2) "Payment details" with "Try a normal sample" and "Try a suspicious sample" buttons, a grey "Sample 15 is loaded" banner, and a two-column form (Amount with UGX suffix, Hour of day, Product category, Payment provider); (3) "Check payment" with a red primary button and a secondary "Compare all models" button. Below, a verdict card: "Needs a second look: the score is above the review line.", a "High risk" tinted chip, a horizontal score bar with the review line marked at 58.24%, "Main reasons" numbered list, and buttons "Open full result", "AI analyse", "Check another". Right narrow column: "Recently checked" list with risk chips and "How this model did in testing" bar chart. IBM Plex Sans, white panels with thin borders, no shadows.

### 6.4 Result (`/predictions/:id`)
Back link "‹ Review queue". Title "Result 10" + "Read the verdict first, then record your decision. The tabs below show how the score was reached." Top row: **verdict card** (left, wider) with actions "Check another" (secondary) and "Score with another model"; **decision panel** (right). Then **AI analyse** panel: title, "The assistant answers three short questions about this result.", button "Ask again", three titled answers stacked with dividers: *Why this score*, *Main factor*, *What to do*; each answer may show a small amber warning line; loading state "Thinking about this one. It can take a few seconds." with Cancel; error state "The AI helper is not running right now." with Retry. Then **tabs**: *Why this score* (gauge with Low/Medium/High zones and review-line marker, "Score 35.38% · Compared with threshold 0.61× · Result Low risk", plain explanation paragraph, factor bar chart pushing up/down), *Payment details* (facts list and inputs table), *Other models* (same payment scored by each model), *Context*.

> **Stitch prompt:** Design a payment result page for FraudLens. Back link "‹ Review queue", title "Result 10" and one helper sentence. Top row: a white verdict card (sentence verdict "Looks normal: the score is below the review line.", "Low risk" grey tinted chip, horizontal score bar with review line at 58.24%, numbered "Main reasons" list, buttons "Check another" and "Score with another model") next to a "Your decision" panel (hint text, current decision, 2×2 buttons Confirm fraud / Clear / Escalate / Back to new, note textarea with 0/500 counter, red "Save review" button, ghost "Delete result"). Below: an "AI analyse" panel with three titled answers (Why this score, Main factor, What to do) separated by thin dividers and an "Ask again" button. Then tabs "Why this score / Payment details / Other models / Context" with a gauge showing Low, Medium, High zones and a factor bar chart. Black header, light grey page, IBM Plex Sans.

### 6.5 Review queue (`/queue`)
Intro: "Review queue" + "Every payment checked so far. Narrow the list, open a row to read why it was flagged, then record your decision." Actions right: red "Check a CSV file", secondary "Export this view as CSV". Tip: "Start with High risk at the top. Open a row to see why it was flagged and record your decision." Panel "Narrow the list" with filters: Payment type, Risk level, Review status, Flag, Source, Batch, Search entity ID or note. Results panel: "5 results in Mobile wallet", table (Risk level, Result link, Score against threshold, Ratio, Model, Checked, Source, Decision), pagination. Row click → right drawer with summary, reasons and decision buttons. Batch dialog: drag-and-drop CSV, progress, summary ("120 checked, 6 flagged, 2 rows had errors") and an error list.

> **Stitch prompt:** Design the "Review queue" screen for FraudLens. Title with one sentence, a red "Check a CSV file" button and a secondary "Export this view as CSV" button on the right. A dismissible tip. A white "Narrow the list" panel with labelled dropdown filters in a row (Payment type, Risk level, Review status, Flag, Source) plus Batch and Search fields. A white results panel with a data table: columns Risk level (tinted chips High/Medium/Low), Result (underlined link), Score against threshold ("91.20% of 58.24%"), Ratio, Model, Checked (date), Source, Decision; sortable headers, light grey header row, tabular numbers, pagination below. Show a right-side drawer open for one row with summary and decision buttons. Black header (Review queue active), IBM Plex Sans, no shadows except the drawer.

### 6.6 Live monitor (`/monitor`)
Intro: "Live monitor" + "Watch payments being scored as they arrive. Start the stream and FraudLens will tell you when one needs a look." Controls panel: payment type, model, speed (payments per second), red "Start monitoring" / secondary "Pause" / "Stop". Session tally tiles (Scored, Flagged, Share flagged, Running time). "Latest alert" panel (high-risk result with chip, amount, time, "Open result"). Live charts (scores over time with review line; flagged count). Live table of the newest rows sliding in at the top, flagged rows tinted. Idle empty state: "Nothing is streaming yet. Pick a payment type and press Start monitoring."

> **Stitch prompt:** Design a "Live monitor" screen for FraudLens. Title and one sentence. A controls panel with Payment type and Model dropdowns, a speed control, a red "Start monitoring" button and secondary Pause/Stop. Four tally tiles (Scored 412, Flagged 9, Share flagged 2.2%, Running 06:42). A "Latest alert" panel with a High risk chip, amount, time and "Open result" link. A live line chart of scores over time with a dashed review line, and a live table where the newest payments appear at the top, flagged rows softly tinted pink. Black header (Live monitor active), light grey page, white bordered panels.

### 6.7 Models (`/models`)
Intro: "Models" + "See how each model did on payments it had never seen, so you know how much to trust its score." Tip explaining F1 in plain words. Payment-type selector. Facts panel (rows used, fraud share, features, final model chosen and why). Metrics bar chart (precision, recall, F1 per model). Models table (Model, Family — Classification/Anomaly/Clustering, Learning type, Precision, Recall, F1, Review line, "Final" badge). F1 heat map: models × payment types.

> **Stitch prompt:** Design a "Models" screen for FraudLens that explains model quality to non-experts. Title and one sentence. A payment-type dropdown. A facts panel ("Final model: Tuned Random Forest — chosen because it found the most fraud with few false alarms"). A grouped bar chart of Precision, Recall and F1 per model (blue and greys). A table with columns Model, Family, Learning type, Precision, Recall, F1, Review line and a small "Final model" badge. A heat map of F1 by model and payment type from pale to dark blue. Small "(?)" help icons next to Precision, Recall and F1. Black header, IBM Plex Sans.

### 6.8 Threshold explorer (`/thresholds`)
Intro: "Threshold explorer" + "Move the review line to see the trade-off: catch more fraud, or raise fewer false alarms." Control panel: payment type, model, a large slider for the review line with the current value, reset to "Recommended". Comparison cards side by side: *Current line* vs *Your line* — frauds caught, frauds missed, false alarms, alerts per day, in plain words. Charts: precision and recall as the line moves (with a marker), and alerts vs frauds caught.

> **Stitch prompt:** Design a "Threshold explorer" screen for FraudLens. Title and one sentence about the trade-off between catching fraud and false alarms. A control panel with Payment type and Model dropdowns, a wide slider labelled "Review line" showing 58%, and a "Reset to recommended" link. Two comparison cards side by side, "Current line" and "Your line", each listing Frauds caught, Frauds missed, False alarms and Alerts per 1,000 payments, with plain-language differences ("You would catch 6 more frauds but raise 40 more false alarms"). Below, a line chart of precision and recall against the review line with a vertical marker. Black header, white panels, blue/grey charts, red only for the main action.

### 6.9 People (`/people`, admins only)
Intro: "People" + "Add the people on your team, change what they can do, and see who signed in." Red "Add person". Tip. Tabs: **Team** | **Security log**. Team: search by name or username, Role filter (Everyone/Administrators/Analysts), Status filter (Active/Deactivated), "Showing 2 of 2 people", table (Person name + username + "(you)", Role, Status, Added, Actions: Reset password, Make administrator / Make analyst, Deactivate / Reactivate). Add person dialog: full name, username, role, passphrase field with Generate, Show, Copy and a strength hint. Confirm dialogs for role change and deactivate. Security log: table of who did what and when (sign-in, failed sign-in, password reset, role change), with filters.

> **Stitch prompt:** Design an admin "People" screen for FraudLens. Title, one sentence and a red "Add person" button on the right. Tabs "Team" and "Security log". A search field and Role and Status dropdown filters, "Showing 2 of 2 people", and a table with Person (name, username, "(you)" tag), Role, Status (Active pill), Added date and action buttons (Reset password, Make administrator, Deactivate). Also show an "Add person" dialog with Full name, Username, Role, and a passphrase field with Generate, Show and Copy buttons and a strength hint "Strong: 6 words". Black header (People active), light grey page, white bordered panels, IBM Plex Sans.

### 6.10 Your account (`/account`)
Intro: "Your account" + "Check your details and change your password." Panel "Your profile" (name, username, role, last sign-in); admins see link "Manage people". Panel "Change your password" (current, new with strength hint, confirm, red "Change password").

> **Stitch prompt:** Design a simple "Your account" page for FraudLens: title and one sentence, a white "Your profile" panel listing Name, Username, Role and Last sign-in with a "Manage people" link, and a white "Change your password" panel with Current password, New password (with strength hint) and Confirm fields and a red "Change password" button. Black header, light grey page.

### 6.11 Lens assistant (on every page)
Floating round black button bottom-right with the shield logo. Window 380×560: header with avatar, "Lens", subtitle "Ask me how FraudLens works", close X. Greeting bubble: "Hi, I'm Lens. Ask me how scores, review lines or decisions work in FraudLens." "Try one of these:" chips — "What does the risk score mean?", "How do I review a flagged payment?", "What is the review line?". User bubbles black with white text on the right; Lens bubbles white with border on the left, optional amber note "This answer has not been fact-checked and can be wrong." Input "Message Lens…" with red send button. Typing indicator.

> **Stitch prompt:** Design a chat window for "Lens", the AI helper inside FraudLens. A 380px wide white floating panel with a soft shadow and 8px radius above a round black launcher button with a white shield logo. Header with a small shield avatar, "Lens" and "Ask me how FraudLens works", and a close icon. A greeting bubble, the label "Try one of these:" and three outlined suggestion chips. One user message in a black bubble on the right and one Lens answer in a white bordered bubble on the left with a small amber warning line under it. Bottom input "Message Lens…" with a red square send button. IBM Plex Sans.

### 6.12 Not found (`*`)
Title "Page not found", sentence "This page does not exist or has moved.", buttons "Go to Start here" (red) and "Check a payment".

---

## 7. States to design for every data screen
- **Loading:** grey skeleton blocks in the shape of the content (no spinners on whole pages).
- **Empty:** icon + one sentence + one next-step button (e.g. "No payments match these filters." → "Clear filters").
- **Error:** soft red panel with a plain message and "Try again".
- **Server unavailable:** amber banner under the header: "FraudLens can't reach its server right now. Your work is safe; try again in a moment."
- **Success:** black toast at the bottom ("Decision saved").

---

## 8. Responsive
- **Desktop ≥1100px:** full nav in the header; two-column layouts (Check: 2/3 + 1/3; Result: verdict + decision side by side).
- **Tablet 768–1099px:** header collapses to logo + Check button + Menu; columns stack where needed.
- **Phone 375px:** single column, 16px gutters, task cards and steps stack, filter selects stack full width, tables scroll horizontally inside their panel, Check button becomes icon only, chat window becomes full screen. No horizontal page scroll.

---

## 9. Accessibility
- Text contrast AA (4.5:1) or better; all listed colours pass on white.
- Visible focus ring: 2px blue `#1D4ED8` with a white offset on every interactive element.
- Risk never shown by colour alone (always word + icon).
- Every input has a visible label; errors are written in words next to the field.
- Touch targets at least 44px.

---

## 10. Voice and copy
- Plain, calm, human. Short sentences. Verbs on buttons.
- Explain, don't accuse: "Needs a second look", not "Fraud detected".
- Always say what to do next.
- Use "review line" in the interface (explain once that it is the model's threshold).
- Never use emoji, exclamation marks or ALL CAPS labels.

---

## 11. Global style prompt (paste before each screen prompt)

> FraudLens is an internal web app for bank fraud analysts. Style: modern, calm, trustworthy, inspired by Australian banking apps. Colours: solid black top bar (#111111) with white text and a 3px red (#C8102E) underline on the active page; light grey page background (#F4F4F4); white content panels with a 1px #E3E3E3 border, 8px radius and no shadow; body text #141414, secondary #3D3D3D, captions #5C5C5C. Red is used only for the single primary button on each screen and the logo. Risk is shown as tinted pills with an icon and a word: High risk (#8E0C1F on #FBE7EA), Medium risk (#7A4A00 on #FDF1DC), Low risk (#334155 on #EEF1F5). Charts use blue #1D4ED8 and greys. Font: IBM Plex Sans; page title 28px semibold, body 15px, tables 14px with tabular numbers. 44px controls, generous whitespace, max content width 1200px. Logo: a split shield (left half solid, right half outline) with a small lens on the seam, next to the word "FraudLens". No gradients, no glass, no emoji, no dark dashboard look, no stock illustrations. Every page starts with its title and one plain sentence explaining what the page is for.
