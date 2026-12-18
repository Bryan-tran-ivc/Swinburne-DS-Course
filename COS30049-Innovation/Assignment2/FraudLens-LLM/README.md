# FraudLens Assistant: GPT-2 XL fine-tuned for fraud risk results

FraudLens Assistant is the chatbot for FraudLens, our fraud detection project. It is for fraud analysts: it explains a real risk result from the fraud models in plain English and can try general banking questions.

We fine-tuned pretrained GPT-2 XL (1.5 billion parameters) with LoRA, using `GPTModel` and `LinearWithLoRA` from Sebastian Raschka's [LLMs-from-scratch](https://github.com/rasbt/LLMs-from-scratch).

## How a message is answered

1. **Fetching a result:** if the message names a transaction, such as "why was transaction 12 flagged?", `chat.py` loads that result from the fraud models. A number with no result gets a plain "no result" reply.
2. **Small talk:** if the whole message is small talk, `src/fraudlens_llm/small_talk.py` returns a fixed reply. This is rule-based pattern matching, not model output and not RAG.
3. **Everything else:** the question goes to GPT-2 XL. The loaded risk result is placed in the prompt, so the model explains that result instead of inventing one.
4. **Fact check:** answers about a risk result are checked for wrong numbers, levels and factors, and any problem is shown under the answer.

## Connection to the fraud models

`../FraudLens-ML/training_model/export_risk_results.py` runs the final ULB, IEEE-CIS and Xente models on 120 validation payments and saves the results to `../FraudLens-ML/evaluation/results/risk_results.json`. The chat reads that file, so this project needs none of the fraud models' packages. Each result holds the real score, threshold, flag, risk level and main factors; [the FraudLens-ML README](../FraudLens-ML/README.md#8-results-for-the-chatbot) explains how each one is worked out.

The file is a saved snapshot, so the chat does not score new payments itself. The model was also trained only on synthetic facts, not on these results.

## Folder layout

```text
README.md                    this file
requirements.txt             Python packages, apart from PyTorch
chat.py                      use the model: chat about the fraud models' results in the terminal
evaluate.py                  compare base and tuned answers, and run the fact check
train.py                     train the model
prepare_data.py              download, clean and split the banking datasets
make_fraudlens_pairs.py      record of how the FraudLens examples were made (see section 2)
configs/kaggle_t4.json       pinned sources and training settings
data/prepared_fraudlens/     the processed data the final model used
data/ATTRIBUTION.md          dataset credits; licence copies are in data/licenses/
docs/                        training notes, validation record, data coverage, audits
models/fraudlens_gpt2xl/     the final model: LoRA adapter, config, data manifest, provenance
notebooks/                   the Kaggle training notebook
results/                     final metrics, training log and fact-check answers
src/fraudlens_llm/           data, model, training, evaluation and small-talk code
tests/                       automated checks
vendor/rasbt/                unmodified upstream code, with its source record and licence
```

## 1. Set up the environment

