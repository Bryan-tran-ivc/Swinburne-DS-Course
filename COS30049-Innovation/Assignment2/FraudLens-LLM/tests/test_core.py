import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from src.fraudlens_llm.data import (_retail_split, clean, encode_row, fact_problems, key, prepare, prompt,
                                    result_phrases, result_questions)


class FakeEncoder:
    def encode(self, text):
        return [ord(x) % 100 + 1 for x in text]


class DataTests(unittest.TestCase):
    def test_response_labels_shift_once_and_end_with_eos(self):
        row = dict(instruction="Card", input="", output="OK")
        ids, labels = encode_row(row, FakeEncoder(), 1024)
        self.assertEqual(len(ids), len(labels))
        self.assertEqual(labels[-3:-1], FakeEncoder().encode("OK"))
        self.assertEqual(labels[-1], 50256)
        self.assertTrue(all(x == -100 for x in labels[:-3]))

    def test_cut_answer_has_no_eos_and_fills_the_limit(self):
        prefix = len(FakeEncoder().encode(prompt(dict(instruction="Card", input=""))))
        limit = prefix + 10
        # 9 answer tokens plus EOS fit exactly; 10 do not leave room for EOS.
        fits = encode_row(dict(instruction="Card", input="", output="x"*9), FakeEncoder(), limit)
        cut = encode_row(dict(instruction="Card", input="", output="x"*50), FakeEncoder(), limit)
        self.assertEqual(fits[1][-1], 50256)
        self.assertNotEqual(cut[1][-1], 50256)
        for ids, labels in (fits, cut):
            self.assertEqual(len(ids), limit-1)
            self.assertEqual(len(ids), len(labels))

    def test_prepared_file_hashes_match_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)/"data.json"
            source.write_text(json.dumps([dict(instruction=f"Q {i}", output=f"A {i}") for i in range(40)]))
            manifest = prepare({"seed": 5}, Path(temp)/"prepared", str(source))
            for name, expected in manifest["sha256"].items():
                raw = (Path(temp)/"prepared"/f"{name}.json").read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)

    def test_local_split_is_disjoint(self):
        with tempfile.TemporaryDirectory() as temp:
            rows = [dict(instruction=f"Question {i}", output=f"Answer {i}") for i in range(40)]
            rows.append(dict(instruction="question 2", output="duplicate"))
            source = Path(temp)/"data.json"
            source.write_text(json.dumps(rows))
            out = Path(temp)/"prepared"
            manifest = prepare({"seed": 5}, out, str(source))
            self.assertEqual(sum(manifest["counts"].values()), 40)
            groups = [set(map(key, json.loads((out/f"{x}.json").read_text())))
                      for x in ("train", "dev", "test")]
            self.assertFalse(groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2])

    def test_retail_response_groups_do_not_cross_splits(self):
        rows = []
        for i in range(30):
            for j in range(2):
                rows.append(dict(instruction=f"Question {i}-{j}", response=f"Template {i}",
                                 category="CARD"))
        rows.append(dict(instruction="bad", response="Call {{Bank Name}}", category="CARD"))
        rows.append(dict(instruction="bad", response="Visit [website URL] now", category="CARD"))
        parts, rejected, count = _retail_split(rows, 2, 60)
        self.assertEqual(rejected, 2)
        self.assertEqual(count, 60)
        responses = [{r["output"] for group in part for r, cat in group} for part in parts]
        self.assertFalse(responses[0]&responses[1] or responses[0]&responses[2] or responses[1]&responses[2])


class FactCheckTests(unittest.TestCase):
    ROW = dict(qtype="why", input="Risk level: high\n- the payment amount raised the score\n- the hour of the payment lowered the score",
               facts=dict(level="high", score=0.91, threshold=0.45, flagged=True, cluster=None))
    PHRASES = ["the payment amount raised the score", "the payment amount lowered the score",
               "the hour of the payment raised the score", "the hour of the payment lowered the score",
               "the merchant category raised the score"]

    def check(self, text, **changes):
        return fact_problems(text, {**self.ROW, **changes}, self.PHRASES)

    def test_correct_answer_passes(self):
        good = "This card payment is high risk and was flagged for review, mainly because the payment amount raised the score."
        self.assertEqual(self.check(good), ([], []))

    def test_wrong_facts_are_caught(self):
        reason = "the payment amount raised the score"
        for text in (f"It is medium risk because {reason}.",
                     f"It is high risk at 0.75 because {reason}.",
                     "It is high risk because the merchant category raised the score.",
                     f"It is high risk and was not flagged for review because {reason}.",
                     f"It is high risk because the hour of the payment lowered the score and {reason}."):
            self.assertTrue(self.check(text)[0], text)

    def test_unanswered_question_is_caught(self):
        self.assertEqual(self.check("It is high risk.")[1], ["does not answer the why question"])
        self.assertTrue(self.check("I can only answer questions about this result.")[1])
        self.assertEqual(self.check("I can only answer questions about this result.", qtype="offtopic"), ([], []))


