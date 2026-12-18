# AI handover: FraudLens, COS30049 Assignment 2 (HCMC_Group 1.1)

Read this before touching anything. It records the current state as of **5 November 2026**: what exists, where it is, the rules to keep, how to run everything, what was verified, known traps and what is still open.

**Assignment 2 is due Sunday 8 November 2026, 23:59.**

---

## 1. The project in one paragraph

FraudLens is a machine learning system that scores payments by fraud risk, so a bank's **fraud analyst** (primary user) can review the riskiest first and a **fraud operations lead** (secondary user) can watch alert volume.

Assignment 2 is the machine learning part:
- data collection and processing
- analysis
- model selection
- evaluation
- report

Assignment 3 (later) is the web application: FastAPI backend and React frontend.

The plan everything follows is `Assignment1/hcmc-group-1.1-ProjectManagementPlan.pdf`.

The group:

| Member | Student ID | Role |
|---|---|---|
| Tran Quang Huy | 106212636 | Team leader; data science lead |
| Chau Chanh Nghi | 106216641 | Machine learning lead |
| Le Thanh Hoang Minh | 106216845 | Backend and integration lead |
| Ngo Gia Hy | 106217563 | Design and frontend lead |

The tutor is listed in the plan as lecturer: Nguyen Trong Hoang.

## 2. Rules and preferences the user has set (keep all of them)

- **Folder location.** Keep experiments and data **out of the repo** `cos30049-1-sept2026-assignment-1-group-1`, including its Assignment 2 folder. Work in sibling folders under `Assignment1/`.
- **Folder layout.** `FraudLens-ML/` uses exactly these folders, from a photo the user supplied: `checkpoint`, `dataset`, `evaluation`, `preprocess_data`, `preprocessed_df`, `training_model`, `utils`. New files go into these folders.
- **Scope.** Stay within the project plan.
- **Datasets.**
  - Real data is the main baseline: ULB, IEEE-CIS, Xente.
  - Synthetic data is for benchmarking only: PaySim, Sparkov, BankSim, Bank Account Fraud.
  - Datasets are never combined; each has its own split and results.
- **Metrics.** Always report accuracy, precision, recall and F1 (plus PR-AUC).
- **Report format.** **LaTeX**, with data visualisations, and **never Aptos, Calibri or Arial** (text or charts).
- **IEEE-CIS and Xente final models.** Show only the higher-scoring model, under plain names: **"Boosted-tree blend"** (IEEE-CIS) and **"Tuned Random Forest"** (Xente).
  - **No notes, sections or comparisons about competition winners** in the report.
  - Keep the citations (Deotte 2019; Deotte and Yakovlev 2019; Zindi 2019). These models adapt published methods, and the spec requires credit.
- **Dashboard.** The shared dashboard still uses the old winners wording. The user said **"Leave it"**, so don't change it unless asked.
- **Language model.** The plan's small language model for explanations (change request 3) was offered; the user said **"Not now"**.
- **Generative AI.** The user says the teacher permits generative AI for Assignment 2, but the published spec says otherwise. The report's Appendix A AI statement is marked for the group to confirm.
- **Don't fabricate group records.** Never write meeting minutes or contribution forms; they are records of the group's real meetings and work.

## 3. Where everything is

All paths are under `/Users/huytran/Swinburne/MAJOR/COS300490-Innovation/Assignment1/`.

