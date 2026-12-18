"""Chat in the terminal with the trained FraudLens model about real fraud model results.

    python chat.py

Results come from FraudLens-ML/training_model/export_risk_results.py. Ask about one by number, such as
"why was transaction 12 flagged?". Each question is answered on its own, because the model was trained
on single questions and has no memory of earlier turns. Small talk gets fixed replies, because the model
was not trained on it; everything else goes to the model.
"""
import argparse
import json
import random
import re
from pathlib import Path

import tiktoken
import torch

from src.fraudlens_llm.data import fact_problems, result_phrases
from src.fraudlens_llm.evaluate import generate
from src.fraudlens_llm.model import build_model
from src.fraudlens_llm.small_talk import small_talk

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT.parent/"FraudLens-ML/evaluation/results/risk_results.json"
COMMANDS = "Commands: /list = all results, /new = another result, /none = no result (banking questions), /quit = exit"
TRANSACTION = re.compile(r"\b(?:transaction|payment|result|tx)\s*(?:number\s*|no\.?\s*|#\s*)?(\d+)\b", re.I)
ONLY_ASKS_TO_SHOW = re.compile(r"(?:(?:show|open|get|fetch|find|load|look up|pull up)\s+)?(?:me\s+)?(?:the\s+)?"
                               r"(?:results?\s+(?:for|of)\s+)?this transaction\W*", re.I)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--export-dir", type=Path, default=ROOT/"models/fraudlens_gpt2xl")
    p.add_argument("--results", type=Path, default=RESULTS)
    a = p.parse_args()
    config = json.loads((a.export_dir/"model_config.json").read_text(encoding="utf-8"))
    results = json.loads(a.results.read_text(encoding="utf-8"))
    by_id = {r["id"]: r for r in results}
    phrases = result_phrases(results)

    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    print(f"Loading GPT-2 XL on {device}. The first run downloads the 6.4 GB base weights.")
    if device.type == "cpu":
        print("No GPU found, so answers will be slow.")
    model = build_model(config, adapter=a.export_dir/"adapter.pt", device=device).eval()
    enc = tiktoken.get_encoding("gpt2")

    def show(row):
        print(f"\n--- Transaction {row['id']}: {row['dataset']}, {row['model']} ---\n{row['input']}\n" if row else
              "\nNo risk result. Banking answers have not been fact-checked and can be wrong.\n")
        return row

    print(COMMANDS)
    row = show(random.choice(results))
    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question == "/quit":
            break
        if question == "/list":
            for r in results:
                f = r["facts"]
                print(f"{r['id']:>4}  {r['dataset']:<9} {f['level']:<7} score {f['score']:.2f}  {'flagged' if f['flagged'] else ''}")
            print()
            continue
        if question in ("/new", "/none"):
            row = show(random.choice(results) if question == "/new" else None)
            continue
        if question.startswith("/"):
            print(COMMANDS)
            continue
        asked = TRANSACTION.search(question)
        if asked:
            if int(asked[1]) not in by_id:
                print(f"FraudLens: I have no result for transaction {asked[1]}. Results run from 1 to {len(results)}; /list shows them.\n")
                continue
            row = show(by_id[int(asked[1])])
            question = TRANSACTION.sub("this transaction", question)
            if ONLY_ASKS_TO_SHOW.fullmatch(question):
                continue
        if reply := small_talk(question):
            print("FraudLens:", reply, "\n")
        elif question:
            try:
                answer = generate(model, enc, dict(instruction=question, input=row["input"] if row else ""),
                                  device, config["context_length"], max_new_tokens=200)
            except ValueError:
                print("That question is too long.")
                continue
            print("FraudLens:", answer)
            if row:
                # The question type is unknown here, so only wrong facts are checked, not whether it answered.
                wrong, _ = fact_problems(answer, dict(row, qtype="offtopic"), phrases)
                if wrong:
                    print("  Fact check:", ", ".join(wrong))
            print()


if __name__ == "__main__":
    main()
