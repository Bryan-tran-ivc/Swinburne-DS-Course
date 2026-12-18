# Competition winners' methods on the FraudLens splits

Two of the seven datasets come from public competitions: IEEE-CIS (Kaggle, 2019) and Xente (Zindi, 2019). Each winner's method was rebuilt from what the winners published and run on the same time-based split as the main benchmark. Thresholds are the best F1 on validation, and each test set is scored once. See `training_model/winners.py` for sources and every difference from the original.

The winners were scored on a hidden competition test set with a different measure (ROC-AUC on Kaggle), so these numbers are not their leaderboard scores.

## IEEE-CIS

| Method | Version | Model | Accuracy | Precision | Recall | F1 | PR-AUC |
|---|---|---|---:|---:|---:|---:|---:|
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | as published | XGBoost | 0.9710 | 0.5890 | 0.5244 | 0.5548 | 0.5801 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | as published | LightGBM | 0.9716 | 0.6008 | 0.5199 | 0.5574 | 0.5831 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | as published | CatBoost | 0.9705 | 0.5799 | 0.5153 | 0.5457 | 0.5715 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | as published | Blend (equal weights) | 0.9714 | 0.5936 | 0.5384 | 0.5646 | 0.5926 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | as published | Blend + client averaging (final) | 0.9690 | 0.5591 | 0.4641 | 0.5072 | 0.5278 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | history only | XGBoost | 0.9704 | 0.5977 | 0.4274 | 0.4984 | 0.5190 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | history only | LightGBM | 0.9660 | 0.5067 | 0.4779 | 0.4918 | 0.5198 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | history only | CatBoost | 0.9695 | 0.5693 | 0.4700 | 0.5149 | 0.5349 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | history only | Blend (equal weights) | 0.9720 | 0.6237 | 0.4695 | 0.5357 | 0.5505 |
| 1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev) | history only | Blend + client averaging (final) | 0.9696 | 0.5715 | 0.4651 | 0.5128 | 0.5126 |
| Our best model (main benchmark) | history only | LightGBM | 0.9664 | 0.5130 | 0.4606 | 0.4854 | 0.5038 |

## Xente

| Method | Version | Model | Accuracy | Precision | Recall | F1 | PR-AUC |
|---|---|---|---:|---:|---:|---:|---:|
| 2nd place, Xente (Fedotov) | as described | XGBoost | 0.9950 | 0.4074 | 1.0000 | 0.5789 | 0.5039 |
| 2nd place, Xente (Fedotov) | as described | CatBoost | 0.9950 | 0.4013 | 0.9242 | 0.5596 | 0.4194 |
| 2nd place, Xente (Fedotov) | as described | LightGBM | 0.9949 | 0.4025 | 0.9697 | 0.5689 | 0.4691 |
| 2nd place, Xente (Fedotov) | as described | KNN | 0.9956 | 0.4362 | 0.9848 | 0.6047 | 0.4428 |
| 2nd place, Xente (Fedotov) | as described | Random Forest (best on validation) | 0.9960 | 0.4396 | 0.6061 | 0.5096 | 0.4472 |
| 2nd place, Xente (Fedotov) | as described | Decision Tree | 0.9968 | 0.5323 | 0.5000 | 0.5156 | 0.2679 |
| 2nd place, Xente (Fedotov) | as described | QDA | 0.9948 | 0.3882 | 0.8939 | 0.5413 | 0.3721 |
| 3rd place, Xente (Wambui) | as described | Random Forest (grid search) | 0.9991 | 1.0000 | 0.7273 | 0.8421 | 0.9692 |
| 3rd place, Xente (Wambui) | as described | XGBoost (grid search) | 0.9967 | 0.5246 | 0.4848 | 0.5039 | 0.4778 |
| Our best model (main benchmark) | history only | XGBoost | 0.9975 | 0.5841 | 1.0000 | 0.7374 | 0.6067 |

## Notes on these results

- **IEEE-CIS: the winners' features beat our models.** The blend of XGBoost, LightGBM and CatBoost on the team's client features has the best F1 on IEEE-CIS. That holds even in the history-only version, which follows the plan's rule of using only what is known when a transaction is scored.
- **Using later transactions helps.** The as-published version scores higher than the history-only one. That gap is what the competition setup gained from computing client features over all transactions at once, later ones included. A live system could not do that, so the history-only numbers are the fair ones to report against the plan.
- **Client averaging lowered the scores here.** Our client ID (card1 + addr1 + the day the card began) sometimes groups several cards together, so averaging blurs them. The winners did this step with a finer ID from a separate script, and their post reports a gain of about 0.001 to 0.0016 in leaderboard AUC from it.
- **Xente: the 3rd-place method is the best Xente result overall.** One-hot categories, transaction amount and value, and a grid-searched Random Forest beat every model in the main benchmark on this dataset.
- **Xente: the 2nd-place filter misses smaller frauds.** It never flags transactions under 150,000. Training and test frauds are mostly large, but the validation period has many smaller ones, so validation picked a model that is not the best on test.
- **Xente 1st place is not included.** The winner published no method or code.
