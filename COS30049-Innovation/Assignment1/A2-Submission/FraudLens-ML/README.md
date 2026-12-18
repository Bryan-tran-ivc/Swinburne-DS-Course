# FraudLens-ML: payment fraud detection (COS30049 Assignment 2, HCMC_Group 1.1)

FraudLens scores payments by how likely they are to be fraud, so that a bank's fraud analysts can review the riskiest first. This folder holds the processed datasets, the source code, the trained models and the results for Assignment 2.

- 7 datasets: 3 real (ULB, IEEE-CIS, Xente) as the main baseline, and 4 synthetic (PaySim, Sparkov, BankSim, Bank Account Fraud) for benchmarking only.
- 3 types of machine learning:
  - **Classification:** Logistic Regression (baseline), Random Forest, XGBoost and LightGBM.
  - **Clustering / unsupervised:** KMeans distance score and Isolation Forest.
  - **Regression:** a Random Forest regressor for a customer's expected amount.
- Two extra models for the real datasets with the richest structure: a boosted-tree blend with client features (IEEE-CIS) and a tuned Random Forest (Xente).
- The rules from the project plan:
  - data is split by time, never randomly
  - columns only known after a payment are removed
  - thresholds are chosen on validation data
  - each test set is scored once

## Contents

| Folder | What is in it |
|---|---|
| `preprocessed_df/` | **The processed datasets** (CSV): `train.csv`, `val.csv`, `test.csv` and `meta.json` for each dataset. `_label` is the fraud label (1 = fraud). |
| `preprocess_data/` | `data_loaders.py` cleans each raw dataset, builds the features and splits it by time. `build_preprocessed.py` writes `preprocessed_df/`. |
| `training_model/` | `models.py` (the six models), `run_benchmark.py` (train and test them), `winners.py` (the IEEE-CIS blend and the Xente tuned Random Forest), `expected_amount.py` (regression), `predict.py` (score new transactions). |
| `checkpoint/` | The trained models (`.joblib`), each saved with its alert threshold. `final_models.json` names the final model of each dataset. |
| `evaluation/` | `metrics.py` (scoring rules), `select_final_models.py`, `make_report.py`, `data_analysis.py`, `cluster_analysis.py`, `plots.py`. Also `results/` (every metric, log and report), `figures/` (all charts) and `sample_inputs/` (rows to try `predict.py` on). |
| `utils/` | `paths.py` (folder locations), `tables.py` (CSV reading and writing with exact column types), `checkpoints.py` (saving and loading models), `plot_style.py` (chart style). |
| `environment.yml`, `requirements.txt` | The conda environment and the exact package versions. |

The steps run in this order:

```
dataset/ (raw) -> preprocess_data/ -> preprocessed_df/ -> training_model/ -> checkpoint/ -> evaluation/
```

The raw downloads (`dataset/`, about 2 GB) are **not** included. They are only needed to rebuild `preprocessed_df/` from scratch (see "Further data processing").

## 1. Set up the environment (conda)

Tested on macOS (Apple silicon) with conda 26. Run all commands from this folder.

```bash
conda env create -f environment.yml
conda activate fraudlens
python -m pip install -r requirements.txt
```

The third command checks that every package is installed inside the new environment. It changes nothing if `conda env create` already installed them all; some conda setups skip packages that also exist in the base environment.

`environment.yml` installs Python 3.14, LightGBM 4.7.0 and XGBoost 3.4.1 from conda-forge, together with the OpenMP library they need. `requirements.txt` pins every other package to the version used for the results.

Check the setup:

```bash
python -c "import lightgbm, xgboost, catboost, sklearn, pandas; print('ok')"
```

Every script finds the other folders by itself, so run scripts as `python <folder>/<script>.py` from this folder.

## 2. Quick start: predict with the final models

```bash
python training_model/predict.py --dataset ulb      --input evaluation/sample_inputs/ulb.csv
python training_model/predict.py --dataset ieee_cis --input evaluation/sample_inputs/ieee_cis.csv
python training_model/predict.py --dataset xente    --input evaluation/sample_inputs/xente.csv
```

Each sample file holds 50 test rows (10 frauds first). The script prints how many rows it flagged, and, because the samples carry labels, also accuracy, precision, recall and F1. Example output:

```
model: XGBoost (ulb), alert threshold 0.7253
scored 50 rows; flagged 8 for review
against the labels: accuracy 0.9600, precision 1.0000, recall 0.8000, F1 0.8889 (TP 8, FP 0, FN 2)
```

## 3. Using a model for prediction

```bash
python training_model/predict.py --dataset <name> --input <file.csv> [--model <benchmark model>] [--output <scores.csv>]
```