| Path | What it is |
|---|---|
| `A2-Submission/hcmc-group-1.1-AI4Cyber-Report.pdf` | **Deliverable**: the report, 20 pages, 2,795 words in Sections 1-8 including captions (limit 3,000) |
| `A2-Submission/hcmc-group-1.1-AI4Cyber-Code.zip` | **Deliverable**: 867 MB (2.6 GB unpacked). It holds the processed CSVs, code, checkpoints, results, charts, README, `environment.yml` and `requirements.txt`, but no raw data. |
| `A2-Submission/FraudLens-ML/` | An unzipped copy of an **older** zip, created by the user, not by an AI session. Not a deliverable; don't upload it. Don't delete it without asking. |
| `FraudLens-ML/` | The working project (code, data, models, results), detailed in section 4 |
| `FraudLens-Report/` | The LaTeX report source, detailed in section 7 |
| `hcmc-group-1.1-ProjectManagementPlan.pdf` | The Assignment 1 plan, which sets the scope |
| `hcmc-group-1.1-MeetingMinutes.pdf`, `hcmc-group-1.1-ContributionForm.pdf` | Assignment 1 records. Assignment 2 needs new ones, written by the group. |
| Dashboard | https://claude.ai/artifact/GCQr5FnnKW6fzCu437T9UW ("FraudLens model comparison", made from the Dashboard artifact type) |

Persistent memory for this project is in `~/.claude/projects/-Users-huytran-Swinburne-MAJOR-COS300490-Innovation-Assignment1/memory/`.

## 4. `FraudLens-ML/` layout

```
dataset/            raw downloads, 2.0 GB, git-ignored, not in the zip
                    (ulb, ieee_cis, xente, paysim, sparkov, banksim, baf)
preprocess_data/    data_loaders.py: load, clean, history features, time split
                    build_preprocessed.py: writes preprocessed_df/
preprocessed_df/    2.1 GB of CSV: <dataset>/{train,val,test}.csv + meta.json
                    (column dtypes, feature lists, split rule)
                    ieee_cis_fraudsquad_history/: IEEE-CIS final model's feature table
                    xente_competition/: Xente final model's input table
training_model/     models.py: the 6 benchmark models (FraudModel wrapper)
                    run_benchmark.py: train, choose threshold on val, test once, save
                    winners.py: IEEE-CIS boosted-tree blend and Xente tuned RF (+ other candidates)
                    expected_amount.py: Random Forest regressor (plan work package 2.4.3)
                    predict.py: score a CSV with any saved model
checkpoint/         394 MB of .joblib models, each saved with its threshold
                    final_models.json: final model per dataset
                    winners_ieee_cis/history_only.joblib, winners_xente/*.joblib
                    catboost_info/: CatBoost logs (not in the zip)
evaluation/         metrics.py, select_final_models.py, make_report.py,
                    data_analysis.py, cluster_analysis.py, plots.py
                    results/: CSV, JSONL and Markdown results and logs
                    figures/: 17 charts as PDF + PNG
                    sample_inputs/: 50 rows per dataset for predict.py
utils/              paths.py, tables.py (typed CSV read/write), checkpoints.py, plot_style.py
README.md           the submission README (conda setup, processing, training, prediction)
environment.yml, requirements.txt
```

**Imports.** Each entry script inserts the project root into `sys.path`. Run scripts from `FraudLens-ML/` as `python <folder>/<script>.py`; imports look like `from preprocess_data import data_loaders as dl`.

## 5. Environments

- **Working venv.**
  - `FraudLens-ML/.venv`, Python 3.14.6, packages pinned in `requirements.txt` (pandas 3.1.1, numpy 2.5.4, scikit-learn 1.9.1, xgboost 3.4.1, lightgbm 4.7.0, catboost 1.2.10, matplotlib 3.11.2, pyarrow 26.0.1).
  - LightGBM in the venv loads Homebrew's `libomp`.
- **Conda (the spec requires conda instructions).** Run these three commands:
  1. `conda env create -f environment.yml`
  2. `conda activate fraudlens`
  3. `python -m pip install -r requirements.txt`

  Notes on the conda setup:
  - LightGBM and XGBoost come from **conda-forge** so they link to the environment's own OpenMP. The pip wheels look only in Homebrew and MacPorts paths.
  - The third command is needed because on this Mac `conda env create` leaks `/opt/anaconda3` base packages into its pip step and skips `six`, `cycler` and `cloudpickle`.
  - This setup was tested in a clean environment.
