"""Tests of ``app.services.assistant``: the prompt text, the state machine, the fact-check warnings, the 503 when the
model cannot answer, and the serialised, time-limited generation.

Most tests need neither PyTorch nor the model: they replace the model call (``_run_model``) or the loader. The few
tests that run Assignment 2's real ``generate`` on a tiny random model skip themselves when PyTorch or tiktoken is
not installed (``pytest.importorskip``), so the suite passes with and without them.
"""

from __future__ import annotations

import sys
import threading
import time
from types import SimpleNamespace

import pytest

from app.services import assistant
from app.errors import ApiError
from app.services.assistant import Assistant, AssistantUnavailable, Runtime, build_context, fact_check

# A2 test helper: conftest.py puts backend/ml on sys.path, which is where Assignment 2's export script lives.
from training_model import export_risk_results as a2_export


def prediction(**overrides) -> dict:
    """A saved Prediction as ``scoring.get_prediction`` returns it (only the parts the assistant reads)."""
    base = {
        "id": 17, "dataset": "xente", "dataset_name": "Xente mobile money",
        "model": {"key": "tuned_random_forest", "name": "Tuned Random Forest", "family": "classification",
                  "is_final": True},
        "score": 0.912, "score_kind": "probability", "threshold": 0.5824, "high_threshold": 0.7912,
        "score_ratio": 1.566, "flagged": True, "risk_level": "high",
        "factors": [{"field": "amount", "label": "Amount", "direction": "raised", "delta": 0.62},
                    {"field": "hour", "label": "Hour of day", "direction": "lowered", "delta": -0.1},
                    {"field": "ProductId", "label": "Product", "direction": "raised", "delta": 0.05}],
        "extras": {"expected_amount": {"expected": 1200.0, "actual": 500000.0, "ratio": 416.7, "currency": "UGX"},
                   "cluster": {"group": 2, "distance": 51.2, "threshold": 42.8, "flagged": True}},
    }
    base.update(overrides)
    return base


def not_flagged() -> dict:
    """A low-risk result."""
    return prediction(score=0.02, risk_level="low", flagged=False, score_ratio=0.03,
                      factors=[{"field": "amount", "label": "Amount", "direction": "lowered", "delta": -0.2}])


def fake_runtime() -> Runtime:
    """A runtime for tests that replace ``_run_model`` (nothing in it is used)."""
    return Runtime(model=None, encoder=None, device=None, context_length=512, description="test")


def ready_assistant() -> Assistant:
    """An assistant that has loaded a fake runtime (state ``ready``)."""
    service = Assistant(state=SimpleNamespace(), loader=fake_runtime)
    service.start_loading().join(5)
    assert service.status == "ready"
    return service


# ----------------------------------------------------------------------------- the prompt text
@pytest.mark.parametrize("dataset,channel", [("ulb", "card payment"), ("ieee_cis", "card payment"),
                                             ("xente", "online payment")])
def test_prompt_text_equals_assignment_2s_context_function(dataset, channel):
    # The model only knows this exact layout, so compare with the function that wrote its training format.
    p = prediction(dataset=dataset)
    # Assignment 2 names its inputs by model column ("Amount"); the app's form field "amount" means the same.
    factors = [("Amount" if f["field"] == "amount" else f["field"], f["direction"]) for f in p["factors"]]
    expected = a2_export.context(channel, p["score"], p["threshold"], factors)
    assert build_context(p) == expected


def test_prompt_text_for_not_flagged_and_anonymised_inputs():
    p = prediction(dataset="ulb", score=0.0000066, threshold=0.7253, risk_level="low", flagged=False,
                   factors=[{"field": "hour", "label": "Hour", "direction": "lowered", "delta": -0.1},
                            {"field": "V21", "label": "V21", "direction": "lowered", "delta": -0.1}])
    expected = a2_export.context("card payment", 0.0000066, 0.7253, [("hour", "lowered"), ("V21", "lowered")])
    assert build_context(p) == expected
    assert "Flagged for review: no" in build_context(p)
    assert "- the input V21 lowered the score" in build_context(p)


