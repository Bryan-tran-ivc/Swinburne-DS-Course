# FraudLens model comparison: test-set results

Every model is trained and tested separately on every dataset. Each dataset has its own features and its own time-based split (train, then validation, then test, with no overlap). The alert threshold for each model is the one with the best F1 on the validation set; the test set is then scored once at that threshold. Results for different datasets are never averaged together (plan, requirement 5).

**Real datasets (main baseline):** ULB, IEEE-CIS, Xente. **Synthetic datasets (benchmark and comparison only):** PaySim, Sparkov, BankSim, Bank Account Fraud.

**Models:** Logistic Regression (baseline), Random Forest, XGBoost and KMeans are the plan's four models (change request 4). LightGBM and Isolation Forest are the additional models; both were named in change request 2 of the plan. KMeans and Isolation Forest are unsupervised: they never see the fraud label during training, and their score is how unusual a transaction is.

## Summary: best model per dataset (test F1)

| Dataset | Type | Best model | Accuracy | Precision | Recall | F1 | Baseline (Logistic Regression) F1 |
|---|---|---|---:|---:|---:|---:|---:|
| ULB | real | Random Forest | 0.9996 | 0.8906 | 0.7600 | 0.8201 | 0.7874 |
| IEEE-CIS | real | LightGBM | 0.9664 | 0.5130 | 0.4606 | 0.4854 | 0.3410 |
| Xente | real | XGBoost | 0.9975 | 0.5841 | 1.0000 | 0.7374 | 0.6875 |
| PaySim | synthetic | Random Forest | 1.0000 | 1.0000 | 0.9970 | 0.9985 | 0.3070 |
| Sparkov | synthetic | LightGBM | 0.9995 | 0.9622 | 0.9030 | 0.9317 | 0.4390 |
| BankSim | synthetic | XGBoost | 0.9977 | 0.9184 | 0.8614 | 0.8890 | 0.8040 |
| Bank Account Fraud | synthetic | XGBoost | 0.9809 | 0.2748 | 0.2220 | 0.2456 | 0.2117 |

### Notes on these results

- **Accuracy hides the problem.** On every dataset, flagging nothing already scores 0.966 to 0.999 accuracy (table below), so accuracy hardly separates the models. Compare them on precision, recall and F1.
- **The supervised tree models lead everywhere.** Random Forest, XGBoost or LightGBM gives the best F1 on all seven datasets, and the best one beats the Logistic Regression baseline on every dataset. The gap is small on ULB, Xente and Bank Account Fraud (0.03 to 0.05) and large on PaySim and Sparkov.
- **The unsupervised models are much weaker.** KMeans and Isolation Forest never see the fraud label, so they flag what is *unusual*, which only partly overlaps with fraud. That fits the plan, where the KMeans distance is one input to the card model, not a classifier of its own.
- **Xente: the validation window is unusual.** Its 36 frauds are smaller and come mostly from one provider (ProviderId_3), while the training and test frauds are large payments from several providers. The test PR-AUC is high (0.88 to 0.94 for Logistic Regression, Random Forest and LightGBM), but the thresholds picked on validation land in different places on test, so F1 ranges from 0.57 to 0.74. With 66 test frauds, each fraud is worth about 1.5 points of recall.
- **IEEE-CIS: the later months differ from the earlier ones.** Every model loses PR-AUC from validation to test (Logistic Regression drops from 0.48 to 0.20). This is the hardest of the real datasets.
- **PaySim: Random Forest is almost perfect (F1 0.998), which is explained, not a bug.** In this simulator, 99.2% of frauds move exactly the sender's whole balance, and no legitimate transfer does. The sender's balance before the transfer is known when it is scored, so the feature is allowed, but PaySim is unrealistically easy. Random Forest uses exact split points and catches the "amount = balance" pattern fully. XGBoost and LightGBM group values into bins, so they separate it less sharply (F1 about 0.93). Without that ratio feature, Random Forest's validation PR-AUC falls from 1.00 to 0.82.
- **Bank Account Fraud is the hardest dataset.** The best F1 is about 0.25, and Logistic Regression is close to the tree models there.

## Datasets and splits

Accuracy of 'flag nothing' is what a model scores if it calls every test transaction legitimate. Any accuracy below that line is worse than doing nothing, which is why accuracy alone is not a useful measure here.