- **LaTeX.** No TeX is installed on the Mac. Earlier sessions installed **Tectonic** with conda-forge into a session scratch folder, which is gone now. To compile again, use either:
  - `conda create -p <somewhere> -c conda-forge tectonic` then `tectonic main.tex`, or
  - upload `FraudLens-Report/FraudLens-Report-Overleaf.zip` to Overleaf.
- **Kaggle.** The CLI uses `~/.kaggle/credentials.json`. Never read or print it.

## 6. Method (the plan's rules; don't break them)

- **Time split.** First 60% of each period trains, the next 20% validates, the last 20% tests (`_time_cutoffs`).
  - Sparkov: the publisher's files (fraudTest = test; last 20% of fraudTrain = validation).
  - Bank Account Fraud: months 0-4 / 5 / 6-7.
- **Leakage and personal data removed.** Examples: PaySim `newbalance*` and `isFlaggedFraud`, IDs, names, addresses, DOB (replaced by age), constant columns.
- **History features use earlier rows only** (`_history` in data_loaders.py):
  - expanding previous mean amount
  - amount / previous mean
  - seconds since the previous payment
  - count and sum over a trailing window, `rolling(..., closed="left")`: 1 day, or 7 days for BankSim
- **Preprocessing** (impute, scale, encode) sits inside sklearn pipelines fitted on training rows only.
  - Trees read NaN natively and get ordinal codes.
  - Logistic Regression and KMeans get median imputation, scaling and one-hot encoding (max 30 levels).
- **Class weights.** Logistic Regression and Random Forest use `balanced`. XGBoost and LightGBM use `scale_pos_weight = sqrt(neg/pos)`, plus LightGBM `min_child_weight=1, reg_lambda=1`. The full ratio made LightGBM collapse on ULB and Xente.
- **Threshold** is the best F1 on validation. **The test set is scored once.**
- **Final model** is the highest **validation** PR-AUC (`select_final_models.py`); the test set plays no part in the choice.
  - Excluded: the IEEE-CIS "as published" version, which uses later rows.
  - Excluded: "client averaging", which needs labels at scoring time.
- **Reproducibility.** Seed 42 everywhere. `utils/tables.py` stores dtypes in `meta.json` and reads CSV with `float_precision="round_trip"`, so reloads are cell-for-cell identical.

## 7. The report (`FraudLens-Report/`)

- `main.tex`: article class, A4.
  - Fonts: `newpxtext/newpxmath` (TeX Gyre Pagella) for text, Inconsolata for monospace.
  - Under XeTeX/Tectonic, Inconsolata is loaded **by file name** through `\setmonofont{Inconsolatazi4-Regular.otf}`. The `beramono` and `inconsolata` packages silently fall back to roman there.
  - Citations: natbib author-year with a manual `thebibliography` in Harvard style.
- `make_tables.py`:
  - Builds `tables/*.tex` from `FraudLens-ML/evaluation/results/*.csv` and copies `evaluation/figures/*.pdf` into `figures/`.
  - Run it with `../FraudLens-ML/.venv/bin/python make_tables.py`.
- `count_words.py`: counts Sections 1-8 (body + captions) and writes `wordcount.tex` for the cover. Run it before compiling.
- Build: `python3 count_words.py && tectonic main.tex`, then copy `main.pdf` to `A2-Submission/hcmc-group-1.1-AI4Cyber-Report.pdf`.
- Sections follow the spec:
  - Title page with group, IDs and tutor
  - 1 Introduction (users)
  - 2 Problem Framing
  - 3 Data Collection
  - 4 Data Processing
  - 5 Data Analysis (7 exploratory charts)
  - 6 Model Selection
  - 7 Implementation (7.1 technical, 7.2 evaluation)
  - 8 Conclusion
  - Bibliography
  - Appendices: A (AI use, to confirm), B (synthetic results), C (commands)