class PreparedDataTests(unittest.TestCase):
    def test_fraudlens_data_matches_manifest_and_holds_out_test_wording(self):
        d = Path(__file__).resolve().parents[1]/"data/prepared_fraudlens"
        manifest = json.loads((d/"manifest.json").read_text(encoding="utf-8"))
        rows = {}
        for name, expected in manifest["sha256"].items():
            raw = (d/f"{name}.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)
            rows[name] = [r for r in json.loads(raw) if r["source"] == "fraudlens"]
            self.assertEqual(len(rows[name]), manifest["counts_by_source"][name]["fraudlens"])
        self.assertFalse({r["instruction"] for r in rows["train"]} & {r["instruction"] for r in rows["test"]})
        phrases = {ch: [x.lower() for x in v] for ch, v in manifest["fraudlens"]["factor_phrases"].items()}
        for row in rows["train"][:500] + rows["test"]:
            self.assertEqual(fact_problems(row["output"], row, phrases[row["facts"]["channel"]]), ([], []), row["output"])


class ExportedResultTests(unittest.TestCase):
    def test_exported_results_match_the_format_the_chat_reads(self):
        path = Path(__file__).resolve().parents[2]/"FraudLens-ML/evaluation/results/risk_results.json"
        if not path.exists():
            self.skipTest("exported results not available")
        results = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual([r["id"] for r in results], list(range(1, len(results)+1)))
        for r in results:
            f, lines = r["facts"], r["input"].splitlines()
            self.assertEqual(lines[1:6], [f"Risk level: {f['level']}", f"Score: {f['score']:.2f}",
                                          f"Review threshold: {f['threshold']:.2f}",
                                          f"Flagged for review: {'yes' if f['flagged'] else 'no'}",
                                          "Factors, most important first:"])
            self.assertEqual(f["flagged"], f["score"] >= f["threshold"])
            self.assertEqual(f["level"] == "low", not f["flagged"])
            self.assertIn(len(lines[6:]), (1, 2, 3))
        phrases = result_phrases(results)
        self.assertIn(results[0]["input"].splitlines()[6][2:].lower(), phrases)
        self.assertEqual(sorted({r["qtype"] for r in result_questions(results, [
            dict(source="fraudlens", qtype=q, instruction=q) for q in ("why", "score", "cluster")])}), ["score", "why"])


class NotebookTests(unittest.TestCase):
    def test_code_cells_compile_and_workflow_is_in_order(self):
        path = Path(__file__).resolve().parents[1]/"notebooks/Kaggle_2xT4_training.ipynb"
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        code = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
        for source in code:
            compile("\n".join(l for l in source.splitlines() if not l.startswith("%")), "cell", "exec")
        markers = ["SESSION_STARTED =", "'--max-steps', '100'", "shutil.copytree(previous,full", "cmd.append('--resume')", "'--split','test'"]
        positions = [next(i for i, s in enumerate(code) if m in s) for m in markers]
        self.assertEqual(positions, sorted(positions))


class SmallTalkTests(unittest.TestCase):
    def test_replies_when_the_whole_message_is_small_talk(self):
        from src.fraudlens_llm.small_talk import small_talk
        for message in ("hey", "Hello there!", "heyyyy", "good morning", "hey who are you", "what's up?", "sup",
                        "How are you today?", "how r u", "ok thanks bro", "Thanks a lot!", "thx", "aight", "bye",
                        "see ya", "are you a bot?", "tell me a joke please", "can you tell me a joke", "what's your name",
                        "what is your favourite colour?", "what's the weather like today", "you're stupid", "i'm so tired",
                        "who wrote romeo and juliet", "what is the capital of Ha Noi", "quit"):
            self.assertIsNotNone(small_talk(message), message)

    def test_everything_else_reaches_the_model(self):
        from src.fraudlens_llm.small_talk import small_talk
        for message in ("hi , what is the score here?", "hi , where is vietnam?", "why was this flagged?", "why?", "why",
                        "help me block my card", "what is a credit card", "who are the highest risk customers?",
                        "thanks, why is the score so high?", "tell me why", "what now?", "what do you recommend?",
                        "they are", "", "   ", "xin chào", "cảm ơn"):
            self.assertIsNone(small_talk(message), message)

    def test_no_risk_question_in_the_data_is_caught(self):
        from src.fraudlens_llm.small_talk import small_talk
        questions = set()
        for split in ("train", "dev", "test"):
            path = Path(__file__).parent.parent/"data/prepared_fraudlens"/f"{split}.json"
            if not path.exists():
                self.skipTest("prepared data not available")
            questions |= {r["instruction"] for r in json.loads(path.read_text(encoding="utf-8"))
                          if r.get("qtype") not in (None, "offtopic")}
        self.assertEqual(sorted(q for q in questions if small_talk(q)), [])

    def test_serious_messages_and_repeats(self):
        from src.fraudlens_llm.small_talk import CRISIS_REPLY, small_talk
        self.assertEqual(small_talk("I lost all my money and i wanna kill myself"), CRISIS_REPLY)
        self.assertIn("contact your bank", small_talk("i lost my card"))
        self.assertIn("English", small_talk("你好"))
        self.assertIn("English", small_talk("?"))
        jokes = [small_talk("tell me a joke") for _ in range(5)]
        self.assertEqual(len(set(jokes)), 5)


class ChatTests(unittest.TestCase):
    RESULT = dict(id=1, dataset="ULB", model="XGBoost", actual_fraud=True,
                  input="Channel: card payment\nRisk level: high\nScore: 0.91\nReview threshold: 0.73\n"
                        "Flagged for review: yes\nFactors, most important first:\n- the payment amount raised the score",
                  facts=dict(channel="card", level="high", score=0.91, threshold=0.73, flagged=True, cluster=None))

    def run_chat(self, messages):
        """Run the chat on one result with a stand-in model; return its output and the prompts the model saw."""
        import contextlib
        import io
        from unittest import mock
        import torch
        import chat

        prompts = []

        class Enc:
            def encode(self, text):
                prompts.append(text)
                return [1, 2]

            def decode(self, ids):
                return "It is scored 0.999."

        class Model:
            def eval(self):
                return self

            def __call__(self, x):
                logits = torch.zeros(1, x.size(1), 50257)
                logits[0, -1, 50256 if x.size(1) > 2 else 7] = 1  # one token, then stop
                return logits

        out = io.StringIO()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"risk_results.json"
            path.write_text(json.dumps([self.RESULT]), encoding="utf-8")
            with mock.patch.object(chat, "build_model", return_value=Model()), \
                    mock.patch.object(chat.tiktoken, "get_encoding", return_value=Enc()), \
                    mock.patch("sys.argv", ["chat.py", "--results", str(path)]), \
                    mock.patch("builtins.input", side_effect=messages + ["/quit"]), \
                    contextlib.redirect_stdout(out):
                chat.main()
        return out.getvalue(), prompts

    def test_chat_uses_the_result_flags_wrong_facts_and_switches_to_no_result(self):
        out, prompts = self.run_chat(["ping", "why?", "/none", "what is a card?"])
        self.assertEqual(len(prompts), 2)  # "ping" got a fixed reply and never reached the model
        self.assertIn("FraudLens: Pong.", out)
        self.assertIn("### Context:", prompts[0])
        self.assertNotIn("### Context:", prompts[1])
        # 0.999 can never match a result, which shows scores to two decimals.
        self.assertEqual(out.count("Fact check: wrong number"), 1)
        self.assertEqual(out.count("FraudLens: It is scored 0.999."), 2)

    def test_chat_fetches_a_transaction_by_number_and_never_invents_a_missing_one(self):
        out, prompts = self.run_chat(["/none", "show me transaction 1", "/none", "why was transaction #1 flagged?",
                                      "what is the score of payment 999?"])
        self.assertEqual(out.count("--- Transaction 1: ULB, XGBoost ---"), 3)
        self.assertEqual(len(prompts), 1)  # showing a result and refusing a missing one need no model
        self.assertIn("why was this transaction flagged?", prompts[0])
        self.assertIn("Score: 0.91", prompts[0])
        self.assertIn("no result for transaction 999", out)


class ModelTests(unittest.TestCase):
    def test_rasbt_model_lora_updates_and_ties_embeddings(self):
        import torch
        from src.fraudlens_llm.model import adapter_state, build_model
        c = {"lora_rank": 2, "lora_alpha": 4}
        torch.manual_seed(123)
        model = build_model(c, tiny=True)
        self.assertIs(model.out_head.weight, model.tok_emb.weight)
        self.assertFalse(model.out_head.weight.requires_grad)
        optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=.01)
        before = {k: v.clone() for k, v in adapter_state(model).items()}
        ids = torch.tensor([[2, 3, 4]])
        loss = torch.nn.functional.cross_entropy(model(ids).reshape(-1, 128),
                                                torch.tensor([3, 4, 5]))
        loss.backward()
        optimizer.step()
        after = adapter_state(model)
        self.assertTrue(any(not torch.equal(before[k], after[k]) for k in before))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"adapter.pt"
            torch.save(after, path)
            model.eval()
            expected = model(ids).detach()
            frozen = model.tok_emb.weight.detach().clone()
            torch.manual_seed(123)
            other = build_model(c, tiny=True)
            from src.fraudlens_llm.model import load_adapter
            load_adapter(other, path)
            other.eval()
            self.assertTrue(torch.equal(other.tok_emb.weight, frozen))
            self.assertTrue(torch.allclose(other(ids), expected, atol=1e-6))


if __name__ == "__main__":
    unittest.main()
