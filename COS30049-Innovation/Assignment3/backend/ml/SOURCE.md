# Source of backend/ml

Everything in this folder is a **byte-for-byte copy** of `Assignment2/FraudLens-ML` at Assignment 2 commit `71a6159`
("docs(asm2): update assignment quick start"). Nothing here is edited: the saved models are pickles that refer to the
Assignment 2 classes by module name (`training_model.models.FraudModel`), so the layout and code must stay as it was.
`backend/ml` has to be on `sys.path` (`app/services/model_registry.py` and `tests/conftest.py` do that).

To refresh the copy, copy the same files again from Assignment 2 and rebuild the data pack with
`python scripts/build_data_pack.py`.

## What was copied

| Folder | Files | Why |
|---|---|---|
| `training_model/` | all (`models.py`, `predict.py`, `optimized_models.py`, `expected_amount.py`, `export_risk_results.py`, `run_benchmark.py`, `__init__.py`) | `models.py` holds the pickled classes; `predict.py` is the reference the scores are tested against; the others make the imports succeed |
| `utils/` | all (`checkpoints.py`, `paths.py`, `tables.py`, `plot_style.py`, `__init__.py`) | `checkpoints.py` fixes XGBoost loading on Windows; `tables.py` is the typed CSV reader |
| `preprocess_data/` | all (`data_loaders.py`, `build_preprocessed.py`, `__init__.py`) | imported by `optimized_models.py` and `expected_amount.py` |
| `evaluation/` | `__init__.py`, `metrics.py` | the only evaluation module the copied code imports |
| `evaluation/sample_inputs/` | the six `<dataset>.csv` files | Assignment 2's ready-made rows; the parity tests score them |
| `checkpoint/` | everything (`final_models.json` and the `.joblib` models of `baf`, `banksim`, `ieee_cis`, `optimized_ieee_cis`, `optimized_xente`, `sparkov`, `ulb`, `xente`), about 350 MB; no `catboost_info/` | the trained models and their alert thresholds |
| `preprocessed_df/<table>/` | `meta.json` only, for `baf`, `banksim`, `ieee_cis`, `ieee_cis_optimized`, `sparkov`, `ulb`, `xente`, `xente_optimized` | column names and types of every table; the CSV files are not copied |

## Full file list

- `checkpoint/final_models.json`
- `evaluation/__init__.py`
- `evaluation/metrics.py`
- `evaluation/sample_inputs/baf.csv`
- `evaluation/sample_inputs/banksim.csv`
- `evaluation/sample_inputs/ieee_cis.csv`
- `evaluation/sample_inputs/sparkov.csv`
- `evaluation/sample_inputs/ulb.csv`
- `evaluation/sample_inputs/xente.csv`
- `preprocess_data/__init__.py`
- `preprocess_data/build_preprocessed.py`
- `preprocess_data/data_loaders.py`
- `preprocessed_df/baf/meta.json`
- `preprocessed_df/banksim/meta.json`
- `preprocessed_df/ieee_cis/meta.json`
- `preprocessed_df/ieee_cis_optimized/meta.json`
- `preprocessed_df/sparkov/meta.json`
- `preprocessed_df/ulb/meta.json`
- `preprocessed_df/xente/meta.json`
- `preprocessed_df/xente_optimized/meta.json`
- `training_model/__init__.py`
- `training_model/expected_amount.py`
- `training_model/export_risk_results.py`
- `training_model/models.py`
- `training_model/optimized_models.py`
- `training_model/predict.py`
- `training_model/run_benchmark.py`
- `utils/__init__.py`
- `utils/checkpoints.py`
- `utils/paths.py`
- `utils/plot_style.py`
- `utils/tables.py`
- `checkpoint/<dataset>/*.joblib` (44 model files)