| Dataset | Type | Features | Train rows (fraud) | Validation rows (fraud) | Test rows (fraud) | Test fraud rate | Accuracy of 'flag nothing' |
|---|---|---:|---:|---:|---:|---:|---:|
| ULB | real | 30 | 170,882 (360) | 56,963 (57) | 56,962 (75) | 0.132% | 0.9987 |
| IEEE-CIS | real | 433 | 354,324 (11,988) | 118,108 (4,611) | 118,108 (4,064) | 3.441% | 0.9656 |
| Xente | real | 14 | 57,397 (91) | 19,132 (36) | 19,133 (66) | 0.345% | 0.9966 |
| PaySim | synthetic | 13 | 1,660,525 (3,175) | 538,428 (768) | 571,456 (4,270) | 0.747% | 0.9925 |
| Sparkov | synthetic | 14 | 1,037,340 (5,968) | 259,335 (1,538) | 555,719 (2,145) | 0.386% | 0.9961 |
| BankSim | synthetic | 11 | 353,638 (4,560) | 118,727 (1,320) | 122,278 (1,320) | 1.080% | 0.9892 |
| Bank Account Fraud | synthetic | 29 | 675,666 (6,740) | 119,323 (1,411) | 205,011 (2,878) | 1.404% | 0.9860 |

## Real datasets (main baseline)

### ULB

Test set: 56,962 transactions, 75 fraud. Best F1: **Random Forest**.

| Model | Accuracy | Precision | Recall | F1 | PR-AUC | TP | FP | FN | Alerts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9995 | 0.9615 | 0.6667 | 0.7874 | 0.7485 | 50 | 2 | 25 | 52 |
| Random Forest | 0.9996 | 0.8906 | 0.7600 | 0.8201 | 0.8199 | 57 | 7 | 18 | 64 |
| XGBoost | 0.9996 | 0.8906 | 0.7600 | 0.8201 | 0.8107 | 57 | 7 | 18 | 64 |
| KMeans (distance score) | 0.9898 | 0.0610 | 0.4667 | 0.1079 | 0.0477 | 35 | 539 | 40 | 574 |
| LightGBM | 0.9995 | 0.8462 | 0.7333 | 0.7857 | 0.7943 | 55 | 10 | 20 | 65 |
| Isolation Forest | 0.9929 | 0.0633 | 0.3200 | 0.1057 | 0.0469 | 24 | 355 | 51 | 379 |

### IEEE-CIS

Test set: 118,108 transactions, 4,064 fraud. Best F1: **LightGBM**.

| Model | Accuracy | Precision | Recall | F1 | PR-AUC | TP | FP | FN | Alerts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9532 | 0.3308 | 0.3519 | 0.3410 | 0.2009 | 1,430 | 2,893 | 2,634 | 4,323 |
| Random Forest | 0.9677 | 0.5425 | 0.3912 | 0.4546 | 0.4466 | 1,590 | 1,341 | 2,474 | 2,931 |
| XGBoost | 0.9664 | 0.5133 | 0.4323 | 0.4693 | 0.4854 | 1,757 | 1,666 | 2,307 | 3,423 |
| KMeans (distance score) | 0.9002 | 0.1163 | 0.2881 | 0.1657 | 0.0771 | 1,171 | 8,899 | 2,893 | 10,070 |
| LightGBM | 0.9664 | 0.5130 | 0.4606 | 0.4854 | 0.5038 | 1,872 | 1,777 | 2,192 | 3,649 |
| Isolation Forest | 0.9272 | 0.1895 | 0.3408 | 0.2436 | 0.1240 | 1,385 | 5,924 | 2,679 | 7,309 |

### Xente

Test set: 19,133 transactions, 66 fraud. Best F1: **XGBoost**.

| Model | Accuracy | Precision | Recall | F1 | PR-AUC | TP | FP | FN | Alerts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9969 | 0.5238 | 1.0000 | 0.6875 | 0.8815 | 66 | 60 | 0 | 126 |
| Random Forest | 0.9978 | 0.8750 | 0.4242 | 0.5714 | 0.8904 | 28 | 4 | 38 | 32 |
| XGBoost | 0.9975 | 0.5841 | 1.0000 | 0.7374 | 0.6067 | 66 | 47 | 0 | 113 |
| KMeans (distance score) | 0.9968 | 0.8333 | 0.0758 | 0.1389 | 0.2418 | 5 | 1 | 61 | 6 |
| LightGBM | 0.9982 | 1.0000 | 0.4848 | 0.6531 | 0.9438 | 32 | 0 | 34 | 32 |
| Isolation Forest | 0.9940 | 0.3478 | 0.8485 | 0.4934 | 0.5831 | 56 | 105 | 10 | 161 |

