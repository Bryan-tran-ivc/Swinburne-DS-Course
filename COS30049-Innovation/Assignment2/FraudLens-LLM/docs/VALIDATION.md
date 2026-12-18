# Validation status

Verified on macOS CPU with Python 3.12 and PyTorch 2.7.0: four focused tests for labels/EOS, split isolation, retail response groups, tied weights and adapter reload; actual two-process Gloo tiny-model training; checkpoint resume; Python syntax; notebook JSON and Python cell syntax. The implementation agent also compared resumed and uninterrupted tiny runs and found bitwise-equal adapter tensors.

Downloaded and prepared both pinned datasets: 5,091 train, 450 dev, 451 test. Exact prompt hashes and grouped retail response separation were recorded in that base data's manifest (data/prepared/, which can be rebuilt with prepare_data.py and is not part of this submission). Keyword/token audit is in tokenization_audit.json. This is structural/data validation, not a full factual audit.

FraudLens update (5 Nov 2026, Windows CPU, PyTorch 2.14.1): ten tests pass, including held-out wording and every held-out generated answer passing the fact check; a two-process tiny-model run completed all epochs, wrote the best adapter and reported both test losses. The processes were started by hand because `torchrun` would not start on this Windows machine. The merged data has 12,772 train, 939 dev and 1,428 test rows. Its FraudLens facts are synthetic.

Kaggle pilot (5 Nov 2026, two T4s, PyTorch 2.11.0, context 512): XL loaded and ran 100 optimizer steps with NCCL and FP16; peak allocated 6.93 GB per GPU; `grad_scale` 65536 in the final steps logged; about 5.3 s per step; dev loss 1.045. On 16 dev rows, the fact check gave 81.2% correct for the adapter and 31.2% for the base model. That sample is too small to quote, dev shares the training patterns, and the check does not catch invented claims outside the listed facts. The run then stopped at a notebook cell overwritten by mistake, since restored and covered by a test.

Session-limit update: a two-process CPU run was forced to stop via an extremely short time budget; it saved checkpoint.pt and reported completed=false, stop_reason=time_budget, with no test evaluation. Resume is verified separately.

Full training (Nov 2026, two Kaggle T4s, context 512): completed all 3 epochs in one session, 2,397 optimizer steps in 3.70 hours, peak 6.93 GB per GPU, no nonfinite losses. Dev loss was flat from about step 1,600. Best and final dev loss 0.7046; test loss 1.4174 overall and 3.2204 on FraudLens rows. The final model is in models/fraudlens_gpt2xl/; the metrics and answers are in results/.

Fact check on the first 200 FraudLens test rows: tuned 97.0% correct and 100% with no wrong fact; base 18.0% and 81.0%. A separate rescoring script agreed with 194 of 200 as correct. All 6 failures were on "which risk band is it in?" (0 of 4) and "how does the score compare with the review cut off?" (11 of 13).

How far that result goes: the facts are synthetic, the rows use only 26 question wordings and about 40 answer patterns, and 148 of the 200 tuned answers exactly match a training answer. None matches its test reference, which explains the high FraudLens test loss. The check catches wrong facts in the listed fields, not every unsupported claim. The test rows have now been used, so a changed model cannot quote this as a clean test.

Known training-data faults: 73 training answers say "lowered the score, which lowered the score", which the model copied into 3 answers; one misleading answer gives a score-lowering factor as "the main reason" for high risk.

Local run (5 Nov 2026, Windows, RTX 3060 12 GB, PyTorch 2.14.1): the model loaded in about 40 seconds and peaked at 6.37 GB of GPU memory. Replaying the first 40 fact-test rows gave answers identical to Kaggle's. Loading the base weights through safetensors' PyTorch reader crashed this machine, so model.py now uses its NumPy reader; that change has not been run on Kaggle.

Fixed replies: small_talk.py answers small talk and common general-knowledge questions with fixed text, not model output. A test confirms no risk question in the data is caught. Replies were read by hand for about 100 typed messages. Because it matches whole messages, unusual wordings and typos still reach the model.

Connection to the fraud models (5 Nov 2026, Windows, RTX 3060): `export_risk_results.py` wrote 120 real results from the final ULB, IEEE-CIS and Xente models, using validation rows only. Before that, the same saved models reproduced their logged test counts exactly on Windows (true and false positives and negatives), with packages installed by pip on Python 3.13; those test rows were only rescored, and no choice depended on them. The chat was then run with the real model: it fetched results by transaction number, gave a "no result" reply for a missing number, and quoted the real scores.

Fact check on those 120 real results, one question each, using the test split's wording: tuned 96.7% correct and 100% with no wrong fact; base 28.3% and 88.3%. By dataset, tuned: ULB 38 of 40, IEEE-CIS 40 of 40, Xente 38 of 40. All 4 failures left the question unanswered, 3 of them on "which risk band is it in?". 53 of the 120 tuned answers exactly match a training answer, and half the results are frauds by design.

How far that result goes: behaviour-group questions were left out because exported results have none. The check does not catch every invented claim: one chat answer added that "other cards in the group are medium risk". It does not check the channel either: 4 of 40 answers about online payments called them card payments.

Not verified: reliable banking answers (in the pilot and in local chats, tuned answers included confident errors, such as promising a scam refund or offering to retrieve a lost card); whether the factors are what an analyst would find useful, since many are anonymised inputs; resume on Kaggle (the full run never needed it); the README's conda commands (conda was not available on the test machine, though the same packages were installed with pip in a virtual environment).
