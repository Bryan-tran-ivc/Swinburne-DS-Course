# FraudLens back end

FastAPI service that scores payments with the Assignment 2 models. This file covers the back end only.

## Install, run, configure, test

These steps are in the main [README](../README.md): [set up and run](../README.md#2-back-end-set-up-and-run),
[settings and environment variables](../README.md#8-configuration) and [tests](../README.md#4-run-the-tests).
In short, from this folder: create a Python 3.13 virtual environment, `pip install -r requirements.txt`, then
`python -m uvicorn app.main:app --port 8000`. API reference: [docs/API.md](../docs/API.md); interactive
documentation at `/docs` (needs internet access for its script) and the raw description at `/openapi.json`.

* The model files (`ml/checkpoint/`) and the data pack (`data/`) must be present; the data pack is built by
  `scripts/build_data_pack.py` (needs Assignment 2's processed data, not needed to run the app).
* Start-up takes about 2 seconds: models load on the first prediction that needs them and then stay in memory.
* The ML tests (`test_ml_*.py`) take about 100 seconds, the web tests (`test_api_*.py`, `test_service_*.py`) about 30.
* `pytest.ini` hides two third-party deprecation warnings, each by its exact message and with the reason written
  next to it (Starlette's test client and `httpx`; pandas and Assignment 2's `utils/tables.py`, which must not be
  edited). The server hides the second one in `app/services/data_pack.py`.

## Layout

```
app/main.py          create_app(): CORS, request log, error handlers, routers found automatically
app/config.py        settings from environment variables
app/errors.py        every failure -> the single error shape
app/db.py            PostgreSQL (psycopg 3, connection pool): all SQL of the project
app/schemas/         Pydantic request/response models (also the OpenAPI documentation)
app/routers/         one file per resource; a new file with `router = APIRouter(...)` is included automatically
app/services/        data_pack, feature_builder, model_registry (package A) and scoring, history, factors,
                     explanation, dataset_views (web layer); auth (accounts, sessions, sign-in checks)
scripts/             build_data_pack.py; create_user.py (make an account, e.g. the first administrator)
tests/               pytest; tests/api_support.py holds the shared web-test fixtures (signed in as an admin)
```

## Adding an endpoint

Create `app/routers/<name>.py` with `router = APIRouter(prefix="/api/<name>", tags=["<name>"])`. Nothing else
needs editing, and the endpoint needs a signed-in user automatically (`main.PUBLIC_ROUTERS` lists the only
exceptions); add `dependencies=[Depends(auth.require_admin)]` for administrator-only routes. Call
`app.services.scoring.score_payment(...)` to score and save a payment, and raise
`app.errors.ApiError(status, code, message)` for errors; do not write SQL, pandas or model code in a router.

## Advanced endpoints (work package B2)

Interactive documentation of every route, with examples, is at `/docs`. Fraud is never claimed: a flag means
"review this".

| Method and path | What it does |
|---|---|
| `POST /api/predictions/batch` | Upload a CSV (multipart `file`, `dataset`, optional `model`). Limits: 2 MB, 2,000 data rows. Columns: the dataset's input field names plus optional `entity_id` and `base_sample_id` (`ieee_cis` needs `base_sample_id`). **All or nothing:** every row is validated first; one bad row gives a 422 with `error.rows` (row 1 = first data row, at most 200 listed, the total is in the message) and nothing is scored or saved. Otherwise 201 with `batch_id`, `summary` and `items`. |
| `GET /api/predictions/export` | The filters of `GET /api/predictions` (no paging); streams a `text/csv` attachment, newest first. Text cells starting with `=`, `+`, `-` or `@` get a leading apostrophe; numbers are untouched. |
| `GET /api/analytics/overview?dataset=` | KPIs and chart data from saved predictions of one dataset. Optional `source`, `from`, `to`, `category_field`. Per-minute series (latest 500 minutes), scatter (latest 2,000), fixed-bin `score_ratio` histogram. Zeros and empty lists when nothing is saved. |
| `GET /api/analytics/models?dataset=` | Assignment 2 metrics of every model of the dataset (final model first, regressor included); every dataset when `dataset` is left out. |
| `GET /api/thresholds/{dataset}?model=&threshold=` | Counts, precision, recall and F1 at a threshold and at the model's own, a 200-point curve and a score histogram. Validation scores only; read-only; cached per model. |
| `GET /api/monitor/stream` | Server-Sent Events replay (`dataset`, `model`, `interval_ms` 200-5000, `start_row`). Events `prediction` (SSE `id` = replay position), `end`, `error`, and a `: heartbeat` comment after 15 s of silence. Closing the connection stops the work. |
| `GET /api/monitor/status?dataset=` | Replay rows, frauds, replay and true test fraud rates, and a note that fraud is over-represented in the replay. |

How to try the stream: `curl -N "http://127.0.0.1:8000/api/monitor/stream?dataset=xente&interval_ms=500"`
(press Ctrl+C to stop; the server log shows the request ending).

Notes for maintainers:

* **Batch speed.** The whole file is scored by `scoring.score_batch`: every model is called once for all rows
  (score, factor copies, expected amount, KMeans group), the rows are saved in one transaction, and
  `score_payment` is the same code applied to one payment, so a batch result equals the results of entering the
  rows one by one (including factors, explanation and the `entity_id` history that builds up inside the file; the
  running history is kept in memory, seeded from the database). Measured on Windows, warm, 1,000 mixed Xente rows:
  186 to 202 s before (0.19 to 0.20 s per row), 10 s after on an idle machine and 22 to 23 s while other programs
  were using the CPU; 2,000 rows about twice that. Almost all of the remaining time is `feature_builder`
  building the model rows (about 9,000 swapped copies for the factors), and most of that is
  `data_pack.schema()` deep-copying the schema about five times per row; the models themselves need about 0.2 s.
  Two small differences from one-by-one scoring: all rows of a batch share one `created_at`, so the seconds since
  the previous payment of the same entity inside the file are 0, and `latency_ms` is the batch time divided by
  the number of rows.
* **Threshold comparison.** Scores in the data pack are float32, so `score >= threshold` is evaluated in float32;
  that reproduces Assignment 2's validation alert counts exactly (float64 is off by one for some models).
* **Monitor.** Scoring runs in a worker thread. If the client leaves while a payment is being scored, that one
  payment is deleted again, so nothing is saved after a disconnect. The stream reads the replay through
  `data_pack.replay_view` (the cached tuple, no copy), so starting or resuming a stream no longer pays the
  deep copy of 3,000 payments that `data_pack.replay` makes; the first stream of a dataset still reads the file.
* New SQL for these endpoints is in the last section of `app/db.py`.

## Assistant (work package C, optional)

The **Lens AI assistant** page opens a chat with Lens. The **Ask Lens a question** link on a saved result passes that payment into the conversation. Lens is
**optional and off by default**: the app, every other endpoint and all tests work without it, and PyTorch is not a
requirement of the main app.

| Method and path | What it does |
|---|---|
| `POST /api/assistant/chat` | Send a `message` (1–500 characters) and optional `prediction_id`. Returns `answer`, `source` (`assistant` or `library`), `warnings`, and numbered `sources`. An unknown prediction returns 404. An unavailable assistant returns 503. |
| `GET /api/assistant/status` | `{"status": "off" \| "loading" \| "ready" \| "failed", "detail", "model"}`. `GET /api/health` shows the same `status` as `assistant`. |

### How a question is answered

The v2 service uses the existing frozen GPT-2 XL and LoRA adapter. Library definitions are available while the assistant is ready, including when a result is selected. General banking questions search the consumer-banking supplement. Technical questions also search the licensed passages from the original index. Source numbers resolve to real titles, sections and links. Banking passages are source summaries with jurisdiction and attribution. When generation loses its citation, the service can display the source note directly. An unsupported banking question receives a coverage or account-access explanation.

Payment questions carry the saved result in the original training format and retain the numerical fact check. **Analyse with AI** shows the answers on the result page. Its risk explanation includes the ranked, one-input-at-a-time score comparisons recorded for that payment.

See [the v2 training record](llm/TRAINING_V2.md).

Each question is answered on its own, as in Assignment 2; there is no memory of earlier messages. One answer is
generated at a time: a request waits at most 15 s for its turn, and the model gets 60 s to answer. When it is busy,
too slow, fails or gives an empty answer, the request is a 503 `assistant_unavailable` and the chat offers Retry.

### Turn the language model on

The model needs an **NVIDIA GPU with about 6.4 GB of free memory**. On an RTX 3060 it loads in 40 to 75 seconds and
answers in 2 to 4 seconds with v1. v2's prompts are longer (up to about 900 tokens with three passages), so its
answers take longer; this has not been timed yet. The base weights (GPT-2 XL, 6.4 GB) are **not in the repository**: they download from
Hugging Face on first use (pinned revision) and then stay in the Hugging Face cache. The 44 MB trained adapter
(`llm/models/fraudlens_gpt2xl/adapter.pt`) is in the repository through Git LFS (`git lfs pull` if it is missing).

```bash
# 1. PyTorch (pick one; the versions are Assignment 2's)
.venv/Scripts/python.exe -m pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130   # NVIDIA GPU
#   .venv/Scripts/python.exe -m pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cpu # no GPU (slow)
# 2. the other packages
.venv/Scripts/python.exe -m pip install -r requirements-assistant.txt
# 3. start the server with the assistant on
FRAUDLENS_ASSISTANT=on .venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
```

The server starts at once and loads the model in a background thread: `/api/health` and
`/api/assistant/status` report `loading`, then `ready` (or `failed` with a reason, which is also in the server log).
The first run also downloads the GPT-2 tokenizer data (a few hundred KB) through `tiktoken`. Without a CUDA GPU the
assistant does **not** fall back to the CPU by itself, because that would download 6.4 GB and then be very slow;
set `FRAUDLENS_ASSISTANT_DEVICE=cpu` to try it anyway (needs about 7 GB of free memory).

`FRAUDLENS_ASSISTANT` and `FRAUDLENS_ASSISTANT_DEVICE` are described in the [settings table](../README.md#8-configuration).

### What happens without it

* Off (default): `status` is `off`, and every question is a 503 saying the assistant is switched off.
* `loading`: a 503 saying it is starting up, until the model is ready. A model that fails to load (no GPU, no
  network, no memory, missing packages, adapter not pulled) sets `failed` and logs the reason; the rest of the app
  keeps running and the chat says the assistant could not be started.
* The library search tests (`tests/test_library.py`) need neither PyTorch nor the model.
* The assistant tests (`tests/test_service_assistant.py`, `tests/test_api_assistant.py`) use a tiny random model
  and need no download; the tests that run Assignment 2's `generate` skip themselves when PyTorch or tiktoken is
  not installed.