## Synthetic datasets (benchmark only)

### PaySim

Test set: 571,456 transactions, 4,270 fraud. Best F1: **Random Forest**.

| Model | Accuracy | Precision | Recall | F1 | PR-AUC | TP | FP | FN | Alerts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9915 | 0.3905 | 0.2529 | 0.3070 | 0.2512 | 1,080 | 1,686 | 3,190 | 2,766 |
| Random Forest | 1.0000 | 1.0000 | 0.9970 | 0.9985 | 1.0000 | 4,257 | 0 | 13 | 4,257 |
| XGBoost | 0.9989 | 0.9885 | 0.8663 | 0.9234 | 0.9904 | 3,699 | 43 | 571 | 3,742 |
| KMeans (distance score) | 0.8766 | 0.0231 | 0.3754 | 0.0435 | 0.0182 | 1,603 | 67,845 | 2,667 | 69,448 |
| LightGBM | 0.9990 | 0.9782 | 0.8845 | 0.9290 | 0.9905 | 3,777 | 84 | 493 | 3,861 |
| Isolation Forest | 0.8221 | 0.0250 | 0.5993 | 0.0479 | 0.0214 | 2,559 | 99,925 | 1,711 | 102,484 |

### Sparkov

Test set: 555,719 transactions, 2,145 fraud. Best F1: **LightGBM**.

| Model | Accuracy | Precision | Recall | F1 | PR-AUC | TP | FP | FN | Alerts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9937 | 0.3342 | 0.6396 | 0.4390 | 0.2748 | 1,372 | 2,733 | 773 | 4,105 |
| Random Forest | 0.9993 | 0.9378 | 0.8639 | 0.8993 | 0.9511 | 1,853 | 123 | 292 | 1,976 |
| XGBoost | 0.9994 | 0.9435 | 0.9105 | 0.9267 | 0.9693 | 1,953 | 117 | 192 | 2,070 |
| KMeans (distance score) | 0.9919 | 0.1817 | 0.3133 | 0.2300 | 0.0934 | 672 | 3,026 | 1,473 | 3,698 |
| LightGBM | 0.9995 | 0.9622 | 0.9030 | 0.9317 | 0.9693 | 1,937 | 76 | 208 | 2,013 |
| Isolation Forest | 0.9932 | 0.2699 | 0.4457 | 0.3362 | 0.2608 | 956 | 2,586 | 1,189 | 3,542 |

### BankSim

Test set: 122,278 transactions, 1,320 fraud. Best F1: **XGBoost**.

| Model | Accuracy | Precision | Recall | F1 | PR-AUC | TP | FP | FN | Alerts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9960 | 0.8442 | 0.7674 | 0.8040 | 0.8793 | 1,013 | 187 | 307 | 1,200 |
| Random Forest | 0.9972 | 0.9015 | 0.8318 | 0.8652 | 0.9411 | 1,098 | 120 | 222 | 1,218 |
| XGBoost | 0.9977 | 0.9184 | 0.8614 | 0.8890 | 0.9603 | 1,137 | 101 | 183 | 1,238 |
| KMeans (distance score) | 0.9854 | 0.3613 | 0.4598 | 0.4047 | 0.2950 | 607 | 1,073 | 713 | 1,680 |
| LightGBM | 0.9977 | 0.9339 | 0.8455 | 0.8875 | 0.9588 | 1,116 | 79 | 204 | 1,195 |
| Isolation Forest | 0.9879 | 0.4533 | 0.5773 | 0.5078 | 0.4897 | 762 | 919 | 558 | 1,681 |

### Bank Account Fraud

Test set: 205,011 transactions, 2,878 fraud. Best F1: **XGBoost**.

