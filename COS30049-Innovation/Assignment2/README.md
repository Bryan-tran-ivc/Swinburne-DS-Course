# Assignment 2: FraudLens

FraudLens scores payments by fraud risk and explains each result to a bank's fraud analysts. It has two parts, and both run in one Python 3.13 environment.

| Folder | What it does | Guide |
|---|---|---|
| [`FraudLens-ML/`](FraudLens-ML/README.md) | Cleans the data, then trains and evaluates the fraud models (classification, clustering and regression) | [README](FraudLens-ML/README.md) |
| [`FraudLens-LLM/`](FraudLens-LLM/README.md) | FraudLens Assistant: GPT-2 XL fine-tuned to explain a risk result in plain English | [README](FraudLens-LLM/README.md) |

## How the two parts connect

```text
final fraud models  ->  export_risk_results.py  ->  risk_results.json  ->  chat.py  ->  GPT-2 XL explains the result
(FraudLens-ML/checkpoint)  (FraudLens-ML/training_model)  (FraudLens-ML/evaluation/results)  (FraudLens-LLM)
```

`export_risk_results.py` runs the final ULB, IEEE-CIS and Xente models on 120 validation payments. For each one it saves the real score, alert threshold, review flag, risk level and main factors. `chat.py` reads that file, so analysts can ask questions such as "why was transaction 12 flagged?". A number with no result gets a plain "no result" reply, not an invented answer.

The file is already included, so the chat works without running the fraud models. To score other payments, change and re-run the export, as described in the [FraudLens-ML README](FraudLens-ML/README.md#8-results-for-the-chatbot).

## Quick start

Data and model files are stored with Git LFS. From a clone of this repository, in the repository's root folder:

```bash
git lfs install
git lfs pull
```

If a CSV, `.joblib` or `.pt` file holds a short `version https://git-lfs.github.com/spec/v1` record, it has not been downloaded yet. GitHub's **Download ZIP** can give you these records instead of the files, so clone the repository instead.

Set up the shared environment once, from `Assignment2/`. With conda:

```bash
conda env create -f FraudLens-ML/environment.yml
conda activate fraudlens
python -m pip install -r FraudLens-ML/requirements.txt -r FraudLens-LLM/requirements.txt
pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130
```

Or with pip only, on Windows with Python 3.13:

```bash
py -3.13 -m venv .venv
.venv\Scripts\activate
python -m pip install -r FraudLens-ML/requirements.txt -r FraudLens-LLM/requirements.txt
pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130
```

On a machine without an NVIDIA GPU, replace `cu130` with `cpu`; the chatbot's answers will be slow.

Fraud models, from `Assignment2/FraudLens-ML/`:

```bash
python training_model/predict.py --dataset xente --input evaluation/sample_inputs/xente.csv
```

Chatbot, from `Assignment2/FraudLens-LLM/`, which also downloads the 6.4 GB GPT-2 XL base weights on first use:

```bash
python chat.py
```

Keep the datasets under their original source terms; this repository grants no extra redistribution rights.
