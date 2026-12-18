# Optimized models for IEEE-CIS and Xente

Two of the six datasets come from public competitions: IEEE-CIS (Kaggle, 2019) and Xente (Zindi, 2019). Each optimized model rebuilds a method published after the competition (Deotte and Yakovlev 2019; Zindi 2019) and runs on the same time-based split as the main benchmark. Thresholds are the best F1 on validation, and each test set is scored once. See `training_model/optimized_models.py` for sources and every difference from the original.

The competitions were scored on a hidden test set with a different measure (ROC-AUC on Kaggle), so these numbers are not leaderboard scores.

## IEEE-CIS

| Method | Version | Model | Accuracy | Precision | Recall | F1 | PR-AUC |
|---|---|---|---:|---:|---:|---:|---:|
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | as published | XGBoost | 0.9710 | 0.5890 | 0.5244 | 0.5548 | 0.5801 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | as published | LightGBM | 0.9716 | 0.6008 | 0.5199 | 0.5574 | 0.5831 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | as published | CatBoost | 0.9705 | 0.5799 | 0.5153 | 0.5457 | 0.5715 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | as published | Blend (equal weights) | 0.9714 | 0.5936 | 0.5384 | 0.5646 | 0.5926 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | as published | Blend + client averaging (final) | 0.9690 | 0.5591 | 0.4641 | 0.5072 | 0.5278 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | history only | XGBoost | 0.9704 | 0.5977 | 0.4274 | 0.4984 | 0.5190 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | history only | LightGBM | 0.9660 | 0.5067 | 0.4779 | 0.4918 | 0.5198 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | history only | CatBoost | 0.9695 | 0.5693 | 0.4700 | 0.5149 | 0.5349 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | history only | Blend (equal weights) | 0.9720 | 0.6237 | 0.4695 | 0.5357 | 0.5505 |
| Optimized, client-feature blend (Deotte and Yakovlev 2019) | history only | Blend + client averaging (final) | 0.9696 | 0.5715 | 0.4651 | 0.5128 | 0.5126 |
| Our best model (main benchmark) | history only | LightGBM | 0.9664 | 0.5130 | 0.4606 | 0.4854 | 0.5038 |

## Xente

| Method | Version | Model | Accuracy | Precision | Recall | F1 | PR-AUC |
|---|---|---|---:|---:|---:|---:|---:|
| Optimized, grid-searched models (Zindi 2019) | as described | Random Forest (grid search) | 0.9991 | 1.0000 | 0.7273 | 0.8421 | 0.9692 |
| Optimized, grid-searched models (Zindi 2019) | as described | XGBoost (grid search) | 0.9967 | 0.5246 | 0.4848 | 0.5039 | 0.4778 |
| Our best model (main benchmark) | history only | XGBoost | 0.9975 | 0.5841 | 1.0000 | 0.7374 | 0.6067 |

## Notes on these results

- **IEEE-CIS: client features beat the benchmark models.** The blend of XGBoost, LightGBM and CatBoost on per-client features has the best F1 on IEEE-CIS. That holds even in the history-only version, which follows the plan's rule of using only what is known when a transaction is scored.
- **Using later transactions helps.** The as-published version scores higher than the history-only one. That gap is what the competition setup gained from computing client features over all transactions at once, later ones included. A live system could not do that, so the history-only numbers are the fair ones to report against the plan.
- **Client averaging lowered the scores here.** Our client ID (card1 + addr1 + the day the card began) sometimes groups several cards together, so averaging blurs them. The original authors did this step with a finer ID from a separate script, and their post reports a gain of about 0.001 to 0.0016 in leaderboard AUC from it.
- **Xente: the tuned Random Forest is the best Xente result overall.** One-hot categories, transaction amount and value, and a grid-searched Random Forest beat every model in the main benchmark on this dataset.