| Option | Meaning |
|---|---|
| `--dataset` | `ulb`, `ieee_cis`, `xente`, `paysim`, `sparkov`, `banksim` or `baf` |
| `--input` | a CSV with the same columns as the table the model was trained on (see below); a `_label` column is optional |
| `--model` | leave out to use the dataset's final model, or pick one of `logistic_regression`, `random_forest`, `xgboost`, `kmeans`, `lightgbm`, `isolation_forest` |
| `--output` | where to save the scores; without it, the 10 highest-scoring rows are printed |

The output has one row per input row:

| Column | Meaning |
|---|---|
| `fraud_score` | Higher means more suspicious. |
| `flagged` | 1 when the score reaches the model's alert threshold. |
| `actual_label` | The `_label` value, when the input had one. |

**Input columns.**
- **Final models:** use the columns of `preprocessed_df/ulb/` for ULB, `preprocessed_df/ieee_cis_fraudsquad_history/` for IEEE-CIS and `preprocessed_df/xente_competition/` for Xente.
- **Benchmark models (`--model`):** use the columns of `preprocessed_df/<dataset>/`.
- Each folder's `meta.json` lists the columns and their types.

Example: score the whole Sparkov test set with LightGBM and save the result.

```bash
python training_model/predict.py --dataset sparkov --model lightgbm --input preprocessed_df/sparkov/test.csv --output sparkov_scores.csv
```

From your own Python code (run from this folder):

```python
from training_model.predict import load_scorer, read_input
score, threshold, info = load_scorer("xente")                  # final model of a dataset
rows = read_input("evaluation/sample_inputs/xente.csv", info["table"])
flags = score(rows) >= threshold
```

## 4. Train the models

Training reads the processed CSV tables in `preprocessed_df/`. Times are for an 11-core Apple M3 Pro with 18 GB of memory.

```bash
python training_model/run_benchmark.py                               # 6 models x 7 datasets, ~10 min
python training_model/winners.py --run xente ieee-history --report   # IEEE-CIS blend, Xente tuned RF, ~13 min
python training_model/expected_amount.py                             # expected-amount regression, ~6 min
python evaluation/select_final_models.py                             # choose each dataset's final model
python evaluation/make_report.py                                     # tables in evaluation/results/
python evaluation/data_analysis.py                                   # exploratory charts, ~15 s
python evaluation/cluster_analysis.py                                # clustering analysis, ~40 s
python evaluation/plots.py                                           # results charts, ~30 s
```

Subsets:

```bash
python training_model/run_benchmark.py --datasets ulb xente --models xgboost lightgbm
python training_model/expected_amount.py --datasets xente
```

What each training step does:
- **`run_benchmark.py`:**
  - Fits each model on the training rows, picks the alert threshold with the best F1 on the validation rows, and scores the test rows once.
  - Appends the results to `evaluation/results/runs.jsonl` and saves each model to `checkpoint/<dataset>/<model>.joblib`.
  - Re-running a pair replaces it in the report (the latest run wins).
- **`winners.py`:**
  - `ieee-history` builds per-client features from earlier transactions only and trains the IEEE-CIS boosted-tree blend (XGBoost, LightGBM and CatBoost, averaged).
  - `xente` trains the Xente tuned Random Forest and the other Xente candidates.
- **`expected_amount.py`:**
  - Tunes the Random Forest regressor on validation MAE (6 settings) and compares it with each customer's earlier average.
  - Tests the amount gap as a fraud signal.
- **`select_final_models.py`:**
  - Picks the candidate with the highest validation PR-AUC for each dataset; the test set plays no part.
  - Writes `checkpoint/final_models.json`, `evaluation/results/final_models.csv` and the sample inputs.

Main settings (all in the code, seed 42 everywhere):