def test_factor_wording_table_agrees_with_assignment_2():
    for column, phrase in a2_export.FACTOR_NAMES.items():
        assert assistant.FACTOR_PHRASES[column] == phrase


def test_channels_agree_with_assignment_2_and_cover_every_dataset():
    for key, value in a2_export.CHANNELS.items():
        assert assistant.CHANNELS[key] == value
    assert set(assistant.CHANNELS) == {"ulb", "ieee_cis", "xente", "sparkov", "banksim", "baf"}


def test_fact_check_accepts_a_correct_answer_and_names_wrong_facts():
    p = prediction()
    context = build_context(p)
    good = "The risk is high: the score 0.91 is above the threshold 0.58, so it was flagged for review."
    assert fact_check(p, context, good) == []
    assert "wrong number" in fact_check(p, context, "The score is 0.55.")
    assert "wrong risk level" in fact_check(p, context, "This is low risk.")
    assert "factor not in the result" in fact_check(p, context, "The device details raised the score.")


def unavailable(service: Assistant, p: dict | None, message: str = "Why?") -> ApiError:
    """Ask, and return the 503 the assistant raises when the model cannot answer."""
    with pytest.raises(ApiError) as caught:
        service.answer(p, message)
    assert (caught.value.status, caught.value.code) == (503, "assistant_unavailable")
    return caught.value


# ----------------------------------------------------------------------------- state machine, assistant off
def test_off_assistant_answers_nothing_and_says_it_is_off():
    state = SimpleNamespace()
    service = Assistant(state=state)
    assert service.status == "off" and state.assistant_status == "off"
    assert service.info()["model"] is None and "switched off" in service.info()["detail"]
    assert "switched off" in unavailable(service, prediction()).message
    assert "switched off" in unavailable(service, prediction(), "hello").message   # no fixed small-talk reply


def test_get_creates_an_off_assistant_when_the_app_has_none():
    app = SimpleNamespace(state=SimpleNamespace())
    service = assistant.get(app)
    assert service.status == "off" and assistant.get(app) is service and app.state.assistant_status == "off"


# ----------------------------------------------------------------------------- state machine, loading
def test_loading_runs_in_a_background_thread_and_ends_ready():
    release = threading.Event()

    def slow_loader() -> Runtime:
        release.wait(5)
        return fake_runtime()

    state = SimpleNamespace()
    service = Assistant(state=state, loader=slow_loader)
    thread = service.start_loading()
    assert service.status == "loading" and state.assistant_status == "loading"   # start_loading returned at once
    assert "starting up" in unavailable(service, prediction()).message
    release.set()
    thread.join(5)
    assert service.status == "ready" and state.assistant_status == "ready"
    assert service.info()["model"] == assistant.MODEL_NAME


@pytest.mark.parametrize("error,words", [
    (AssistantUnavailable("No NVIDIA GPU was found."), "No NVIDIA GPU"),
    (MemoryError(), "Not enough memory"),
    (RuntimeError("CUDA out of memory. Tried to allocate 2 GiB"), "Not enough memory"),
    (OSError("no internet"), "downloaded or read"),
    (ValueError("boom"), "could not be loaded")])
def test_a_failed_load_gives_failed_with_a_reason_and_questions_get_a_503(error, words, caplog):
    def failing() -> Runtime:
        raise error

    state = SimpleNamespace()
    service = Assistant(state=state, loader=failing)
    service.start_loading().join(5)
    assert service.status == "failed" and state.assistant_status == "failed"
    assert words in service.info()["detail"]
    assert "could not be loaded" in caplog.text
    assert "could not be started" in unavailable(service, prediction()).message


def test_load_runtime_without_pytorch_reports_missing_packages(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)      # makes "import torch" raise ImportError
    with pytest.raises(AssistantUnavailable, match="requirements-assistant.txt"):
        assistant.load_runtime()


