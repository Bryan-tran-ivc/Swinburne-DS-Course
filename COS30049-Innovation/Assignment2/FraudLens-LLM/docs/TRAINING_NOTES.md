# Training notes

## Training details

Default context length 512, microbatch 1 per GPU, accumulation 8, and world size 2 give an effective batch of 16 examples. Frozen GPT-2 XL weights and LoRA parameters remain FP32. Forward/loss use FP16 autocast; `GradScaler` handles backward and is unscaled before clipping. Transformer blocks use nonreentrant activation checkpointing so LoRA gradients flow despite frozen embeddings. `DistributedDataParallel` synchronizes only trainable LoRA gradients; `no_sync` encloses forward and backward on accumulation steps. Rank 0 evaluates the unwrapped model and writes logs; barriers keep both ranks together. Deterministic shuffling drops at most one training row per epoch to give equal rank lengths. The last short accumulation group is scaled by its actual number of microbatches.

`checkpoint.pt` is written atomically every 25 optimizer steps and at completion. It includes LoRA weights, optimizer, scaler, current epoch/cursor/step, per-rank PyTorch/CUDA/NumPy/Python RNG states, world size, resolved model revision, config, and data hashes. Resume refuses different config, data, or world size. Load only a checkpoint you created or trust. `export/` contains the adapter with the lowest full-dev loss (`best_adapter.pt`; `adapter.pt` in the run folder is the last weights), resolved model config, prepared data manifest, and provenance. In this submission, that export is `models/fraudlens_gpt2xl/`. A pilot exports an adapter too, but its test loss is withheld. Final test loss appears only when all epochs complete.

The training code requires exactly two visible GPUs, two `torchrun` processes, and T4 compute capability 7.5. On Kaggle, use the installed CUDA PyTorch; `requirements.txt` contains only additional packages. The CPU `--ddp-smoke` run uses two processes and the Gloo backend and is not a GPU memory test.

## Data handling

FraudLens analyst examples came from an example generator in an earlier version of our project, which is not included here, rendered as plain English: 8,000 train, 500 dev, 1,000 test. Test rows use only held-out question and answer patterns. `make_fraudlens_pairs.py` merges these with the prepared banking data, dropping calculate/determine/compute questions (unreliable generated maths) and answers with `[placeholder]` text.

The published validation set of the primary banking source is reserved before training, then divided into dev and test. That source has specialist finance and regulatory questions and must be fact-audited.

For the retail supplement, preparation rejects unresolved `{{...}}` and `<...>` placeholders, caps the full sampled set at 3,000 rows, groups identical normalized responses, then reserves retail dev and test groups before adding retail training examples. The manifest reports counts and categories for all retail splits. Preserve attribution and applicable CDLA conditions when distributing data or derivatives. Disable retail data with `retail_max_rows: 0`. Neither publisher's licence label is a universal guarantee of unrestricted use.

Across both sources, normalized duplicate questions are kept out of different splits. Identical retail response groups are assigned to only one split. Similar paraphrases, shared underlying templates, and incorrect answers may still leak. GPT-2 uses response-only causal loss with EOS supervised and padding ignored. Rows whose prompt leaves no answer space at the selected context length are dropped.

## Prepared-data audit

`tokenization_audit.json` records the merged data at context 512. All prompts fit and no FraudLens answer is truncated; 65 of 4,772 banking training answers are, and those rows get no end token, so the model is not taught to stop mid-sentence. Banking data has few consumer-fraud answers, so `evaluation_scenarios.json` provides 24 qualitative scenarios for manual assessment.

`evaluate.py --export-dir RUN/export --output answers.json --limit 8` compares the pretrained base and adapter using the same prompts and greedy decoding. Adding `--fact-test DATA_DIR --split dev|test` scores FraudLens rows against their risk result and writes a `.summary.json`: percent correct and percent with no wrong fact (level, number, factor, order, review flag), overall and per question type.

## Working across Kaggle's 12-hour sessions

Use a fresh session for the pilot (`RUN_MODE = 'pilot'`), then a full-training session (`RUN_MODE = 'full'`). The notebook's full-training command passes `--max-hours`: no more than ten hours and at least 1.5 hours reserved from notebook start. If the session was already running, set `SESSION_HOURS_ALREADY_USED` accordingly. The timer is a cooperative stop at the next optimizer-step boundary, not a guarantee against abrupt host failures. Periodic checkpoint saves protect earlier progress.

A timed stop writes `final.json` with `completed: false` and `stop_reason: time_budget`; final test evaluation is withheld. Keep `full_01/checkpoint.pt` and the same config and data. Save the notebook version with outputs before leaving, or download `FraudLens_trained_output.zip` as a backup. A code-only draft save is not a checkpoint backup. Kaggle allows saved Notebook Outputs to be attached as inputs to another notebook. Verify the saved checkpoint is visible in that version's Outputs.

In the next session, attach the previous output, set `RUN_MODE = 'full'`, set `PREVIOUS_RUN` to its `full_01` directory under `/kaggle/input`, and run the notebook again. The restore cell copies the previous checkpoint into writable storage and the training cell adds `--resume`. Set `PACKAGE_DIR` explicitly if attaching the old output creates multiple package or config matches. A checkpoint ZIP can alternatively be extracted to `/kaggle/working/full_01` before the training cell. Continue until `final.json` reports `completed: true`. The checkpoint includes optimizer and scaler state; copying only `adapter.pt` does not provide the same continuation.