- **Tables are generated; the numbers in the prose were checked by hand against the CSVs.** If any result changes, re-check the prose numbers in Sections 5, 7.2 and 8.

## 8. How to run everything (from `FraudLens-ML/`)

Times are for an 11-core M3 Pro with 18 GB of memory.

```bash
python preprocess_data/build_preprocessed.py            # only needs raw dataset/; ~2 min
python training_model/run_benchmark.py                  # 6 models x 7 datasets, ~10 min
python training_model/winners.py --run xente ieee-history --report   # ~13 min (IEEE-CIS ~12)
python training_model/expected_amount.py                # regression, ~6 min
python evaluation/select_final_models.py                # final_models.json + sample inputs
python evaluation/make_report.py                        # RESULTS.md and CSVs
python evaluation/data_analysis.py                      # 7 exploratory charts, training rows only
python evaluation/cluster_analysis.py                   # k selection, profiles, seed stability
python evaluation/plots.py                              # 10 results charts
python training_model/predict.py --dataset xente --input evaluation/sample_inputs/xente.csv
```

- **Results logs.** Runs append to `runs.jsonl` and `winners_runs.jsonl`; reports use the latest record per key.
- **Memory.** Run heavy jobs one at a time. The 18 GB Mac copes with one IEEE-CIS job plus light work.
- **Self-check in `plots.py`.** It re-scores the final models from the saved files and **asserts** that the confusion counts match the logs. A failure means the saved models and the logs disagree.
- **Rebuilding the zip.** Run from `Assignment1/`:

```bash
zip -r -q -6 A2-Submission/hcmc-group-1.1-AI4Cyber-Code.zip FraudLens-ML/README.md FraudLens-ML/environment.yml FraudLens-ML/requirements.txt FraudLens-ML/preprocess_data FraudLens-ML/training_model FraudLens-ML/evaluation FraudLens-ML/utils FraudLens-ML/preprocessed_df FraudLens-ML/checkpoint -x "*/__pycache__/*" "*.DS_Store" "FraudLens-ML/checkpoint/catboost_info/*" "FraudLens-ML/evaluation/results/winners_ieee_log_failed_run.txt"
```

## 9. Results (test set)

| Dataset | Final model | Accuracy | Precision | Recall | F1 | Logistic Regression F1 |
|---|---|---:|---:|---:|---:|---:|
| ULB | XGBoost | 0.9996 | 0.891 | 0.760 | 0.820 | 0.787 |
| IEEE-CIS | Boosted-tree blend | 0.9720 | 0.624 | 0.469 | 0.536 | 0.341 |
| Xente | Tuned Random Forest | 0.9991 | 1.000 | 0.727 | 0.842 | 0.688 |
| PaySim | Random Forest | 1.0000 | 1.000 | 0.997 | 0.999 | 0.307 |
| Sparkov | XGBoost | 0.9994 | 0.944 | 0.910 | 0.927 | 0.439 |
| BankSim | XGBoost | 0.9977 | 0.918 | 0.861 | 0.889 | 0.804 |
| Bank Account Fraud | XGBoost | 0.9809 | 0.275 | 0.222 | 0.246 | 0.212 |

**Accuracy.** Flagging nothing already scores 0.966-0.999, so compare models on F1 and PR-AUC.

**Explained oddities.**
- **PaySim** is near-perfect because 99.2% of its frauds move the sender's whole balance; this is a simulator artefact.
- **IEEE-CIS** loses PR-AUC from validation to test for every model (drift).
- **Xente's** validation window has only 36 small frauds, mostly one provider, so validation understates test performance.

**Unsupervised models.** KMeans and Isolation Forest are weak as detectors (test PR-AUC at most 0.13 on ULB and IEEE-CIS).