def test_load_runtime_refuses_a_missing_or_pointer_adapter(monkeypatch, tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("tiktoken")
    monkeypatch.setattr(assistant, "model_dir", lambda: tmp_path)
    with pytest.raises(AssistantUnavailable, match="Git LFS"):
        assistant.load_runtime("cpu")
    (tmp_path / "adapter.pt").write_bytes(b"version https://git-lfs.github.com/spec/v1\noid sha256:00\n")
    with pytest.raises(AssistantUnavailable, match="Git LFS"):
        assistant.load_runtime("cpu")


def test_load_runtime_does_not_fall_back_to_the_cpu_silently(monkeypatch, tmp_path):
    torch = pytest.importorskip("torch")
    pytest.importorskip("tiktoken")
    (tmp_path / "adapter.pt").write_bytes(b"x" * 100)
    monkeypatch.setattr(assistant, "model_dir", lambda: tmp_path)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)   # also true on a machine that has a GPU
    with pytest.raises(AssistantUnavailable, match="FRAUDLENS_ASSISTANT_DEVICE=cpu"):
        assistant.load_runtime()


# ----------------------------------------------------------------------------- the model path (model call replaced)
def test_a_correct_model_answer_is_returned_with_source_assistant(monkeypatch):
    service = ready_assistant()
    calls = []

    def fake_model(runtime, message, context):
        calls.append((message, context))
        return "It is high risk: the score 0.91 is above the threshold 0.58, so it was flagged for review."

    monkeypatch.setattr(service, "_run_model", fake_model)
    p = prediction()
    out = service.answer(p, "Why was this flagged?")
    assert out["source"] == "assistant" and out["warnings"] == [] and "0.91" in out["answer"]
    assert calls == [("Why was this flagged?", build_context(p))]     # the model saw the trained text format


def test_a_wrong_model_answer_is_kept_and_carries_the_fact_check_warning(monkeypatch):
    service = ready_assistant()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "It is low risk with a score of 0.99.")
    out = service.answer(prediction(), "Why was this flagged?")
    assert out["source"] == "assistant" and out["answer"] == "It is low risk with a score of 0.99."
    assert len(out["warnings"]) == 1
    assert "wrong risk level" in out["warnings"][0] and "wrong number" in out["warnings"][0]


def test_a_wrong_factor_or_review_flag_is_also_named(monkeypatch):
    service = ready_assistant()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "The device details raised the score.")
    assert "factor not in the result" in service.answer(prediction(), "Why?")["warnings"][0]
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "The payment was not flagged for review.")
    out = service.answer(prediction(), "Why?")
    assert out["source"] == "assistant" and "wrong review flag" in out["warnings"][0]


def test_the_wrong_channel_word_is_replaced_by_the_results_own(monkeypatch):
    service = ready_assistant()
    monkeypatch.setattr(service, "_run_model",
                        lambda r, m, c: "This card payment is high risk. Card transactions like it are reviewed.")
    out = service.answer(prediction(), "Why?")       # xente: an online (mobile-wallet) payment
    assert out["answer"] == "This online payment is high risk. Online transactions like it are reviewed."
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "This online payment uses a card number.")
    assert service.answer(prediction(dataset="ulb"), "Why?")["answer"] == "This card payment uses a card number."


def test_without_a_result_the_model_answer_carries_a_not_checked_warning(monkeypatch):
    service = ready_assistant()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "A card is a payment instrument.")
    out = service.answer(None, "What is a card?")
    assert out["source"] == "assistant" and "not been fact-checked" in out["warnings"][0]


# ----------------------------------------------------------------------------- cited sources (v2 model)
def citing_assistant() -> Assistant:
    """A ready assistant whose (fake) model was trained on library passages."""
    service = Assistant(state=SimpleNamespace(),
                        loader=lambda: Runtime(model=None, encoder=None, device=None, context_length=1024,
                                               description="test", cites_sources=True))
    service.start_loading().join(5)
    return service


