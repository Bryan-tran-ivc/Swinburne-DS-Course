"""Builds Iris -> Partitioning(80%, seed 42) -> Decision Tree -> Scorer and runs it in real KNIME. Expect accuracy 1.0 on 30 rows."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kwf import KWF, csv_reader, partitioner
iris = os.path.join(HERE, "..", "..", "Test 2", "Resources", "Week 05", "Iris.csv")
w = KWF()
r = csv_reader(w, os.path.abspath(iris)); p = partitioner(w, 0.8, mode="Random", seed=42)
l = w.node("Decision Tree Learner", classifyColumn="Species", splitQualityMeasure="Gini index", pruningMethod="No pruning")
pr = w.node("Decision Tree Predictor"); s = w.node("Scorer", first="Species", second="Prediction (Species)")
w.connect(r, 1, p, 1); w.connect(p, 1, l, 1); w.connect(l, 1, pr, 1); w.connect(p, 2, pr, 2); w.connect(pr, 1, s, 1)
res = w.run()
print(res.get_table(s, 1)); print(res.get_table(s, 2).T)