| Model | Accuracy | Precision | Recall | F1 | PR-AUC | TP | FP | FN | Alerts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9797 | 0.2322 | 0.1946 | 0.2117 | 0.1529 | 560 | 1,852 | 2,318 | 2,412 |
| Random Forest | 0.9799 | 0.2100 | 0.1557 | 0.1788 | 0.1242 | 448 | 1,685 | 2,430 | 2,133 |
| XGBoost | 0.9809 | 0.2748 | 0.2220 | 0.2456 | 0.1853 | 639 | 1,686 | 2,239 | 2,325 |
| KMeans (distance score) | 0.9430 | 0.0308 | 0.1004 | 0.0472 | 0.0189 | 289 | 9,091 | 2,589 | 9,380 |
| LightGBM | 0.9731 | 0.1975 | 0.2999 | 0.2381 | 0.1701 | 863 | 3,507 | 2,015 | 4,370 |
| Isolation Forest | 0.8467 | 0.0179 | 0.1842 | 0.0326 | 0.0166 | 530 | 29,070 | 2,348 | 29,600 |

## Side-by-side comparison (test set)

Rows are models, columns are datasets. The best score in each column is in bold.

### Accuracy

| Model | ULB (real) | IEEE-CIS (real) | Xente (real) | PaySim (synth.) | Sparkov (synth.) | BankSim (synth.) | Bank Account Fraud (synth.) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9995 | 0.9532 | 0.9969 | 0.9915 | 0.9937 | 0.9960 | 0.9797 |
| Random Forest | **0.9996** | **0.9677** | 0.9978 | **1.0000** | 0.9993 | 0.9972 | 0.9799 |
| XGBoost | **0.9996** | 0.9664 | 0.9975 | 0.9989 | 0.9994 | 0.9977 | **0.9809** |
| KMeans (distance score) | 0.9898 | 0.9002 | 0.9968 | 0.8766 | 0.9919 | 0.9854 | 0.9430 |
| LightGBM | 0.9995 | 0.9664 | **0.9982** | 0.9990 | **0.9995** | **0.9977** | 0.9731 |
| Isolation Forest | 0.9929 | 0.9272 | 0.9940 | 0.8221 | 0.9932 | 0.9879 | 0.8467 |

### Precision

| Model | ULB (real) | IEEE-CIS (real) | Xente (real) | PaySim (synth.) | Sparkov (synth.) | BankSim (synth.) | Bank Account Fraud (synth.) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | **0.9615** | 0.3308 | 0.5238 | 0.3905 | 0.3342 | 0.8442 | 0.2322 |
| Random Forest | 0.8906 | **0.5425** | 0.8750 | **1.0000** | 0.9378 | 0.9015 | 0.2100 |
| XGBoost | 0.8906 | 0.5133 | 0.5841 | 0.9885 | 0.9435 | 0.9184 | **0.2748** |
| KMeans (distance score) | 0.0610 | 0.1163 | 0.8333 | 0.0231 | 0.1817 | 0.3613 | 0.0308 |
| LightGBM | 0.8462 | 0.5130 | **1.0000** | 0.9782 | **0.9622** | **0.9339** | 0.1975 |
| Isolation Forest | 0.0633 | 0.1895 | 0.3478 | 0.0250 | 0.2699 | 0.4533 | 0.0179 |

### Recall

| Model | ULB (real) | IEEE-CIS (real) | Xente (real) | PaySim (synth.) | Sparkov (synth.) | BankSim (synth.) | Bank Account Fraud (synth.) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.6667 | 0.3519 | **1.0000** | 0.2529 | 0.6396 | 0.7674 | 0.1946 |
| Random Forest | **0.7600** | 0.3912 | 0.4242 | **0.9970** | 0.8639 | 0.8318 | 0.1557 |
| XGBoost | **0.7600** | 0.4323 | **1.0000** | 0.8663 | **0.9105** | **0.8614** | 0.2220 |
| KMeans (distance score) | 0.4667 | 0.2881 | 0.0758 | 0.3754 | 0.3133 | 0.4598 | 0.1004 |
| LightGBM | 0.7333 | **0.4606** | 0.4848 | 0.8845 | 0.9030 | 0.8455 | **0.2999** |
| Isolation Forest | 0.3200 | 0.3408 | 0.8485 | 0.5993 | 0.4457 | 0.5773 | 0.1842 |

### F1