def test_a_general_question_gets_library_passages_and_cited_sources(monkeypatch):
    service = citing_assistant()
    seen = []
    monkeypatch.setattr(service, "_run_model",
                        lambda r, m, c: seen.append(c) or "Credential stuffing is replaying stolen password pairs. [2]")
    out = service.answer(None, "What is credential stuffing?")
    assert seen[0].startswith("Sources:\n[1] ") and "\n[3] " in seen[0]
    assert out["warnings"] == [] and [s["n"] for s in out["sources"]] == [2]
    source = out["sources"][0]
    assert source["url"].startswith("https://") and source["title"] and source["publisher"]
    assert source["title"] in seen[0].splitlines()[2]   # the cited title is the one the model was shown as [2]


def test_a_number_that_was_not_given_is_removed_and_warned(monkeypatch):
    service = citing_assistant()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "Use MFA [1] and see Smith et al. [9].")
    out = service.answer(None, "How does multi-factor authentication help?")
    assert "[9]" not in out["answer"] and [s["n"] for s in out["sources"]] == [1]
    assert any("not given" in w for w in out["warnings"]) and any("not in the library" in w for w in out["warnings"])


def test_no_matching_passage_means_no_context_and_an_uncited_warning(monkeypatch):
    service = citing_assistant()
    seen = []
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: seen.append(c) or "France won in 2018.")
    out = service.answer(None, "Who won the world cup?")
    assert seen == [""] and out["sources"] == [] and "uncited" in out["warnings"][0]


def test_the_question_is_capitalised_and_ended_like_the_training_questions(monkeypatch):
    from app.services.assistant import tidy_question

    assert tidy_question("  what is a debit card ") == "What is a debit card"
    assert tidy_question("1+1") == "1+1" and tidy_question("Explain MFA.") == "Explain MFA."
    service = citing_assistant()
    seen = []
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: seen.append(m) or "A loan for a home.")
    service.answer(None, "what is a mortgage")
    assert seen == ["What is a mortgage"]


def test_an_answer_asking_for_account_details_is_asked_again_about_lens(monkeypatch):
    from app.services.assistant import ABOUT_LENS, ASKS_FOR_DETAILS

    service = citing_assistant()
    seen = []
    replies = iter(["I can check your balance. Could you please provide your account number or username?",
                    "Lens is an AI assistant in FraudLens. Can you share your password? It cannot see accounts."])
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: seen.append(c) or next(replies))
    out = service.answer(None, "hello")
    assert seen == ["", ABOUT_LENS]
    assert out["answer"] == "Lens is an AI assistant in FraudLens. It cannot see accounts."
    assert not ASKS_FOR_DETAILS.search("You should never share your password with anyone.")


def test_an_answer_that_only_asks_for_details_is_a_503(monkeypatch):
    service = citing_assistant()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "Please provide your card number.")
    with pytest.raises(ApiError) as caught:
        service.answer(None, "hello")
    assert caught.value.status == 503 and "account details" in caught.value.message


def test_repeated_sentences_and_a_cut_off_repeat_are_dropped():
    from app.services.assistant import drop_repeats

    looped = "A mortgage is a loan. It is a loan for a home. It is a loan for a home. It is a loan for"
    assert drop_repeats(looped) == "A mortgage is a loan. It is a loan for a home."
    assert drop_repeats("Phishing tricks people. [3]") == "Phishing tricks people. [3]"
    assert drop_repeats("1+1=2.") == "1+1=2."


def test_when_the_passages_do_not_cover_it_the_model_answers_from_memory(monkeypatch):
    service = citing_assistant()
    seen = []
    replies = iter(["The sources I was given do not cover this, so I cannot give a cited answer.",
                    "Credential stuffing is replaying leaked passwords on other sites."])
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: seen.append(c) or next(replies))
    out = service.answer(None, "What is credential stuffing?")
    assert seen[0].startswith("Sources:") and seen[1] == ""          # asked again, without passages
    assert out["answer"] == "Credential stuffing is replaying leaked passwords on other sites."
    assert out["sources"] == [] and "uncited" in out["warnings"][0]


