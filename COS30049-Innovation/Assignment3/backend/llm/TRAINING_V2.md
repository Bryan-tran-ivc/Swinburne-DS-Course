# Lens v2: a new adapter that cites its sources

v2 keeps Assignment 2's model, **GPT-2 XL with frozen base weights**, and trains a **new LoRA adapter from scratch**
(the v1 adapter is not reused). It adds three things:

1. **More data.** More retail banking, plus cybersecurity, threat-intelligence and finance Q&A (counts below).
2. **A source library.** About 3,000 passages from 84 documents that the chatbot may quote (`library/`).
3. **Cited answers.** For a general question, the app finds the three best passages, the model answers from them
   and writes `[1]`, `[2]` or `[3]`, and the app turns those numbers into real titles and links. The model never
   writes a title or link itself, so it cannot invent a reference.

The trained v2 adapter is in `models/fraudlens_gpt2xl_v2/` (Git LFS), and the app uses it. Without that folder the
app falls back to v1.

## Results (Kaggle, 2026-11-22)

Trained for 3 epochs (5,292 steps) on 2×T4 in two sessions: the first stopped on its 10-hour budget at step 4,681,
and the second resumed from `checkpoint.pt`. The exported adapter is the final step's.

| Measure | Untrained GPT-2 XL | **v2** | v1 |
|---|---:|---:|---:|
| FraudLens fact test, fully correct (200) | 16.0% | **100%** | 97% |
| Fact test, no wrong fact | 84.5% | **100%** | |
| Cited-answer test, fully correct (283) | 2.1% | **83.0%** | n/a |
| Has a fitting passage: cites the right one (235) | 2.6% | **80.9%** | n/a |
| No fitting passage: declines (48) | 0.0% | **93.8%** | n/a |
| Cites only passages it was given | 96.5% | **98.9%** | n/a |

Losses: best dev loss 1.583 (step 3,200, end of epoch 2), final dev loss 1.593, test loss 1.644 (FraudLens rows
2.857; v1 3.22). Epoch 3 overfits only slightly. All nine fact-test question types are at 100%. The cited-answer
test uses library documents the model never saw in training.

**In the app (RTX 3060, 12 GB).** The model loads in about 10 s once the base weights are cached (about 40 s on a
cold start), and answers take 1 to 6 s. Generation keeps each layer's keys and values between tokens
(`forward_cached` in `evaluate.py`); before that, a 900-token prompt took minutes. The model is now built
directly on the GPU, so loading no longer needs about 7 GB of free RAM.

**Seen in testing.** Outside the library it still makes things up ("What is the capital of France?" gave a sum of
money), and the app marks such answers as uncited. On one result, it called a mobile-wallet payment a "card
payment". The app now replaces the wrong channel word with the result's own (`fix_channel` in `app/services/assistant.py`).

## What is in the training data (`data/prepared_v2/`)

| Source tag | Train | Dev | Test | What |
|---|---:|---:|---:|---|
| `fraudlens` | 8,000 | 500 | 1,000 | Assignment 2's result-explanation rows, unchanged (hash-checked) |
| `banking` | 4,772 | 439 | 428 | Assignment 2's banking rows (Banking Finance QA + 3,000 Bitext retail), unchanged |
| `retail_v2` | 3,953 | 490 | 495 | more Bitext retail banking, only answer groups Assignment 2 did not use |
| `cyber` | 3,200 | 400 | 400 | Trendyol cybersecurity instruction set, whole answers that fit 1024 tokens |
| `infosec` | 3,000 | 375 | 375 | pAILabs threat-intelligence Q&A (phishing kits, campaigns against banks) |
| `finance` | 4,000 | 500 | 500 | finance-alpaca, finance questions only (loans, cards, tax, investing); general writing tasks removed |
| `sourced` | 1,293 | 182 | 283 | questions about library passages; about 20% have no fitting passage and decline |

`manifest.json` holds the hashes, dataset revisions, the library documents in each split, and the counts.

**How the `sourced` rows are made (`make_v2_data.py`).** No AI wrote them. Questions come from the passages' own
sentences, best first:

1. **Definitions.** "Credential stuffing is the automated injection of …" becomes "What is credential stuffing?",
   and the answer is that sentence. Only sentences that read like a definition count ("is a/an/the …", "are
   <things> that …", "refers to", "means"). Each definition gets two differently worded questions, which targets
   v1's weakness with unseen wording.
2. **Advice.** "Wireless scanning should be conducted using …" becomes "How should wireless scanning be conducted?"
3. **Heading questions.** Otherwise, a template question about the passage's heading, kept only when the answer
   contains every word of the topic.

Questions about a whole document ("What does NIST SP 800-30 say?") were dropped: one passage cannot answer them.

The context holds three passages: the right one and two that the search ranks high, so the model has to pick. In
training each question appears twice, with other distractors and the right passage in another position, so it
learns to choose by content rather than position. About 20% of rows decline. Half of those use passages from the
same publisher on another subject, so the model cannot decline just because a source looks unfamiliar.

Library documents, not passages, are split 70/10/20, so dev and test use documents the model has never seen. The
test share is larger than usual so the cited-answer test has enough rows (283). Some question templates are kept
for test only.

**Quality checks.** The builder refuses to write the data if any of these fail:
- the answer cites the wrong passage
- a definition or advice answer does not contain the subject it was asked about
- a row does not fit in 1024 tokens
- a test document appears in training

On the final build, every definition and advice answer contains at least half of the question's subject words; for
heading questions it is 94%. All 283 test reference answers score as fully correct with `evaluate.py`'s citation
check. PDF clean-up also mends split capitals ("P rofile") and section numbers in headings.

Known limits:
- The answers are quotes, so they read stiffly. Heading questions are still sometimes answered by a sentence that
  is only loosely related.
- There are fewer cited training rows (1,293) than other kinds; quality was preferred over quantity.
- GPT-2 XL is a 2019 model with 1.5 billion parameters. Outside its training and the library it is still weak.
- The Trendyol and pAILabs rows are likely AI-generated by their publishers and are not checked by us. Like the
  finance rows, they are answered from memory, without citations.
- finance-alpaca's answers come from Stack Exchange posts: practical, but often US-centred and informal.

## The source library (`library/`)

`sources.json` lists the documents and their licences. `build_library.py` downloads them (cached in
`library/.cache/`, not committed), splits them into passages of about 120 words under their section headings, and
writes `chunks.json`, which the app reads. Passages are left out when they are:
- reference lists
- mapping tables full of control codes
- garbled PDF maths
- cover pages

Licences are checked before anything is kept:
- NIST and FBI IC3 are US government works.
- OWASP is CC BY-SA 4.0.
- UK NCSC is under the Open Government Licence v3.0 (checked on its terms page).
- MITRE ATT&CK is used under its terms of use.
- arXiv papers are kept only when arXiv lists them as CC BY, CC BY-SA or CC0 and the title matches; the builder
  checks both.

Search is plain BM25 with a light suffix trim (`src/fraudlens_llm/library.py`, no extra packages). A passage
counts only if it scores at least 4 and contains at least 60% of the question's word weight, so a single rare word
cannot match on its own.

## Rebuild and train

```bash
cd Assignment3/backend/llm
pip install -r requirements-train.txt          # plus PyTorch for training
python build_library.py                        # optional: only to refresh library/chunks.json
python make_v2_data.py                         # data/prepared_v2/ must be empty or absent
```

Training runs on **Kaggle with two T4 GPUs**. Training needs exactly two GPUs, so it cannot run on a single local
GPU.

**How long it takes.** Measured in the pilot (2×T4, 1024 tokens): 5.9 s per training step, 7.5 GB peak GPU memory
of 15 GB, and about 9 minutes per full pass over the dev set. The dev loss is checked every 400 steps (not 200),
which saves about 1.4 GPU hours. For 28,218 training rows:

| Epochs | Steps | Training | Dev checks | Total |
|---:|---:|---:|---:|---:|
| 2 | 3,528 | 5.8 h | 9 × 9 min ≈ 1.4 h | about 7.7 h with setup and the final test pass |
| 3 (the config) | 5,292 | 8.7 h | 14 × 9 min ≈ 2.1 h | about 11.3 h: one 10-hour session, then a short resume session |

(The notebook's own "pilot-based" figure is higher because it spreads one dev check over 100 steps.)

A Kaggle session trains for at most 10 hours, so plan on two sessions; the second resumes from `checkpoint.pt`.
Kaggle's weekly GPU quota is about 30 hours. The pilot's measured speed gives the real figure.
1. Zip this `llm` folder and attach it with Add Input.
2. Open `notebooks/Kaggle_2xT4_training_v2.ipynb`.
3. Run a session with `RUN_MODE='pilot'`. It runs 100 steps and shows the token lengths, the speed estimate and the
   cited-answer score on dev rows. If the T4s run out of memory at 1024 tokens, lower `context_length` in
   `configs/kaggle_t4_v2.json` and rebuild the data.
4. Run sessions with `RUN_MODE='full'` until all epochs complete. Each session stops cleanly on its time budget and
   resumes from `checkpoint.pt`.
5. After training, the notebook writes, once each:
   - the FraudLens fact test (`fact_test.json`), which must stay at or above about 95% fully correct (v1: 97%)
   - the cited-answer test (`sourced_test.json`), which measures whether the answer cites only passages it was
     given, cites the right one, declines when none fits, and names no invented reference

Then copy the run's `export/` folder to `models/fraudlens_gpt2xl_v2/` (adapter through Git LFS) and restart the app.
The status detail shows `fraudlens_gpt2xl_v2`.

## For the Assignment 3 report

- **Model recap:** Assignment 2's GPT-2 XL + LoRA (rank 8, 512 tokens).
- **Modification for integration:** a new rank-16 adapter trained from scratch at 1024 tokens on the data above,
  plus library search and cited sources in the back end.
- **Evaluation:** the results table above (fact test 100%, cited answers 83%).
- **AI declaration:** no training text was AI-written by us. The Trendyol rows come from a third-party dataset.