**Regression.**
- The Random Forest regressor beats the customer's earlier average and the overall median on Xente, Sparkov and BankSim. R² on Xente is 0.69 against 0.15.
- The amount gap adds nothing to XGBoost. It is kept only on Sparkov, where the gain is +0.0002 validation PR-AUC.
- On its own, the gap doubles PR-AUC on BankSim (0.64 against 0.34).

**Clustering.** k = 3 on the real datasets, stable across seeds (ARI 0.87-1.00). Small Sparkov and BankSim groups reach 48-64% fraud.

## 10. What has been verified

- The CSV round trip is identical to freshly built data for all 7 datasets (`assert_frame_equal`, exact).
- After the folder restructure, all 42 benchmark runs matched the backup, except Sparkov KMeans: F1 is off by 0.0004 from multi-threaded floating point.
- IEEE-CIS history-only and all Xente candidates re-ran identical to before. Re-scoring the final models from the saved files matches the logs.
- The submission zip was unzipped into an empty folder and run in a fresh conda environment from `environment.yml`, with **no raw data**:
  - predictions for all 3 real final models
  - retraining of Xente (benchmark, the Xente models, regression), with identical scores
  - final-model selection and charts
- The PDF embeds only TeX Gyre Pagella, NewPX math, Latin Modern, Inconsolata and DejaVu Sans (charts); no Aptos, Calibri, Arial or Helvetica.

## 11. Traps already hit (don't repeat them)

- **pandas 3**:
  - Text columns are `str`, not `object`; use `is_numeric_dtype`.
  - `groupby().rolling()` returns a (key, time) index; map results back by position (see `_history`).
  - `astype(str)` keeps NaN, so `_join` in winners.py uses `fillna("nan")` with `dropna=False` in groupbys.
- **Parquet and CSV** both turn object columns into `str`. `tables.py` records `object` dtypes and restores them; IEEE-CIS needs this.
- **Shared y-axes** in multi-panel charts: every panel must have the same rows. A 6-row panel next to 7-row panels was once mislabelled.
- **zsh** doesn't split a command stored in a variable (`$PY script.py` fails). Use a function.
- **Wide pandas frames.** Add many columns with `pd.concat`, not repeated `df[c] = ...` (PerformanceWarning).
- **Test-period selection.** Don't select models or thresholds on test data; it breaks the plan's rule and the report's claims.
- **IEEE-CIS licence.** The data is under Kaggle competition rules: academic use, no redistribution. Never push data to GitHub.

## 12. Open items

**For the group to do (not an AI):**
- Assignment 2 meeting minutes (at least one per week) and the contribution form signed by all members, as separate PDFs.
- Confirm the tutor name on the cover ("Nguyen Trong Hoang", taken from the plan's "Lecturer" field).
- Confirm, edit or remove the Appendix A AI statement; keep the teacher's permission in writing.
- Upload only the `.pdf` and `.zip` from `A2-Submission/`.

**Possible AI follow-ups (only if the user asks):**
- **Smaller zip.** If Canvas rejects 867 MB, drop the non-final Random Forest checkpoints, which retrain in minutes (about 210 MB saved). Possibly also the IEEE-CIS benchmark table (`preprocessed_df/ieee_cis`, 63 MB zipped), if the user accepts losing the six-model IEEE-CIS retrain from the zip.
- **The plan's small language model** for plain-language explanations (change request 3; the plan says the tutor asked for it in Assignment 2). It is not built, and the user said "Not now".
- **Renaming code** `winners.py`, `WINNERS.md`, `winners_*` folders and the `source` keys to neutral names. They were left alone to avoid touching tested code before the deadline.
- **Plan items not built:**
  - Low/Medium/High risk bands (plan 2.3.3)
  - adding cluster features to the card model (plan 2.5.1)
- **Assignment 3.** Serve the final models through `training_model/predict.py` (`load_scorer(dataset)` returns score function, threshold and info), and explain each result with the feature importance and the expected-amount gap.