def test_a_leading_greeting_is_dropped_from_a_question():
    from app.services.assistant import tidy_question

    assert tidy_question("hey what is a credit card?") == "What is a credit card?"
    assert tidy_question("Hi, how do chargebacks work") == "How do chargebacks work"
    assert tidy_question("hello") == "Hello" and tidy_question("hi there") == "Hi there"   # only before a question


def test_a_result_question_never_gets_library_passages(monkeypatch):
    service = citing_assistant()
    seen = []
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: seen.append(c) or "It was flagged for review.")
    out = service.answer(prediction(), "What is credential stuffing?")
    assert seen[0] == build_context(prediction()) and out["sources"] == []


def test_the_v1_model_gets_no_passages_even_for_general_questions(monkeypatch):
    service = ready_assistant()
    seen = []
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: seen.append(c) or "It is an attack [1].")
    out = service.answer(None, "What is credential stuffing?")
    assert seen == [""] and out["sources"] == [] and "not been fact-checked" in out["warnings"][0]


def test_v2_is_used_only_when_its_adapter_is_really_there(monkeypatch, tmp_path):
    monkeypatch.setattr(assistant, "MODEL_DIR_V2", tmp_path)
    assert assistant.model_dir() == assistant.MODEL_DIR_V1
    (tmp_path / "adapter.pt").write_bytes(b"version https://git-lfs.github.com/spec/v1\noid sha256:00\n")
    assert assistant.model_dir() == assistant.MODEL_DIR_V1
    (tmp_path / "adapter.pt").write_bytes(b"x" * 100)
    assert assistant.model_dir() == tmp_path


def test_small_talk_and_results_without_factors_go_to_the_model(monkeypatch):
    service = ready_assistant()
    asked = []
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: asked.append(m) or "Hello! Ask me about a result.")
    assert service.answer(prediction(), "hello")["source"] == "assistant"
    assert service.answer(prediction(factors=[]), "Why was this flagged?")["source"] == "assistant"
    assert asked == ["Hello", "Why was this flagged?"]       # first letter capitalised, as in training


def test_an_empty_answer_or_a_model_error_is_a_503(monkeypatch):
    service = ready_assistant()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "   ")
    assert "empty answer" in unavailable(service, prediction()).message

    def failing(runtime, message, context):
        raise ValueError("Prompt leaves no room for an answer in the configured context")

    monkeypatch.setattr(service, "_run_model", failing)
    error = unavailable(service, prediction())
    assert "could not answer" in error.message and "Prompt" not in error.message   # the cause stays in the log
    assert service.status == "ready"       # one failed question does not switch the assistant off


# ----------------------------------------------------------------------------- serialised and time-limited
def test_concurrent_requests_are_serialised(monkeypatch):
    service = ready_assistant()
    service.queue_wait = 10
    state = {"active": 0, "max": 0, "calls": 0}
    guard = threading.Lock()

    def slow_model(runtime, message, context):
        with guard:
            state["active"] += 1
            state["calls"] += 1
            state["max"] = max(state["max"], state["active"])
        time.sleep(0.05)
        with guard:
            state["active"] -= 1
        return "It is high risk: the score 0.91 was flagged for review."

    monkeypatch.setattr(service, "_run_model", slow_model)
    results: list[dict] = []
    threads = [threading.Thread(target=lambda: results.append(service.answer(prediction(), "Why?")))
               for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(20)
    assert state["calls"] == 6 and state["max"] == 1
    assert [r["source"] for r in results] == ["assistant"] * 6


def test_a_request_that_waits_too_long_for_its_turn_gets_a_busy_503(monkeypatch):
    service = ready_assistant()
    service.queue_wait = 0.05
    started, release = threading.Event(), threading.Event()

    def blocking(runtime, message, context):
        started.set()
        release.wait(5)
        return "It is high risk: the score 0.91 was flagged for review."

    monkeypatch.setattr(service, "_run_model", blocking)
    first: list[dict] = []
    thread = threading.Thread(target=lambda: first.append(service.answer(prediction(), "Why?")))
    thread.start()
    assert started.wait(5)
    assert "another question" in unavailable(service, prediction()).message
    release.set()
    thread.join(5)
    assert first[0]["source"] == "assistant"


def test_a_slow_model_times_out_and_does_not_pile_up_requests(monkeypatch):
    service = ready_assistant()
    service.generate_timeout = 0.05
    service.queue_wait = 0.05
    release = threading.Event()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: release.wait(5) and "late")
    assert "too long" in unavailable(service, prediction()).message
    # The slow generation still holds the lock, so the next question is not queued behind it for long.
    started = time.perf_counter()
    assert "another question" in unavailable(service, prediction()).message
    assert time.perf_counter() - started < 1
    release.set()
    # The worker thread frees the lock when it finishes. Wait for that itself instead of sleeping a fixed 0.2 s,
    # which was shorter than the thread's wake-up on a busy machine (the next question then got "busy").
    assert service._lock.acquire(timeout=10)
    service._lock.release()
    monkeypatch.setattr(service, "_run_model", lambda r, m, c: "It is high risk: the score 0.91 was flagged.")
    service.generate_timeout = 5
    assert service.answer(prediction(), "Why?")["source"] == "assistant"


