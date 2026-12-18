# FraudLens: Assignment 3 web application

FraudLens is a research web app for a bank fraud analyst. The analyst enters a payment (or picks a stored sample), the server scores it with the machine-learning models trained in Assignment 2, and the app shows the risk level, the reasons, charts, a live feed and a review queue.

A **flag** means "review this payment". It never means "this person committed fraud". Every result, chart and metric belongs to one dataset; datasets are never mixed.

* Back end: FastAPI on Python 3.13 (`backend/`), PostgreSQL for saved results, accounts and the security log.
* Front end: React 19 with Vite, React Router, Axios and Plotly (`frontend/`).
* Home and About are public. The analyst workspace requires sign-in. Administrators can also manage accounts, read the security log and delete results. See [the security guide](docs/SECURITY.md).
* Models: the Assignment 2 checkpoints, served unchanged (47 models over 6 datasets).

![FraudLens system architecture](docs/diagrams/system-architecture.drawio.png)

**Documentation:** [architecture](docs/ARCHITECTURE.md) · [API reference](docs/API.md) · [security](docs/SECURITY.md) · [test summary](docs/testing/FraudLens_Test_Summary.pdf) · [full test plan and report](docs/testing/FraudLens_Test_Report.pdf)

## Contents

1. [Prerequisites](#1-prerequisites)
2. [Back end: set up and run](#2-back-end-set-up-and-run)
3. [Front end: set up and run](#3-front-end-set-up-and-run)
4. [Run the tests](#4-run-the-tests)
5. [A quick tour](#5-a-quick-tour)
6. [Folder structure](#6-folder-structure)
7. [How the AI models are integrated](#7-how-the-ai-models-are-integrated)
8. [Configuration](#8-configuration)
9. [The optional chatbot](#9-the-optional-chatbot)
10. [API overview](#10-api-overview)
11. [Known limits](#11-known-limits)
12. [Troubleshooting](#12-troubleshooting)

## Quick start on macOS

Needs Python 3.13, Node.js 20.19+ (24 tested) and PostgreSQL running on port 5432. Do the database step in section 2 once first (create the `fraudlens` role and databases, then `backend/.env`).

**Terminal 1 — back end**

```bash
cd Assignment3/backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/create_user.py admin --name "Team Admin" --role admin   # once; asks for a password
OMP_NUM_THREADS=1 python -m uvicorn app.main:app --port 8000
```

Wait for `Application startup complete`. Do not open port 8000 in the browser (it is only the API and shows "Not Found").

**Terminal 2 — website**

```bash
cd Assignment3/frontend
npm ci
npm run dev
```

Open **<http://localhost:5173>** and sign in with the account you created. `OMP_NUM_THREADS=1` is required on macOS (section 2 explains why). The optional chatbot is in section 9.

## 1. Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Python | **3.13** | The model files were saved with the pinned library versions, which are built for 3.13. Other versions are not supported. |
| Node.js | 24 (tested with 24.15.0 and npm 11.12.1) | At least 20.19 or 22.13 (the minimum of Vite 8 and ESLint 10), with npm 10 or later; only 24 was tested. |
| Git LFS | any recent version | The model files (`backend/ml/checkpoint/**/*.joblib`, `backend/data/**/*.npz`, the chatbot adapter) are stored with Git LFS. |
| PostgreSQL | 18 (any version from 14 should work; only 18 was tested) | The database. Windows: the EDB installer from <https://www.postgresql.org/download/windows/>; macOS: Postgres.app or `brew install postgresql@18`. Keep port 5432. |
| Memory | 2 GB free | Models are loaded one dataset at a time, on first use. |

No GPU and no PyTorch are needed to run the app.

**Git LFS and the "pointer file" warning.** If the model files were not downloaded, they are tiny text files that start with `version https://git-lfs.github.com/spec/v1`. The back end then fails the first prediction with an error such as "could not load model" or a `joblib` unpickling error. Fix: install Git LFS (<https://git-lfs.com>), then run `git lfs install` and `git lfs pull` in the repository. If you received a zip file instead of a clone, the real files are inside it and nothing needs to be done.

## 2. Back end: set up and run

All commands run from the `Assignment3/backend` folder.

**The database (once).** Open the PostgreSQL shell as the `postgres` superuser (on Windows: *SQL Shell (psql)* in the Start menu) and create the app's own login, its database and a separate database for the tests. Choose your own password:

```sql
CREATE ROLE fraudlens LOGIN PASSWORD 'choose-a-long-password';
CREATE DATABASE fraudlens OWNER fraudlens;
CREATE DATABASE fraudlens_test OWNER fraudlens;
```

The app uses this `fraudlens` role, which is not a superuser and owns only these two databases. Then copy `backend/.env.example` to `backend/.env` and put the same password in both addresses:

```
FRAUDLENS_DATABASE_URL=postgresql://fraudlens:choose-a-long-password@localhost:5432/fraudlens
FRAUDLENS_TEST_DATABASE_URL=postgresql://fraudlens:choose-a-long-password@localhost:5432/fraudlens_test
```

`backend/.env` is ignored by git, so the password never reaches the repository. (If the password contains `@`, `:` or `/`, write them as `%40`, `%3A` and `%2F` in the address.) The tables are created automatically when the server starts.

**Windows (Git Bash or PowerShell)**

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
```

In PowerShell write the paths with backslashes (`.venv\Scripts\python.exe`). If `python` is not Python 3.13, use its full path or the launcher: `py -3.13 -m venv .venv`.

**macOS / Linux** (tested on macOS with Apple silicon)

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
OMP_NUM_THREADS=1 python -m uvicorn app.main:app --port 8000
```

**On macOS always start the server with `OMP_NUM_THREADS=1`.** Two of the model libraries (XGBoost and PyTorch/scikit-learn) each bring their own copy of the OpenMP runtime; on macOS the second copy makes the server crash with `Segmentation fault` the first time a payment is scored. Limiting OpenMP to one thread avoids the clash and does not make scoring noticeably slower. In a new terminal, run `source .venv/bin/activate` again before the commands in this README.

**Port 8000 is only the API.** Opening <http://localhost:8000> in a browser shows `{"detail":"Not Found"}` and the log prints `GET / 404`: this is expected. The website runs on port 5173 (section 3).

What to expect:

* The server is ready in about 2 seconds and prints no warnings. Open <http://localhost:8000/api/health>: `{"status":"ok", ...}`.
* Models load on the first prediction for a dataset (about 2 s; IEEE-CIS about 9 s) and stay in memory. The very first request after a fresh install can take about 20 s, because Python compiles the libraries once.
* Interactive API documentation: <http://localhost:8000/docs> (Swagger UI). **The page loads its script from a CDN, so it needs internet access.** The raw description is at `/openapi.json` and works offline. These pages are off when `FRAUDLENS_COOKIE_SECURE=on` (a public HTTPS server) unless `FRAUDLENS_API_DOCS=on`.
* Saved results, accounts and the security log are stored in the PostgreSQL database `fraudlens`. To start again from empty, drop and re-create that database (the `CREATE DATABASE` line above, after `DROP DATABASE fraudlens;`).

**Create the first accounts** (once, from `backend`, while or before the server runs). There is no public sign-up page and no built-in password; each command asks for the password twice without showing it:

```bash
# Windows
.venv/Scripts/python.exe scripts/create_user.py admin --name "Team Admin" --role admin
.venv/Scripts/python.exe scripts/create_user.py analyst --name "Demo Analyst"

# macOS / Linux (with .venv activated)
python scripts/create_user.py admin --name "Team Admin" --role admin
python scripts/create_user.py analyst --name "Demo Analyst"
```

Passwords need 15 to 128 characters and must not be common or easy to guess (a few unrelated words work well). Administrators can add accounts under **People** in the profile menu. See [the password guidance](docs/SECURITY.md).

`requirements.txt` lists exact versions (Assignment 2's machine-learning pins plus FastAPI, uvicorn, python-multipart, httpx, pytest, and psycopg with its connection pool for PostgreSQL). PyTorch is **not** in it. `requirements-assistant.txt` lists the extra packages of the optional chatbot only (see section 9).

## 3. Front end: set up and run

All commands run from the `Assignment3/frontend` folder, **in a second terminal** (keep the back end running in the first). Node.js 20.19 or newer is needed (24 was tested; see section 1).

```bash
npm ci
npm run dev
```

If `npm run dev` prints *"The following dependencies are imported but could not be resolved ... Are they installed?"*, the installed packages are older than `package.json` (for example after pulling new code): run `npm ci` again, then `npm run dev`.

Open <http://localhost:5173>. (`npm ci` installs the exact versions in `package-lock.json`.) The development server uses port 5173 on purpose: the back end only accepts that origin by default (see section 8).

To check a production build:

```bash
npm run build      # writes frontend/dist (the largest file is the 4.6 MB Plotly chart library, loaded only when a chart is shown)
npm run lint       # must report no problems
```

The front end talks to port 8000 on the same host name as the page (`http://localhost:8000` when you open `http://localhost:5173`) unless `VITE_API_URL` says otherwise (section 8). Page and API must share a host name for the sign-in cookie to be sent.

## 4. Run the tests

From `backend` (with the virtual environment's Python):

```bash
PYTHONUTF8=1 .venv/Scripts/python.exe -m pytest tests -q          # everything: 530 tests, about 1 to 3 minutes
PYTHONUTF8=1 .venv/Scripts/python.exe -m pytest tests/test_api_*.py tests/test_service_*.py -q    # web layer only, about 1 minute
```

(On macOS: `python -m pytest tests -q`; `PYTHONUTF8` is only needed on Windows. In PowerShell run `$env:PYTHONUTF8=1` first.) The web tests need PostgreSQL: they use the database in `FRAUDLENS_TEST_DATABASE_URL` (never the app's own), work in fresh schemas named `t<random>_...` and drop them at the end. The tests need no network, no GPU and no PyTorch; the five tests that exercise Assignment 2's chatbot code skip themselves when PyTorch is absent. The model tests (`test_ml_*.py`) check that the scores equal Assignment 2's own prediction code.

Front end: `npm run lint` and `npm run build` (there are no unit tests; the redesigned pages were exercised in a browser at 1440, 820 and 390 px).

**Test results.** The whole system was tested on 5 December 2026 (build `ce69703` plus the fix for defect D-09, which adds 4 tests): 529 pytest tests passed and 5 skipped, 90 of 90 black-box system cases passed, 18 of 18 Selenium browser steps passed, JMeter showed 0% errors for 50 virtual analysts, and OWASP ZAP found no open High issue. See the [two-page summary](docs/testing/FraudLens_Test_Summary.pdf) and the [full test plan and report](docs/testing/FraudLens_Test_Report.pdf) (test cases, defects, evidence).

## 5. A quick tour

Start both servers and open <http://localhost:5173>.

On **Home**, inspect an example payment or try the score simulator. **About the project** lists the portfolios and team. Select **Open workspace** and sign in with an account from section 2.

[Home](docs/screens/home.png) · [Overview](docs/screens/overview.png) · [Check a payment](docs/screens/check.png) · [Risk result](docs/screens/result.png)

1. **Check a payment.** Open **Scoring setup** to choose a portfolio and model. Use **Browse samples** to start with a recorded payment, or enter details for a portfolio that supports manual input. Submit the payment to open its result.
2. **Risk result.** Read the saved score and its review cutoffs. Expand **Inspect factor impacts** to see how each input moved the score. **Analyse with AI** asks Lens why the payment reached its risk level and what to check next. **Ask Lens a question** opens the assistant with that result selected.
3. Back on **Check a payment**, select **Model performance** to inspect the evidence for the model used in the individual check.
4. In **Check a payment**, select **Live monitor** and **Start replay** to score recorded payments one by one. You can pause, resume or change the playback speed.
5. **Overview** shows the portfolio totals and high-risk payments awaiting review. Open **Visualization** for payment activity, risk distributions and the amount chart. Select **Category analysis** to investigate flagged groups or **Model benchmarks** to compare precision and recall.
6. **CSV upload & queue.** Select **Upload CSV** to score a batch, then open it in the queue. You can review an individual payment, compare two results or export the filtered list.
7. **Threshold explorer.** Start with the recommended cutoff or open **Plan for a review budget**. Enter how many validation payments your team could review, then preview a cutoff to see how many known frauds it caught.
8. **Models.** Rank models by a held-out test metric, or select **Validation vs. held-out test** to compare both sets of measurements for one model.
9. **Lens AI assistant.** Open Lens under **Analysis** for general questions or follow the link on a saved result for payment-specific questions. Model status shows whether the language model can answer.

The account menu contains **Settings**, **People**, **Analyst guide** and **Sign out**. People shows the project team and their responsibilities. Administrators also have **Workspace accounts** and **Security log** tabs. Settings lets you choose a theme and a sidebar or top bar. On a phone, the menu button opens the navigation drawer.

## 6. Folder structure

```
Assignment3/
  README.md                 this file
  docs/
    API.md                  reference of every endpoint (method, parameters, examples, errors)
    ARCHITECTURE.md         architecture overview and request flow
    SECURITY.md             how accounts, sessions and data are protected
    diagrams/               architecture and sequence diagrams (PNG with the draw.io source inside)
    screens/                screenshots used in this README
    testing/                test summary and full test plan and report (PDF)
  backend/
    requirements.txt        exact pins; requirements-assistant.txt: optional chatbot packages
    pytest.ini              test settings (two third-party warnings hidden, each explained)
    app/
      main.py               create_app(): CORS, request log, error handlers, routers
      config.py             settings from environment variables
      errors.py             every failure becomes one error shape
      db.py                 PostgreSQL: all SQL of the project
      routers/              HTTP endpoints, one file per resource (no model or pandas code)
      schemas/              Pydantic request and response models (also the OpenAPI documentation)
      services/             data_pack, feature_builder, model_registry, scoring, factors, history,
                            explanation, replay, analytics, thresholds, batch, export, assistant
    ml/                     Assignment 2 code and checkpoints, copied unchanged (never edit)
    llm/                    Assignment 2 chatbot code and adapter, copied unchanged (never edit)
    data/                   data pack: catalog, input schemas, samples, replay, validation scores
    scripts/                build_data_pack.py
    tests/                  pytest
  frontend/
    package.json, package-lock.json, vite.config.js, eslint.config.js
    src/
      main.jsx, App.jsx     entry point and routes
      layout/               app frame, navigation, API status badge
      pages/                Overview, Check, Result, Monitor, Queue, Thresholds, Models
      components/           shared components; components/charts: Plotly wrappers
      api/                  one module per resource, one shared Axios client
      hooks/, lib/          reusable hooks; formatting, validation, CSV and risk helpers
      styles/               design tokens and shared styles
      dev/                  style guide page, left out of the production build
```

## 7. How the AI models are integrated

* **The models are Assignment 2's, unchanged.** `backend/ml/` is a copy of Assignment 2's code and checkpoints. Nothing in it was edited. Scores equal Assignment 2's `predict.py` to 1e-9 (a test checks this on the stored samples).
* **Where the checkpoints live.** `backend/ml/checkpoint/<dataset>/<model>.joblib`, plus the IEEE-CIS blend and the Xente tuned Random Forest in `checkpoint/optimized_*`. `backend/data/catalog.json` lists every model with its threshold and Assignment 2 metrics.
* **How they are loaded.** `app/services/model_registry.py` loads a model on its first use and keeps it in memory (a dataset's models load together; one dataset takes 1 to 2 s, IEEE-CIS about 9 s). Nothing is loaded at start-up, which keeps start-up fast and memory low.
* **Which models.** All six datasets expose logistic regression, random forest, XGBoost, LightGBM, KMeans (distance score) and Isolation Forest (anomaly score). IEEE-CIS adds a boosted blend and its three members; Xente adds the tuned Random Forest (its final model); Xente, Sparkov and BankSim add an "amount gap" XGBoost and an expected-amount regressor. Each model keeps the alert threshold chosen in Assignment 2 on validation data. The risk level is low below the threshold, high from `high_threshold`, medium between.
* **How inputs become features.** The analyst never types model columns that only the server can know. `app/services/feature_builder.py` turns the form fields into the exact tables the models were trained on (for example `log_value = log1p(value)`, `is_credit`, the ratio to the previous mean amount), with the same column order and types, and fills history features from earlier payments the server scored for the same account, card or customer. IEEE-CIS has hundreds of anonymised columns, so it is scored from stored samples only. Input rules are in `data/schema/<dataset>.json`.
* **Explanations.** `app/services/factors.py` swaps each input for its typical value, scores the payment again, and reports the three inputs that moved the score most (Assignment 2's method). `explanation.py` writes them as a sentence that never claims fraud.
* **Rebuilding the data pack.** `backend/data/` is built by `backend/scripts/build_data_pack.py` from Assignment 2's processed tables and results. Rebuilding needs the Assignment 2 repository next to this one (`python scripts/build_data_pack.py --source ../../Assignment2/FraudLens-ML` from `backend`). **Running the app does not need Assignment 2**; the finished pack is included and was not rebuilt for this release.

## 8. Configuration

Back end (environment variables, all optional):

| Variable | Default | Meaning |
|---|---|---|
| `FRAUDLENS_DATABASE_URL` | none (required) | PostgreSQL address, normally in `backend/.env` |
| `FRAUDLENS_DB_SCHEMA` | `public` | PostgreSQL schema that holds the tables |
| `FRAUDLENS_TEST_DATABASE_URL` | none | the separate database the tests use |
| `FRAUDLENS_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | browser origins allowed to call the API, comma separated |
| `FRAUDLENS_VERSION` | `1.0.0` | version shown by `/api/health` |
| `FRAUDLENS_LOG_LEVEL` | `INFO` | log level |
| `FRAUDLENS_ASSISTANT` | `off` | `on` loads the optional chatbot's language model in the background |
| `FRAUDLENS_ASSISTANT_DEVICE` | CUDA GPU | torch device of the chatbot, for example `cuda:0` or `cpu` |
| `FRAUDLENS_SESSION_HOURS` | `8` | hours without activity after which a sign-in ends |
| `FRAUDLENS_SESSION_MAX_HOURS` | `24` | hours after which a sign-in ends even if it is in use |
| `FRAUDLENS_COOKIE_SECURE` | `off` | `on` makes the sign-in cookie HTTPS-only (`__Host-` prefix) and sends HSTS; turn it on whenever the app is served over HTTPS. Then only the `__Host-` cookie is accepted, so everyone signs in once more |
| `FRAUDLENS_API_DOCS` | follows `FRAUDLENS_COOKIE_SECURE` | `on` or `off` serves or hides `/docs`, `/redoc` and `/openapi.json`; by default they are on locally and off over HTTPS, so a public server does not show outsiders a map of the API |

Values in `backend/.env` are read at start-up; a variable set in the environment wins over the file. Example (macOS / Linux): `FRAUDLENS_SESSION_HOURS=1 python -m uvicorn app.main:app --port 8000`. In PowerShell: `$env:FRAUDLENS_SESSION_HOURS="1"` before the command.

Front end (build-time, in `frontend/.env`; copy `frontend/.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_URL` | the page's host on port 8000 | base URL of the back end (no trailing slash, no `/api`); use the same host name as the page |

If you serve the front end from another address or port, add that origin to `FRAUDLENS_CORS_ORIGINS`.

## 9. The optional chatbot

**Lens AI assistant** opens a dedicated conversation page. The result page’s **Analyse with AI** action requests an explanation and a next step for that payment. **Ask Lens a question** carries the same payment into the conversation. Lens uses the Assignment 2 GPT-2 XL model with its LoRA adapter and can return a cited library definition. The payment fact check surfaces discrepancies in the score, risk level, factors or review flag alongside the answer.

The assistant page shows the model’s status and enables messaging when it is online. If a chat or result analysis request fails, the interface displays the reason and offers a retry.

The model is **off by default**, so out of the box Lens only says it is switched off. It needs an NVIDIA GPU with about 6.4 GB free memory. The 6.4 GB base weights are not in the repository; they download from Hugging Face on first use. To enable it (from `backend`, Windows):

```bash
.venv/Scripts/python.exe -m pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130
.venv/Scripts/python.exe -m pip install -r requirements-assistant.txt
FRAUDLENS_ASSISTANT=on .venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
```

(For a machine without an NVIDIA GPU use the `cpu` index instead and also set `FRAUDLENS_ASSISTANT_DEVICE=cpu`; it is slow and needs about 7 GB.)

On a Mac with Apple silicon, install PyTorch without the `--index-url` option and use the Mac GPU (`mps`):

```bash
pip install torch==2.14.1
pip install -r requirements-assistant.txt
OMP_NUM_THREADS=1 FRAUDLENS_ASSISTANT=on FRAUDLENS_ASSISTANT_DEVICE=mps PYTORCH_ENABLE_MPS_FALLBACK=1 python -m uvicorn app.main:app --port 8000
```

The first start downloads about 6.4 GB of model weights; the log then prints `The assistant is ready`. The server starts at once and loads the model in the background; `/api/health` reports `loading`, then `ready` or `failed` with the reason in the log. On an RTX 3060 (12 GB) the model loads in about a minute and answers in 1.5 to 3.5 seconds. The tests use a tiny stand-in model, so they need no GPU. More detail: `backend/README.md`.

## 10. API overview

Thirty-two endpoints under `/api` using GET, POST, PUT and DELETE, with one error shape and matching HTTP status codes (400, 401, 403, 404, 405, 409, 413, 422, 429, 500, 503). All except health, sign-in and sign-out need a signed-in session. Full reference with parameters, examples and error codes: [`docs/API.md`](docs/API.md). Interactive: <http://localhost:8000/docs>.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | status, loaded models |
| `GET /api/datasets`, `.../{dataset}/schema`, `.../samples`, `.../samples/{id}` | datasets, models, form fields, samples |
| `POST /api/predictions` | score one payment and save it |
| `POST /api/predictions/compare` | score with every model (not saved) |
| `POST /api/predictions/batch` | score a CSV file (all or nothing) |
| `GET /api/predictions`, `.../export`, `.../{id}` | review queue, CSV export, one result |
| `PUT /api/predictions/{id}/review` | analyst decision and note |
| `DELETE /api/predictions/{id}` | delete a result (administrators) |
| `POST /api/predictions/{id}/scenario`, `GET .../agreement`, `.../profiles` | what-if rescoring, every model's score, similar samples |
| `GET /api/analytics/overview`, `/models`, `/review-patterns` | charts data, model metrics, review flows |
| `GET /api/thresholds/{dataset}` | precision and recall at any threshold |
| `GET /api/monitor/status`, `/stream` | live replay (Server-Sent Events) |
| `POST /api/assistant/chat`, `GET /api/assistant/status` | assistant |
| `POST /api/auth/login`, `/logout`, `GET /api/auth/me`, `PUT /api/auth/password` | sign in and out, my account |
| `GET`, `POST /api/users`, `PUT /api/users/{id}` | manage accounts (administrators) |
| `GET /api/audit` | security log (administrators) |

## 11. Known limits

* **Memory.** All 47 models together use about 1.9 GB. They load lazily per dataset, so normal use needs far less, but using every dataset in one session adds up.
* **First request per dataset is slow** (about 2 s; IEEE-CIS about 9 s; compare-all on IEEE-CIS several seconds). A fresh install is slower once (about 20 s) while Python compiles the libraries.
* **IEEE-CIS is sample-only.** It has hundreds of anonymised columns that cannot be typed by hand, so it is scored from 60 stored samples.
* **The replay over-represents fraud.** The live monitor replays 3,000 test-period payments with extra fraud cases so that alerts appear during a demonstration (for example 2.2% instead of the real 0.345% for Xente). The page says so; do not read its flag rate as a real-world rate. Known outcomes shown in samples and the replay are labelled demonstration data.
* **Synthetic datasets** (Sparkov, BankSim, Bank Account Fraud) are simulated; their scores look better than real ones would.
* **Thresholds** were chosen on validation data; the threshold explorer never uses test data and never changes stored results.
* **The chatbot was not run with the real language model** on the development machine (section 9).
* The Swagger page (`/docs`) needs internet access for its script.
* Everyone signed in sees the same review queue (one team); results record who checked and who reviewed them, by username.
* Accounts: no password reset by email (an administrator sets a new password), no sign-in through Google or similar, no two-step verification, and new passwords are not checked against online breach lists. The full list is in `docs/SECURITY.md`, section 13.
* `npm audit` reports four moderate findings in development tools (ESLint's `minimatch`). They do not reach the production build.
* The model files are about 350 MB; the whole `Assignment3` folder is about 420 MB, and about 400 MB when compressed, because the model files hardly compress.

## 12. Troubleshooting

| Problem | Cause and fix |
|---|---|
| `Address already in use` / port 8000 or 5173 busy | Another program uses the port. Close it, or start the back end with `--port 8001` and set `VITE_API_URL=http://localhost:8001` in `frontend/.env` (restart `npm run dev`). The front end must stay on 5173 unless you change `FRAUDLENS_CORS_ORIGINS`. `npm run dev` fails with "Port 5173 is already in use" on purpose. |
| The page shows "API offline" or a network error | The back end is not running, or the URL is wrong. Check <http://localhost:8000/api/health>. |
| Browser console shows a CORS error | The page's origin is not in `FRAUDLENS_CORS_ORIGINS` (for example you opened it on another host name or port). Add it, restart the back end. |
| First prediction fails, error mentions loading a model, `UnpicklingError`, or `version https://git-lfs` | The model files are Git LFS pointers. Run `git lfs install` and `git lfs pull`. |
| `pip install` fails on a package | Python is not 3.13. Check `python --version`; recreate `.venv` with 3.13. |
| `ModuleNotFoundError` when starting | The command is not using the virtual environment, or it was started outside `backend`. Run it from `backend` with `.venv/Scripts/python.exe -m uvicorn ...`. |
| Garbled characters or `UnicodeEncodeError` in the test output on Windows | Set `PYTHONUTF8=1` as shown in section 4. |
| The queue is empty | Nothing has been scored in this database yet; check a payment, upload a CSV, or run the monitor. |
| `No database is configured` or `connection refused` at start-up | `backend/.env` is missing or wrong, or PostgreSQL is not running. Check `FRAUDLENS_DATABASE_URL` (section 2) and that the PostgreSQL service is started. |
| `password authentication failed for user "fraudlens"` | The password in `backend/.env` differs from the one in `CREATE ROLE`. Fix it with `ALTER ROLE fraudlens PASSWORD '...';` in psql. |
| `Too many failed sign-ins` | Five wrong passwords for one username within 15 minutes trigger this limit. An administrator can see failed attempts in the security log under **People**. |
| The sign-in page says the username or password is not correct, but no account exists yet | Create one with `scripts/create_user.py` (section 2); it uses the same `backend/.env` as the server. |
| Signed in, but every page goes back to the sign-in page | The page and the API must use the same host name: open <http://localhost:5173> (not `127.0.0.1`) when `VITE_API_URL` is `http://localhost:8000`, or leave `VITE_API_URL` unset. |
| `/docs` shows a blank page | It loads its script from a CDN; check the internet connection, or read `/openapi.json` and `docs/API.md`. |
| The assistant says the language model is not loaded | That is the default (off). See section 9. |
