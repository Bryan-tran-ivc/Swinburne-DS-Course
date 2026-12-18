# COS10022 Data Science Principles: practice quiz helper

## The situation
- Huy (Swinburne student) has a **practice quiz**: 34 questions (multiple choice, fill-in-the-blank, KNIME workflow).
- Scope: **theory from Weeks 9–11** (Basic Data Analytics Methods / hypothesis testing, ANN, Communication & Model Deployment)
  and **KNIME from Weeks 1–8**.
- How he wants to work: **he sends a question and Claude answers it**, with a short explanation so he learns as well.
  Keep answers direct: the answer first, then 1–3 lines on why. Use the lecture wording.
- Course materials are in the parent folder: `../Lectures/` (lecture PDFs, Weeks 1–11), `../Test 2/Resources/Week NN/`
  (labs, datasets, the lecturer's .knwf workflows), `../Example Workflows/`.
- The cheat sheet `COS10022_PracticeQuiz_CheatSheet_A4.pdf` (in this folder) summarises the quiz content.

## KNIME questions: run the REAL KNIME engine (exact answers)
KNIME 5.12 is installed at `/Applications/KNIME 5.12.0.app`. This kit runs it **headless** (no GUI, the app is not modified):

- `claude_code_kit/claude.knimerunner_1.0.0.jar`: a small OSGi application (source in `runner_src/`) that loads a workflow,
  executes every node, and writes each output port to CSV (`<Node name> <id> port<N>.csv`; row 2 holds the column types; `?` = missing).
- `claude_code_kit/setup_mac.sh`: one-time setup (copies the jar + a config to `~/.claude_knime`). Run it once, then `python3 claude_code_kit/selftest.py`
  (expected: Decision Tree on Iris, 80% random partition with seed 42 → accuracy 1.0 on 30 test rows).
- `claude_code_kit/kwf.py`: Python builder. It writes real workflow folders from **126 KNIME-saved node templates**
  (`claude_code_kit/templates/`, taken from the course and example workflows) and runs them:

```python
import sys; sys.path.insert(0, "claude_code_kit")
from kwf import KWF, csv_reader, partitioner, run_knwf
KWF.show("Normalizer")                      # print a node's settings keys and defaults
w = KWF()
r = csv_reader(w, "/abs/path/data.csv", header=True)
p = partitioner(w, 0.7, mode="Random", seed=123)      # mode: First | Linear | Random | Stratified
n = w.node("Normalizer", mode="Z_SCORE")              # settings: paths inside the node's model config
w.connect(r, 1, p, 1); w.connect(p, 1, n, 1)          # ports are numbered like KNIME (first data port = 1)
res = w.run()                                         # dict of DataFrames; res.get_table(node, port)
w.export_knwf("question_7.knwf")                      # Huy can import this into KNIME to compare
res = run_knwf("../Test 2/Resources/Week 08/Week08_DataPreparation.knwf",
               data_map={"iris.data": "/abs/path/iris.data"})   # run an existing workflow, remapping file paths
```
- Lists become KNIME string arrays (for example `column-filter/included_names=["a","b"]`). Column filters usually also need
  `column-filter/enforce_option="EnforceInclusion"`. Always check the keys with `KWF.show(...)` first.
- Reading `iris.data` (no header): use `csv_reader(..., header=False)`. Columns then become `Column0…Column4`
  (the old File Reader names them `Col0…`).
- Unseeded random sampling gives different results on every run, even in KNIME. If a question gives no seed, say so and give the range.

Verified on the Linux headless copy: Week 8 Linear partition (105/45), seeded Row Sampling, Shuffle order and
Normalizer / Normalizer (Apply) values were **identical** to the results saved by Huy's own KNIME run.

## Fallback: Python simulator (no KNIME needed)
`claude_code_kit/knime_sim_py/kn.py` has one function per node (`kn.partitioning(df, 0.8, mode="random", seed=42)`, `kn.scorer`,
`kn.rule_engine`, `kn.association_rule_learner`, ...). It matches KNIME exactly for deterministic nodes and seeded random sampling
(a bit-exact `java.util.Random` + `Collections.shuffle`). Decision Tree, Random Forest and MLP results are approximate.

## Key facts already checked against KNIME
- Partitioning, Relative: k = floor(n × fraction). Random with a seed = `Collections.shuffle(rows, new Random(seed))`, then the first k rows, kept in their original order.
- The Normalizer's z-score uses the sample SD (n−1). The Statistics node also uses n−1 and gives the median.
- Week 7 Association Rule Learner (support 0.1, confidence 0.8) on the shopping list gives 5 rules, all with Cheese as the consequent
  (confidence 0.857, 0.831, 0.810, 0.805, 0.800).
- Week 3 DBSCAN on housing (longitude, latitude), ε = 0.3, MinPts = 30: 5 clusters + 373 Noise.
- Scorer: First column = actual, Second = prediction. Output 2 holds TP/FP/TN/FN, Recall, Precision, Sensitivity, Specificity,
  F-measure, and Accuracy + Cohen's kappa in the Overall row.