# ----------------------------------------------------------------------------- Assignment 2's real code, tiny model
class TinyEncoder:
    """A stand-in for tiktoken: one token per character, ids 1 to 127 (the tiny model's vocabulary is 128)."""

    def __init__(self) -> None:
        self.encoded: list[str] = []

    def encode(self, text: str) -> list[int]:
        self.encoded.append(text)
        return [ord(c) % 127 + 1 for c in text]

    def decode(self, ids: list[int]) -> str:
        # Letters and spaces only, so the gibberish a random model writes can never contain a number or a level.
        return "".join("abcdefghijklmnopqrstuvwxyz "[i % 27] for i in ids)


def tiny_runtime(encoder: TinyEncoder) -> Runtime:
    """A random 2-layer GPT with Assignment 2's LoRA layers, context 1024 (the tiny preset has only 64)."""
    torch = pytest.importorskip("torch")
    pytest.importorskip("tiktoken")
    assistant._ensure_llm_on_path()
    from src.fraudlens_llm.model import XL, add_lora
    from vendor.rasbt.ch04 import GPTModel

    config = dict(XL, vocab_size=128, context_length=1024, emb_dim=32, n_heads=4, n_layers=2)
    torch.manual_seed(7)
    model = GPTModel(config)
    model.out_head.weight = model.tok_emb.weight
    add_lora(model, 2, 4)
    return Runtime(model=model.eval(), encoder=encoder, device=torch.device("cpu"), context_length=1024,
                   description="cpu (tiny test model)")


def test_the_real_generate_runs_on_a_tiny_model_and_sees_the_trained_prompt():
    encoder = TinyEncoder()
    runtime = tiny_runtime(encoder)
    state = SimpleNamespace()
    service = Assistant(state=state, loader=lambda: runtime)
    service.start_loading().join(30)
    assert state.assistant_status == "ready"
    p = prediction()
    out = service.answer(p, "Why was this flagged?")
    # The tiny model writes gibberish with no number, level or factor, so the fact check lets it through.
    assert out["source"] == "assistant" and out["warnings"] == [] and out["answer"].strip()
    prompt = encoder.encoded[0]
    assert prompt.endswith("### Answer:\n")
    assert "### Question:\nWhy was this flagged?" in prompt
    assert "### Context:\n" + build_context(p) in prompt


def test_vendored_assignment_2_model_builder_works_inside_the_backend():
    pytest.importorskip("torch")
    pytest.importorskip("tiktoken")
    assistant._ensure_llm_on_path()
    from src.fraudlens_llm.model import adapter_state, build_model

    model = build_model({"lora_rank": 2, "lora_alpha": 4}, tiny=True)
    assert model.out_head.weight is model.tok_emb.weight and adapter_state(model)