The chatbot uses the same Python 3.13 environment as the fraud models, `fraudlens`. Create it first as described in the [FraudLens-ML README](../FraudLens-ML/README.md#1-set-up-the-environment-conda), then add PyTorch and this folder's packages to it:

```bash
conda activate fraudlens
pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130
pip install -r requirements.txt
python -m unittest tests.test_core
```

Run these from this folder. For a machine without an NVIDIA GPU, replace `cu130` with `cpu` in the PyTorch line; answers will be slow. The tests use tiny models, so they need no download or GPU.

The packages here do not change any version pinned in `../FraudLens-ML/requirements.txt`. To use the chatbot without the fraud models, the same commands work in any empty Python 3.13 environment.

## 2. Data

`data/prepared_fraudlens/` is ready to use and is what the final model was trained on:

| Split | Rows |
|---|---|
| Train | 12,772 (8,000 FraudLens, 4,772 banking) |
| Dev | 939 |
| Test | 1,428 |

It combines the [Banking Finance QA](https://huggingface.co/datasets/RakeshMadasani/banking-finance-qa-dataset) dataset, [Bitext retail banking](https://huggingface.co/datasets/bitext/Bitext-retail-banking-llm-chatbot-training-dataset) and FraudLens examples. **The training facts are synthetic**: real fraud model results had not been exported when the model was trained, so they use the factor names of an earlier version of the fraud models.

To rebuild the banking part from its pinned sources (this needs internet access):

```bash
python prepare_data.py --config configs/kaggle_t4.json --out data/prepared
```

The FraudLens examples cannot be regenerated from this folder, so use the ones in `data/prepared_fraudlens/`. They came from an example generator in an earlier version of our project, which is not included. `make_fraudlens_pairs.py` is kept as the record of how they were worded, filtered and merged with the banking data, but it will not run without that generator.

To use your own reviewed examples (JSON or JSONL with `instruction`, optional `input`, and `output`):

```bash
python prepare_data.py --local-data PATH_TO_REVIEWED_FILE --out data/reviewed
```

## 3. Train

Training needs two T4 GPUs, so we ran it on Kaggle. The full run took 3.7 hours.

1. Zip this folder and upload it as a Kaggle Dataset.
2. Open `notebooks/Kaggle_2xT4_training.ipynb` on Kaggle and attach that dataset.
3. Select **GPU T4 x2** and turn **Internet on**.
4. Run the cells in order with `RUN_MODE = 'pilot'`. Then start a new session, set `RUN_MODE = 'full'` and run them again.

The notebook copies the folder somewhere writable and runs these commands, which also work from a Kaggle terminal in that copy:

```bash
python -m torch.distributed.run --standalone --nproc_per_node=2 train.py --config configs/kaggle_t4.json --data-dir data/prepared_fraudlens --run-dir runs/pilot_100 --max-steps 100
python -m torch.distributed.run --standalone --nproc_per_node=2 train.py --config configs/kaggle_t4.json --data-dir data/prepared_fraudlens --run-dir runs/full_01
```

Add `--resume` to continue a stopped run. A finished run writes its model to `RUN_FOLDER/export/`. See [docs/TRAINING_NOTES.md](docs/TRAINING_NOTES.md) for settings, checkpoints and Kaggle session limits.

## 4. Use the model for prediction

```bash
python chat.py
```

The first run downloads the GPT-2 XL base weights (6.4 GB) from a pinned Hugging Face revision. They are too large to bundle, so this folder includes only our trained adapter. On an RTX 3060, the model took 40 to 75 seconds to load and used about 6.4 GB of GPU memory. Short answers took 2 to 4 seconds.

The chat opens with a random result from the fraud models. Try "show me transaction 12", "why was transaction 12 flagged?", "what should I do next?" or "is the customer guilty?".

| Command | What it does |
|---|---|
| `/list` | List every result with its dataset, risk level, score and flag |
| `/new` | Load another random result |
| `/none` | Continue with no risk result, for banking questions |
| `/quit` | Close the chat |

To compare the base and tuned models and fact-check the answers on dev data:

```bash
python evaluate.py --export-dir models/fraudlens_gpt2xl --fact-test data/prepared_fraudlens --split dev --output answers.json --limit 16
```

Use `--split dev` as shown. The test split was used once for the final result below, and answers from a changed model would not be a clean test.

To fact-check the answers on the fraud models' real results:

```bash
python evaluate.py --export-dir models/fraudlens_gpt2xl --fact-test data/prepared_fraudlens --split test --results ../FraudLens-ML/evaluation/results/risk_results.json --limit 120 --output answers_real.json
```

This uses only the test split's question wording, with the exported results as the facts.

## 5. Results

| Setting or measure | Value |
|---|---|
| Trainable parameters | 11,059,200 (LoRA rank 8, alpha 16) |
| Training | 3 epochs, 2,397 optimizer steps, effective batch 16, context length 512 |
| Hardware | Two Kaggle T4 GPUs, peak 6.93 GB per GPU |
| Best dev loss | 0.7046 |
| Test loss | 1.4174 overall, 3.2204 on FraudLens rows |

Fact check of the answers, on results it was not trained on:

| Model | Risk results | Answers | Correct | No wrong fact |
|---|---|---:|---:|---:|
| Tuned | Real, from the fraud models | 120 | 96.7% | 100% |
| Base GPT-2 XL | Real, from the fraud models | 120 | 28.3% | 88.3% |
| Tuned | Synthetic (first 200 test rows) | 200 | 97.0% | 100% |
| Base GPT-2 XL | Synthetic (first 200 test rows) | 200 | 18.0% | 81.0% |

The answers are in `results/real_results_fact_test.json` and `results/fact_test.json`.

**Limits of these results:**

- These numbers measure how well the model explains a result, not how well fraud is detected. Fraud detection results are in `../FraudLens-ML/evaluation/results/`.
- The check covers the listed numbers, risk level, factors and review flag. It does not catch other invented claims: one answer in testing added that "other cards in the group are medium risk". It also does not check the channel: 4 of 40 answers about online payments called them card payments.
- The questions are repetitive, with 26 wordings on the synthetic facts and 23 on the real ones, and half the real results are frauds.
- On the real results, all 4 failures were questions left unanswered: "which risk band is it in?" (2 of 5 correct) and "what caused this result?" (8 of 9). On the synthetic facts, all six failures were on "which risk band is it in?" (0 of 4) and "how does the score compare with the review cut off?" (11 of 13).
- Many real factors are anonymised inputs such as "the input V14", so the model can name them but cannot say what they mean.
- Banking answers have not been fact-checked and can be confidently wrong.
- The model has no memory of earlier messages, no live data and no account access.
- It was not trained on small talk, general knowledge or cybersecurity. Small talk gets fixed replies, and common general-knowledge questions get a fixed decline.

The full record is in [docs/VALIDATION.md](docs/VALIDATION.md).

## Sources and licences

- **Model code:** [LLMs-from-scratch](https://github.com/rasbt/LLMs-from-scratch) at commit `fb009538a8875f481a10f3f1f7b93b9ee51a42e3`, Apache 2.0, reproduced unmodified in `vendor/rasbt/`. Our weight loader adapts the author's chapter 5 safetensors mapping.
- **Base model:** [openai-community/gpt2-xl](https://huggingface.co/openai-community/gpt2-xl) at revision `15ea56dee5df4983c59b2538573817e1667135e2`.
- **Data:** Banking Finance QA (publisher-declared Apache 2.0) and Bitext retail banking (publisher-declared CDLA-Sharing-1.0). See `data/ATTRIBUTION.md`.