| Setting | Value |
|---|---|
| Split | first 60% of time = train, next 20% = validation, last 20% = test (Sparkov: publisher's date split; Bank Account Fraud: months 0-4 / 5 / 6-7) |
| Class weights | Logistic Regression and Random Forest `balanced`; XGBoost and LightGBM `scale_pos_weight = sqrt(legit / fraud)` (chosen on validation PR-AUC) |
| Random Forest | 200 trees, `min_samples_leaf=2` |
| XGBoost | 400 trees, depth 6, learning rate 0.05, subsample 0.8 |
| LightGBM | 400 trees, 63 leaves, learning rate 0.05, `min_child_weight=1`, `reg_lambda=1` |
| KMeans | k from {3, 4, 5, 6, 8, 10} by silhouette on a training sample; score = distance to nearest centre / group's median distance |
| Isolation Forest | 200 trees |
| Regressor | Random Forest, 100 trees; leaf size and features per split tuned on validation |
| Threshold | best F1 on validation |

## 5. Further data processing

The processed tables are in `preprocessed_df/` already, so this step is optional.

- **To change features or cleaning:** edit `preprocess_data/data_loaders.py`, then rebuild the tables.
- **The IEEE-CIS blend and the Xente tuned Random Forest** keep their own feature tables (`preprocessed_df/ieee_cis_fraudsquad_history/` and `preprocessed_df/xente_competition/`). They rebuild them from the raw files when those folders are deleted.

Download the raw data with the Kaggle command-line tool and your own Kaggle API key. For IEEE-CIS, accept the competition rules on Kaggle first. Unzip each download in its folder.

```bash
kaggle datasets download -d mlg-ulb/creditcardfraud -p dataset/ulb
kaggle competitions download -c ieee-fraud-detection -f train_transaction.csv -p dataset/ieee_cis
kaggle competitions download -c ieee-fraud-detection -f train_identity.csv -p dataset/ieee_cis
kaggle datasets download -d atwine/xente-challenge -f training.csv -p dataset/xente
kaggle datasets download -d ealaxi/paysim1 -p dataset/paysim
kaggle datasets download -d kartik2112/fraud-detection -p dataset/sparkov
kaggle datasets download -d ealaxi/banksim1 -f bs140513_032310.csv -p dataset/banksim
kaggle datasets download -d sgpjesus/bank-account-fraud-dataset-neurips-2022 -f Base.csv -p dataset/baf
```

Then rebuild the tables, and train again (step 4):

```bash
python preprocess_data/build_preprocessed.py                      # all datasets, ~2 min
python preprocess_data/build_preprocessed.py --datasets xente     # one dataset
```

What `data_loaders.py` does to every dataset:
1. Joins tables where needed: IEEE-CIS transactions with identities, and Sparkov's two files.
2. Removes leakage, IDs and personal details. Examples are PaySim's balances after the transfer and the simulator's own fraud flag.
3. Turns amounts into `log(1 + amount)`, and adds hour, weekday and per-customer **history features** built from earlier transactions only:
   - the previous average amount
   - the amount divided by that average
   - the time since the previous payment
   - the count and total of payments in the last day (last week for BankSim)
4. Splits by time with no overlap.

Missing values, scaling and category encoding happen inside each model's pipeline, fitted on training rows only.

## 6. Results

Final model of each dataset, chosen on validation PR-AUC, with its test results:

| Dataset | Final model | Accuracy | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|
| ULB | XGBoost | 0.9996 | 0.891 | 0.760 | 0.820 |
| IEEE-CIS | Boosted-tree blend with client features | 0.9720 | 0.624 | 0.469 | 0.536 |
| Xente | Tuned Random Forest | 0.9991 | 1.000 | 0.727 | 0.842 |
| PaySim | Random Forest | 1.0000 | 1.000 | 0.997 | 0.999 |
| Sparkov | XGBoost | 0.9994 | 0.944 | 0.910 | 0.927 |
| BankSim | XGBoost | 0.9977 | 0.918 | 0.861 | 0.889 |
| Bank Account Fraud | XGBoost | 0.9809 | 0.275 | 0.222 | 0.246 |

Accuracy is close to 1 everywhere because fraud is rare: flagging nothing already scores 0.966 to 0.999. Compare models on precision, recall and F1.

All results are in `evaluation/results/`:

| File | What it holds |
|---|---|
| `RESULTS.md` | Every model on every dataset. |
| `WINNERS.md` | The IEEE-CIS blend and Xente tuned Random Forest runs. |
| `final_models.csv` | The final model of each dataset. |
| `regression_metrics.csv` | The regression. |
| `cluster_profiles.csv` | The clustering. |
| `eda_summary.csv` | The data analysis. |

The charts are in `evaluation/figures/`.

Re-running everything reproduces every score, with one exception: KMeans on Sparkov can move by about 0.0004 in F1, because multi-threaded arithmetic is not exactly repeatable.

## 7. Notes

- **Memory.** IEEE-CIS is the largest table (590,540 rows, 433 features). Every script loads one dataset at a time, and 16 GB of memory is enough.
- **Data sources and licences.**
  - ULB, PaySim, BankSim, Sparkov and Bank Account Fraud are public Kaggle datasets.
  - IEEE-CIS is used under the Kaggle competition rules (academic use, no redistribution).
  - Xente comes from the Zindi Xente Fraud Detection Challenge, through the Kaggle copy `atwine/xente-challenge`.
- **Credits.** The IEEE-CIS blend and the Xente tuned Random Forest are our own implementations of published descriptions (Deotte and Yakovlev 2019; Zindi 2019), not copies of anyone's code. The sources are listed at the top of `training_model/winners.py`.