def test_cached_generation_gives_the_same_logits_as_the_full_model():
    torch = pytest.importorskip("torch")
    pytest.importorskip("tiktoken")
    assistant._ensure_llm_on_path()
    from src.fraudlens_llm.evaluate import forward_cached
    from src.fraudlens_llm.model import build_model

    torch.manual_seed(0)
    model = build_model({"lora_rank": 2, "lora_alpha": 4}, tiny=True).eval()
    for p in model.parameters():  # LoRA B starts at zero; make the adapter count
        p.data.normal_(0, 0.2)
    ids = torch.randint(0, 128, (1, 12))
    with torch.inference_mode():
        full = model(ids)
        cache = []
        steps = [forward_cached(model, ids[:, :8], cache)] + [forward_cached(model, ids[:, i:i + 1], cache)
                                                             for i in range(8, 12)]
    assert torch.allclose(torch.cat(steps, dim=1), full, atol=1e-5)


def test_the_adapter_config_and_source_record_are_shipped():
    # Cheap check that runs everywhere: the files the loader expects exist.
    config = assistant.MODEL_DIR_V1 / "model_config.json"
    assert config.exists() and (assistant.MODEL_DIR_V1 / "adapter.pt").exists()
    assert (assistant.LLM_DIR / "library" / "chunks.json").exists()
    assert (assistant.LLM_DIR / "SOURCE.md").exists()


def test_definitions_are_scoped_and_cited_even_with_a_selected_payment(monkeypatch):
    from app.services.assistant import defines_subject

    assert not defines_subject("What is a credit card", "Credit card (CC) fraud is an umbrella term. [1]")
    assert defines_subject("what is phishing?", "Phishing is an attempt to trick targets. [3]")
    assert defines_subject("What are botnets", "Botnets are networks of hijacked computers. [2]")
    assert defines_subject("How should I store passwords?", "Use a password manager. [1]")   # not a "what is"
    service = citing_assistant()
    contexts = []

    def model(runtime, message, context):
        contexts.append(context)
        return "A debit card pays from a linked account. [1]" if "debit" in message else "A credit card is a loan. [1]"

    # The model writes the answer from the glossary entry, even when a payment is selected.
    monkeypatch.setattr(service, "_run_model", model)
    for result, question in [(None, "What’s a credit card?"), (prediction(), "Define debit cards.")]:
        out = service.answer(result, question)
        assert out["source"] == "assistant" and "[1]" in out["answer"]
        assert out["sources"][0]["kind"] == "glossary"
    assert len(contexts) == 2 and all("$80" in context for context in contexts)
    # No fixed reply: an answer that cites nothing is still the model's, with a warning.
    monkeypatch.setattr(service, "_run_model", lambda *args: "A credit card lets you borrow to pay.")
    out = service.answer(None, "What’s a credit card?")
    assert out["source"] == "assistant" and out["answer"] == "A credit card lets you borrow to pay."
    assert out["sources"] == [] and "does not cite" in out["warnings"][0]


def test_missing_banking_citation_uses_library_note(monkeypatch):
    service = citing_assistant()
    monkeypatch.setattr(service, "_run_model", lambda *args: "Contact customer support.")
    out = service.answer(prediction(), "Why is my debit purchase pending?")
    assert out["source"] == "library" and "settles" in out["answer"]
    assert out["sources"][0]["publisher"] == "Consumer Financial Protection Bureau"


def test_inline_analysis_uses_saved_deltas(monkeypatch):
    service = ready_assistant()
    monkeypatch.setattr(service, "_run_model", lambda *args: "It was flagged for review.")
    out = service.answer(prediction(), "Why does it have this risk level?")
    assert "Amount raised the score by 62.0 percentage points" in out["answer"]
    assert "Hour of day lowered the score by 10.0 percentage points" in out["answer"]
    assert "no recorded" in service.answer(prediction(factors=[]), "Why does it have this risk level?")["answer"]
