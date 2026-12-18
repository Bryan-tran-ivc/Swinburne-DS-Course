# kn.py — KNIME node simulator (COS10022)

One Python function per KNIME node. Example (Week 8 style):

```python
import kn
iris = kn.file_reader("iris.data", has_header=False)            # Col0..Col4
iris = kn.column_rename(iris, {"Col4": "Class"})
train, test = kn.partitioning(iris, 0.7, mode="random", seed=42)  # exact with seed
dt = kn.tree_learner(train, "Class")                              # approximate
kn.scorer(kn.tree_predictor(dt, test), "Class", "Prediction (Class)")
```

Exact vs KNIME: readers, filters, rename, missing value, statistics, normalizer (z-score uses n-1),
partitioning / row sampling (take from top, random WITH seed), rule engine, string manipulation,
math formula, cell splitter, binner, groupby, pivoting, scorer, numeric scorer, linear regression,
naive bayes, association rule learner, DBSCAN.
Approximate: linear sampling, no-seed random, shuffle order, decision tree (no MDL pruning),
random forest / GBT / XGBoost / MLP, k-means random init.
Needs: pandas, numpy, scipy, scikit-learn, statsmodels.
