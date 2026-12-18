# Source of backend/llm

This folder started as a **byte-for-byte copy** of the chatbot in `Assignment2/FraudLens-LLM` at Assignment 2 commit
`71a6159` ("docs(asm2): update assignment quick start"). Assignment 3 then added v2, a new adapter that cites library
passages (see `TRAINING_V2.md` and "Added for v2" below). The copied files are unchanged except
`src/fraudlens_llm/evaluate.py` (adds `--sourced`) and `small_talk.py` (the Vietnamese replies were removed in both
assignments).
`app/services/assistant.py` puts this folder on `sys.path` (the code imports `src.fraudlens_llm` and `vendor.rasbt`
by those names) and imports it only when the optional assistant is used.

The base model weights (GPT-2 XL, 6.4 GB) are **not** here; they download from Hugging Face on first use, at the
revision pinned in `models/fraudlens_gpt2xl/model_config.json`. `models/fraudlens_gpt2xl/adapter.pt` (44 MB, the
trained LoRA adapter) is tracked with Git LFS.

## What was copied

| Path | Why |
|---|---|
| `src/__init__.py`, `src/fraudlens_llm/` (`__init__.py`, `data.py`, `evaluate.py`, `model.py`, `small_talk.py`, `train.py`) | the prompt format, `generate`, the fact check, the model builder and the small-talk replies |
| `vendor/__init__.py`, `vendor/rasbt/` (`__init__.py`, `ch03.py`, `ch04.py`, `appendix_e.py`, `LICENSE.txt`, `SOURCE.md`) | Sebastian Raschka's `GPTModel` and LoRA layer, unmodified, with their Apache-2.0 licence |
| `models/fraudlens_gpt2xl/` (`adapter.pt`, `model_config.json`, `data_manifest.json`, `PROVENANCE.txt`) | the trained adapter and the pinned base-model revision |
| `configs/kaggle_t4.json` | the pinned sources and training settings |
| `data/ATTRIBUTION.md`, `data/licenses/` (`Apache-2.0.txt`, `CDLA-Sharing-1.0.html`) | dataset credits and licences |

Not copied: `chat.py`, `evaluate.py`, `train.py` (command-line entry points), `prepare_data.py`,
`make_fraudlens_pairs.py`, the training data (`data/prepared_fraudlens/`), notebooks, results, docs and tests.

## Added for v2 (Assignment 3)

| Path | What |
|---|---|
| `src/fraudlens_llm/library.py` | BM25 search over the source library, the "Sources:" context, reading `[n]` |
| `library/sources.json`, `library/chunks.json`, `build_library.py` | the documents the chatbot may cite, their passages, and the builder |
| `make_v2_data.py`, `data/prepared_v2/` | the v2 training data and its builder |
| `configs/kaggle_t4_v2.json`, `notebooks/Kaggle_2xT4_training_v2.ipynb`, `train.py`, `evaluate.py`, `docs/evaluation_scenarios.json`, `requirements-train.txt` | training and evaluating v2 on Kaggle |
| `models/fraudlens_gpt2xl_v2/` | the trained v2 adapter (added after training; the app uses v1 until it exists) |
