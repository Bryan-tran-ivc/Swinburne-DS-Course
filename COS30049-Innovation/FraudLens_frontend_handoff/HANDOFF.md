# FraudLens front end — handoff

This zip holds the redesigned FraudLens front end (React 19 + Vite). It is **not committed** to GitHub yet; it is based on branch `asm3-Huy` (same as `main` at commit `181ef79`). Only the front end changed. The back end (`Assignment3/backend`) is untouched.

## What is in this folder
| File | What it is |
|---|---|
| `frontend.zip` | The whole `Assignment3/frontend` folder, without `node_modules` and `dist`. |
| `HANDOFF.md` | This file: setup, what changed, what is left. |
| `DESIGN.md` | The design system: colours, type, components, every screen, Stitch prompts. |
| `prototype/` | The approved static HTML prototype (open `prototype/index.html` through a local server, see below). The real site follows it. |

## Run it
1. Unzip `frontend.zip` into `Assignment3/` so you get `Assignment3/frontend/` (replace the old folder, or compare first with `git diff`).
2. Start the back end as usual (`Assignment3/backend`, port 8000). Ask Huy for the demo logins; they are not in this zip.
3. In `Assignment3/frontend`:
   ```bash
   npm install
   npm run dev
   ```
   Open http://localhost:5173 and sign in.
4. Before pushing: `npx eslint src --max-warnings=0` and `npx vite build` must both pass (they pass now).

To view the prototype: `cd prototype && python3 -m http.server 8765`, then open http://127.0.0.1:8765.

## What changed (summary)
- **Look:** white header with the red split-shield logo (`src/components/BrandMark.jsx`), pill navigation (current page = black pill), red "Check a payment" button, "How it works" link to `/#how`. Inter font bundled via `@fontsource/inter` (IBM Plex removed). Tokens in `src/styles/tokens.css`: page `#f6f7f8`, panels white with 12px corners, red `#c8102e` only for the main action.
- **Help for new users:** `src/components/help/` — `PageIntro` (title + one sentence), `FirstVisitTip` (blue banner, dismissed once, stored in localStorage), `Term` ((?) popover using `src/lib/glossary.js`).
- **Home** (`src/pages/Overview/`): greeting with the number of payments waiting + "Review them now", task cards, "How FraudLens works" (`id="how"`), "Waiting for your review" list, "At a glance" tiles, charts.
- **Check a payment** (`src/pages/Check/`): payment types as cards (`PaymentTypePicker.jsx`), "Try a normal / suspicious example", step 3 Check button, answer card inline, "How much can I trust this model?", "Words you will see".
- **Answer card** (`src/pages/Result/VerdictCard.jsx`): plain verdict sentence, score bar with the review line, top 3 reasons; handles a score exactly on the line.
- **Review queue** (`src/pages/Queue/`): tabs Needs your review / Decided / Everything (URL param `view`), list on the left, detail panel on the right (`QueueDetail.jsx`) with the decision options and **AI analyse** / Open full result. The old drawer was removed.
- **Decision panel** (`src/components/ReviewPanel.jsx`): three option cards — Confirm fraud, Clear (it's fine), Escalate — note, Save decision, Undo decision. Same API as before.
- **Result** (`src/pages/Result/`): answer + decision side by side, **AI analyse** panel (`AiAnalyse.jsx`, 3 questions to `POST /api/assistant/chat` with the `prediction_id`), "What moved the score", "Payment details", Other models / Context toggles.
- **Lens chatbot** (`src/components/assistant/`): "Ask Lens" pill; it answers **general** questions only (`prediction_id: null`). Transaction analysis is only through the AI analyse button.
- **People** page (`src/pages/People/`, admins): team list, add person with passphrase generator, roles, deactivate, reset password, security log. Account page is now just profile + change password.
- Queue, Monitor, Models, Thresholds, Not found: new intros, tips and term help.

## Known limits / TODO for you
1. **Test the AI analyse buttons in the browser** (Check answer card, queue detail, Result page). They were added last and only build-checked.
2. Queue "Decided" tab only hides undecided rows on the current page; a real filter needs a back-end change (status = any decision).
3. Queue search covers entity ID and note, not result number (back end has no such filter).
4. Home "At a glance" numbers are all-time, not today (no "since" filter in the API).
5. Answer reasons show only the factor name + up/down; the API does not send a sentence per factor.
6. Login page still has the older black left panel; restyle it to match if you want.
7. Lens answers come from a small local model (GPT-2) and can be off-topic for general questions.
8. Do **not** commit the back-end `demo-logins.local.txt` or any `.env` file.

## Where things are
- Routes: `src/App.jsx`. Shell/header: `src/layout/AppShell.jsx`, `src/styles/layout.css`.
- Shared styles: `src/styles/tokens.css`, `base.css`, `components.css`.
- API calls: `src/api/*.js` (predictions, assistant, auth, datasets…).
