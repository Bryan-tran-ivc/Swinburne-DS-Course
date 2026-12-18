# FraudLens architecture

FraudLens is a three-tier web application: a React single-page app in the browser, a FastAPI server that
scores payments with the Assignment 2 models, and PostgreSQL for everything that is saved. This page is the
overview; the [main README](../README.md) explains how to run it, [API.md](API.md) documents every endpoint
and [SECURITY.md](SECURITY.md) covers accounts and sessions.

## 1. System architecture

![FraudLens system architecture](diagrams/system-architecture.drawio.png)

| Tier | What it does | Where |
|---|---|---|
| Browser | 14 pages (3 public, 11 behind sign-in), shared components, Plotly charts, one Axios client | `frontend/src/` |
| Middleware | CORS, security headers, Origin check, request-body limit, request log | `backend/app/main.py` |
| Routers | 32 endpoints under `/api` in 11 files; Pydantic schemas; one error shape | `backend/app/routers/`, `backend/app/schemas/` |
| Services | feature building, scoring, factors, scenarios, analytics, replay, batch, export, Lens assistant | `backend/app/services/` |
| Models | the 47 Assignment 2 models over 6 datasets, copied unchanged and loaded on first use | `backend/ml/` |
| Assistant | the Assignment 2 GPT-2 XL chatbot with its LoRA adapter (optional, needs PyTorch) | `backend/llm/` |
| Data pack | read-only schemas, samples, replay rows and validation scores | `backend/data/` |
| Database | results, reviews, accounts, sessions and the security log (PostgreSQL 18) | `backend/app/db.py` |

## 2. One prediction, end to end

![Sequence of one prediction](diagrams/prediction-sequence.drawio.png)

1. The form (`components/DynamicForm.jsx`) is built from `GET /api/datasets/{dataset}/schema` and validated
   in the browser (`lib/validation.js`).
2. `POST /api/predictions` sends the fields with the session cookie. The server checks the session and the
   body again with Pydantic, because a browser check can be bypassed.
3. `services/feature_builder.py` turns the fields into the exact table the model was trained on, adding
   history features from earlier payments of the same account.
4. `services/scoring.py` scores it, `services/factors.py` finds the inputs that moved the score most, and the
   result is saved. The server answers `201 Created`; the page then reads the result with
   `GET /api/predictions/{id}` and draws the gauge and charts.

The live monitor uses the same scoring path but streams results with Server-Sent Events
(`GET /api/monitor/stream`).

## 3. Design choices

* **Assignment 2 models, unchanged.** The server imports Assignment 2's own code, and tests check that every
  score equals Assignment 2's `predict.py`.
* **Stateless API.** Sessions are stored in PostgreSQL, not in server memory, so the server can restart
  without signing anyone out.
* **Thin routers.** Routers only handle HTTP; all model and pandas work is in services, so it can be tested
  without HTTP.
* **One dataset at a time.** Every result, chart and metric belongs to one dataset; datasets are never mixed.

## 4. Editing the diagrams

Both PNG files contain their draw.io source. Open them in [draw.io](https://app.diagrams.net) (or the
desktop app), edit, and export again as PNG with "Include a copy of my diagram" ticked.