| Model | ULB (real) | IEEE-CIS (real) | Xente (real) | PaySim (synth.) | Sparkov (synth.) | BankSim (synth.) | Bank Account Fraud (synth.) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.7874 | 0.3410 | 0.6875 | 0.3070 | 0.4390 | 0.8040 | 0.2117 |
| Random Forest | **0.8201** | 0.4546 | 0.5714 | **0.9985** | 0.8993 | 0.8652 | 0.1788 |
| XGBoost | **0.8201** | 0.4693 | **0.7374** | 0.9234 | 0.9267 | **0.8890** | **0.2456** |
| KMeans (distance score) | 0.1079 | 0.1657 | 0.1389 | 0.0435 | 0.2300 | 0.4047 | 0.0472 |
| LightGBM | 0.7857 | **0.4854** | 0.6531 | 0.9290 | **0.9317** | 0.8875 | 0.2381 |
| Isolation Forest | 0.1057 | 0.2436 | 0.4934 | 0.0479 | 0.3362 | 0.5078 | 0.0326 |

## Columns removed from each dataset

**ULB** (Machine Learning Group - ULB (Kaggle mlg-ulb/creditcardfraud)). Split: time-ordered on 'Time': train < 120396.0, 120396.0 <= val < 145247.80000000002, test >= 145247.80000000002.
- Class: label
- Time: used for the split; replaced by hour of day
- Amount: replaced by log_amount

**IEEE-CIS** (IEEE-CIS and Vesta (Kaggle competition ieee-fraud-detection, labelled train files)). Split: time-ordered on 'TransactionDT': train < 8745782.399999999, 8745782.399999999 <= val < 12192853.600000001, test >= 12192853.600000001.
- isFraud: label
- TransactionID: row ID
- TransactionDT: used for the split; replaced by hour and weekday
- TransactionAmt: replaced by log_amt

**Xente** (Xente Fraud Detection Challenge, Zindi 2019 (Kaggle mirror atwine/xente-challenge)). Split: time-ordered on 't_sec': train < 4969830.4, 4969830.4 <= val < 6446597.8, test >= 6446597.8.
- FraudResult: label
- TransactionId, BatchId, AccountId, SubscriptionId, CustomerId: IDs (AccountId only used to build history features)
- CurrencyCode, CountryCode: constant (UGX, 256)
- Amount, Value: replaced by log_value and is_credit
- TransactionStartTime: used for the split; replaced by hour and weekday

**PaySim** (Lopez-Rojas et al. 2016 (Kaggle ealaxi/paysim1)). Split: time-ordered on 'step': train < 281.0, 281.0 <= val < 354.0, test >= 354.0.
- isFraud: label
- newbalanceOrig, newbalanceDest: known only after the transfer (leakage, plan 2.1.2)
- isFlaggedFraud: output of the simulator's own rule, not an input
- nameOrig, nameDest: IDs (nameDest only used to build history features)
- CASH_IN, DEBIT, PAYMENT rows: no fraud occurs in these types

**Sparkov** (Harris (Sparkov generator), published by Shenoy 2020 (Kaggle kartik2112/fraud-detection)). Split: publisher split by date: fraudTrain.csv -> train (first 80% by time, to 2020-03-06 07:15:17) and val (to 2020-06-21 12:13:37); fraudTest.csv -> test (from 2020-06-21 12:14:25).
- is_fraud: label
- first, last, street, city, zip, lat, long, dob, job, cc_num, trans_num: personal details or IDs (replaced by age, distance, history features)
- merchant: high-cardinality ID
- unix_time, trans_date_trans_time: used for the split; replaced by hour and weekday

**BankSim** (Lopez-Rojas and Axelsson 2014 (Kaggle ealaxi/banksim1)). Split: time-ordered on 'step': train < 114.0, 114.0 <= val < 147.0, test >= 147.0.
- fraud: label
- customer: ID (only used to build history features)
- zipcodeOri, zipMerchant: constant (28007)
- step: used for the split

**Bank Account Fraud** (Jesus et al. 2022, NeurIPS (Kaggle sgpjesus/bank-account-fraud-dataset-neurips-2022, Base.csv)). Split: by application month: train months 0-4, val month 5, test months 6-7.
- fraud_bool: label
- month: used for the split
- device_fraud_count: constant in the Base variant
