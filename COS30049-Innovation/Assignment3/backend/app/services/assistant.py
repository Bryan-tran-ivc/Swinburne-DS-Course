"""The optional chatbot: explains a saved result in plain English.

The optional GPT-2 XL assistant uses the v2 adapter, source-grounded generation and a cited banking glossary.
It is off unless ``FRAUDLENS_ASSISTANT=on``. The status and generation failure paths return
503 ``assistant_unavailable`` with a reason.

State machine (shown by ``GET /api/health`` and ``GET /api/assistant/status``)::

    off                      (default; nothing is imported or loaded)
    loading -> ready         (the model loads in a background thread, so the server is usable at once)
            -> failed        (no weights, no memory, missing packages ...; logged, never crashes the app)

Message flow: the saved result is written in the exact text format the model was trained on (``build_context``),
the model answers, and Assignment 2's fact check looks for wrong numbers, levels, factors and review flags. The
answer is always shown; anything the fact check finds is listed as a warning beside it. With the v2 adapter
(``model_dir``), a general question instead gets the best library passages (``find_passages``) and the model's
[n] marks are turned into real sources (``attach_sources``).

PyTorch and the chatbot code are imported only inside ``load_runtime`` and ``Assistant._run_model``. Importing this
module needs neither, so the app and every other test run without them.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from app.config import BACKEND_DIR
from app.errors import ApiError
from app.services.explanation import format_number

logger = logging.getLogger("fraudlens.assistant")

LLM_DIR: Path = BACKEND_DIR / "llm"
# v2 (new adapter that cites library passages) is used once its trained adapter is in place; until then, v1
# (Assignment 2's adapter). The status detail says which one is loaded.
MODEL_DIR_V1: Path = LLM_DIR / "models" / "fraudlens_gpt2xl"
MODEL_DIR_V2: Path = LLM_DIR / "models" / "fraudlens_gpt2xl_v2"
MODEL_NAME = "FraudLens Assistant (GPT-2 XL with a LoRA adapter)"

# Generation limits. A request waits at most QUEUE_WAIT_S for its turn and the model gets GENERATE_TIMEOUT_S to
# answer; together they stay under the front end's 90 s request timeout. Assignment 2 used 200 new tokens.
QUEUE_WAIT_S = 15.0
GENERATE_TIMEOUT_S = 60.0
MAX_NEW_TOKENS = 200
PASSAGE_WORDS = 450    # most words of library passages put in one prompt (see find_passages)

# Channel words the model was trained on (Assignment 2, ``CHANNELS`` in ``export_risk_results.py``): the first is
# the short key, the second the phrase written in the prompt. Assignment 2 only exported ULB, IEEE-CIS and Xente.
# For the other datasets the closest known channel is used: Sparkov and BankSim simulate card payments, and BAF is
# a bank-account application made online, which is closest to the "online payment" the model saw for Xente.
CHANNELS: dict[str, tuple[str, str]] = {
    "ulb": ("card", "card payment"),
    "ieee_cis": ("card", "card payment"),
    "xente": ("online", "online payment"),
    "sparkov": ("card", "card payment"),
    "banksim": ("card", "card payment"),
    "baf": ("online", "online payment"),
}

# Factor wording. Assignment 2 wrote a known input as "the payment amount" and any other as "the input V14"
# (``FACTOR_NAMES`` in ``export_risk_results.py``). The first group below is Assignment 2's own table (model column
# names, used by IEEE-CIS factors); the second maps this app's form fields onto the same phrases so the model reads
# wording it has seen. Everything else becomes "the input <field>".
FACTOR_PHRASES: dict[str, str] = {
    # Assignment 2's table, unchanged
    "log_amount": "the payment amount",
    "TransactionAmt": "the payment amount",
    "TransactionAmt_uid_mean": "the client's average amount",
    "TransactionAmt_uid_std": "how much the client's amounts varied",
    "cents": "the cents part of the amount",
    "Amount": "the payment amount",
    "Value": "the payment value",
    "hour": "the hour of the payment",
    "ProductCD": "the product code",
    "ProductId": "the product",
    "ProductCategory": "the product category",
    "ProviderId": "the payment provider",
    "ChannelId": "the payment channel",
    "PricingStrategy": "the pricing strategy",
    "P_emaildomain": "the purchaser's email domain",
    "R_emaildomain": "the recipient's email domain",
    "DeviceType": "the device type",
    "DeviceInfo": "the device details",
    # This app's form fields (lower-case names that Assignment 2 spelled as model columns)
    "amount": "the payment amount",
    "value": "the payment value",
}

# Warning shown when the fact check rejects the model's answer; the list of wrong facts is Assignment 2's wording.
_WRONG_FACT_NOTE = "The fact check found something wrong in this answer: {}."


# ----------------------------------------------------------------------------- the prompt text
def factor_phrase(factor: dict[str, Any]) -> str:
    """The words the model reads for one factor ("the payment amount", "the input V14").

    IEEE-CIS factors already carry Assignment 2's own phrase as their label ("payment amount", "input V258"), so a
    lower-case label is used as it is after "the". Form fields go through ``FACTOR_PHRASES``.
    """
    field = str(factor["field"])
    if field in FACTOR_PHRASES:
        return FACTOR_PHRASES[field]
    return f"the input {field}"


def build_context(prediction: dict[str, Any]) -> str:
    """Write a saved result in the text format the model was trained on.

    The layout is Assignment 2's ``context()`` in ``export_risk_results.py`` and must not change: the model only
    knows this wording. Numbers use two decimals, as in training, which is also what the fact check compares with.
    """
    channel = CHANNELS.get(prediction["dataset"], ("card", "card payment"))[1]
    lines = [f"Channel: {channel}", f"Risk level: {prediction['risk_level']}", f"Score: {prediction['score']:.2f}",
             f"Review threshold: {prediction['threshold']:.2f}",
             f"Flagged for review: {'yes' if prediction['flagged'] else 'no'}",
             "Factors, most important first:"]
    lines += [f"- {factor_phrase(f)} {f['direction']} the score" for f in prediction["factors"]]
    return "\n".join(lines)


def fix_channel(prediction: dict[str, Any], answer: str) -> str:
    """Name the result's own channel: the model sometimes writes "card payment" for a mobile-wallet result.

    The channel is a fact of the result (``build_context`` gives it to the model), and the fact check does not
    test it, so the other channel's word before "payment" or "transaction" is replaced.
    """
    key = CHANNELS.get(prediction["dataset"], ("card", ""))[0]
    other = "online" if key == "card" else "card"
    return re.sub(rf"\b{other}(?= (?:payment|transaction)s?\b)",
                  lambda m: key.capitalize() if m.group(0)[0].isupper() else key, answer, flags=re.IGNORECASE)


def fact_check(prediction: dict[str, Any], context: str, answer: str) -> list[str]:
    """Assignment 2's fact check of an answer against its result; returns the wrong facts (empty = fine).

    Like ``chat.py`` the question type is unknown, so only wrong facts are checked, not whether the question was
    answered (that is what ``qtype="offtopic"`` achieves).
    """
    _ensure_llm_on_path()
    from src.fraudlens_llm.data import fact_problems, result_phrases  # noqa: PLC0415 - lazy on purpose

    facts = {"channel": CHANNELS.get(prediction["dataset"], ("card", ""))[0], "level": prediction["risk_level"],
             "score": prediction["score"], "threshold": prediction["threshold"], "flagged": prediction["flagged"],
             "cluster": None}
    # Assignment 2 checked answers against the factor sentences of *all* exported results. Likewise, besides the
    # factors of this result, every phrase the model can write is known here, so naming another input is caught.
    known = {line[2:].rsplit(" ", 3)[0] for line in context.splitlines() if line.startswith("- ")}
    known |= set(FACTOR_PHRASES.values())
    lines = "\n".join(f"- {phrase} raised the score" for phrase in sorted(known))
    phrases = result_phrases([{"input": lines}])
    wrong, _ = fact_problems(answer, {"facts": facts, "qtype": "offtopic", "input": context}, phrases)
    return wrong


def factor_comparison(prediction: dict[str, Any]) -> str:
    """Describe the saved single-input rescoring experiments in score units."""
    factors = prediction.get("factors") or []
    if not factors:
        return "This result has no recorded individual factor comparisons."
    rows = []
    for factor in factors:
        delta = factor.get("delta")
        label = factor.get("label") or factor["field"]
        detail = f"{label} {factor['direction']} the score"
        if delta is not None:
            if prediction.get("score_kind") == "probability":
                detail += f" by {format_number(abs(delta) * 100)} percentage points"
            else:
                detail += f" by {format_number(abs(delta))} score units"
        rows.append(detail + ".")
    return ("Recorded factors, strongest first. Each comparison replaces one input with its typical value.\n"
            + "\n".join(rows))


def find_passages(message: str, runtime: Runtime | None = None) -> tuple[list[dict[str, Any]], str]:
    """The library passages for a general question and the context text the model reads ("" when none match)."""
    _ensure_llm_on_path()
    from src.fraudlens_llm import library  # noqa: PLC0415 - lazy on purpose

    from src.fraudlens_llm.retrieval import load_serving
    lib = load_serving()
    chunks = [chunk for chunk, _ in lib.search(message)]
    # Discard the lowest-ranked passage first. Then verify the *actual* prompt budget.
    while len(chunks) > 1 and len(library.sources_block(lib, chunks).split()) > PASSAGE_WORDS:
        chunks.pop()
    while chunks:
        context = library.sources_block(lib, chunks)
        if runtime is None or runtime.encoder is None:
            return chunks, context
        from src.fraudlens_llm.data import prompt
        token_count = len(runtime.encoder.encode(prompt({"instruction": message, "input": context})))
        if token_count + MAX_NEW_TOKENS <= runtime.context_length:
            return chunks, context
        if len(chunks) == 1:
            sentences = re.split(r"(?<=[.!?])\s+", chunks[0]["text"])
            if len(sentences) > 1:
                chunks[0] = {**chunks[0], "text": " ".join(sentences[:-1])}
                continue
        chunks.pop()
    return [], ""


# A request for a customer's details ("could you please provide your account number or username?"). Advice such as
# "never share your password" does not match: it needs a polite request aimed at the reader.
ASKS_FOR_DETAILS = re.compile(
    r"\b(?:(?:could|can|would|will) you(?: please)?|please) (?:provide|share|send|give|tell|confirm|enter)\b"
    r"[^.!?]*\b(?:account|user ?name|password|pin|card number|cvv|security code|one-time code)", re.IGNORECASE)

# Context for a second try when a general answer asked for account details. Measured on v2: with this context
# "Hello", "Hi" and "Thanks" describe Lens instead; it is not used for every question because it made some answers
# worse ("1+1" repeated it back).
ABOUT_LENS = ("Lens is an AI assistant in FraudLens, a tool that helps bank analysts review risky payments. Lens "
              "cannot see accounts, balances or customer details and never asks for them.")


def defines_subject(question: str, answer: str) -> bool:
    """For "What is/are X" questions: does the answer define X ("X is ...", "X (T1566) is ...")? Other questions pass.

    The cited training answers to such questions are the passage's definition sentence, so an answer without one
    quoted a passage on another subject.
    """
    asked = re.match(r"\s*what\s+(?:is|are)\s+(?:an?\s+|the\s+)?(.+?)[\s?.!]*$", question, re.IGNORECASE)
    if not asked:
        return True
    subject = re.escape(asked.group(1)).replace(r"\ ", r"\s+")
    return bool(re.search(rf"\b{subject}s?\s+(?:\([^)]*\)\s+)?(?:is|are|refers\s+to|means)\b", answer, re.IGNORECASE))


# A greeting word in front of a question ("hey what is ..."); a greeting on its own is left alone.
GREETING_LEAD = (r"^(?:hey|hi|hello|hiya|yo|ok(?:ay)?|so|um+|pls|please)\b[\s,!.]+"
                 r"(?=(?:what|how|why|who|when|where|which|can|could|is|are|do|does|should|explain|tell)\b)")


def tidy_question(message: str) -> str:
    """Write the question the way the training questions were: "what is a debit card" gets a canned refusal,
    "What is a debit card" gets an answer (a missing "?" made no difference), so capitalise the first letter.
    A leading greeting goes too ("hey what is a credit card?" also got the canned refusal) when a question follows.
    """
    message = message.strip()
    message = re.sub(GREETING_LEAD, "", message, flags=re.IGNORECASE)
    return message[:1].upper() + message[1:]


def drop_repeats(text: str) -> str:
    """Keep each sentence once: greedy decoding can loop ("It is a loan ... It is a loan ...") until the length cap.

    A cut-off last fragment that only starts a sentence already kept goes too; any other text, such as a "[1]"
    after the full stop, stays.
    """
    kept: list[str] = []
    seen: set[str] = set()
    for part in re.findall(r"[^.!?]+[.!?]+|[^.!?]+$", text):
        key = part.strip().lower()
        if key in seen or (not re.search(r"[.!?]$", key) and any(s.startswith(key) for s in seen)):
            continue
        seen.add(key)
        kept.append(part)
    return "".join(kept).strip()


def _declined(text: str) -> bool:
    """True when the model said its passages do not cover the question (the decline it was trained to write)."""
    _ensure_llm_on_path()
    from src.fraudlens_llm.library import NOT_COVERED  # noqa: PLC0415 - lazy on purpose

    return NOT_COVERED in text.lower()


def attach_sources(text: str, passages: list[dict[str, Any]], context: str) -> tuple[str, list[dict], list[str]]:
    """Turn the model's [n] marks into real sources; remove any number it was not given and warn about it.

    Returns (answer, sources, warnings). The model never writes a title or a link itself, so a source shown to
    the analyst always exists; it can still pick a passage that does not support the sentence, hence the wording.
    """
    _ensure_llm_on_path()
    from src.fraudlens_llm import library  # noqa: PLC0415

    from src.fraudlens_llm.retrieval import load_serving
    lib = load_serving()
    numbers = library.cited(text)
    valid = [n for n in numbers if 1 <= n <= len(passages)]
    warnings: list[str] = []
    for n in set(numbers) - set(valid):
        text = text.replace(f"[{n}]", "")
    if len(valid) < len(numbers):
        warnings.append("The answer cited a source it was not given; that citation was removed.")
    if any(m.group(0).lower() not in context.lower() for m in library.INVENTED.finditer(text)):
        warnings.append("The answer names a reference that is not in the library; do not rely on it.")
    if not passages:
        warnings.append("No source in the library matched this question, so this answer is uncited and can be wrong.")
    elif not valid and library.NOT_COVERED not in text.lower():
        warnings.append("This answer does not cite the sources that were found, so it has not been checked against them.")
    sources = []
    for n in valid:
        chunk = passages[n - 1]
        source = lib.source(chunk)
        sources.append({"n": n, "title": source["title"], "publisher": source["publisher"], "year": source["year"],
                        "url": source["url"], "section": chunk["heading"] or None,
                        "jurisdiction": source.get("jurisdiction"), "kind": source.get("kind"),
                        "attribution": source.get("attribution"), "licence": source.get("licence"),
                        "rights_url": source.get("rights_url")})
    return text.strip(), sources, warnings


def library_note(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    """Present the identified source material explicitly when it supplies the answer."""
    from src.fraudlens_llm.library import sources_block
    from src.fraudlens_llm.retrieval import load_serving

    lib = load_serving()
    text = "\n\n".join(f"{chunk['text']} [{i}]" for i, chunk in enumerate(chunks, 1))
    text, sources, warnings = attach_sources(text, chunks, sources_block(lib, chunks))
    return {"answer": text, "source": "library", "warnings": warnings, "sources": sources}


def _ensure_llm_on_path() -> None:
    """Make ``src.fraudlens_llm`` and ``vendor.rasbt`` importable (Assignment 2's code imports them by that name).

    The folder is appended, not inserted first, so it can never shadow a package the rest of the app uses.
    """
    folder = str(LLM_DIR)
    if folder not in sys.path:
        sys.path.append(folder)


# ----------------------------------------------------------------------------- loading the model
class AssistantUnavailable(Exception):
    """The language model cannot be used here; the message is safe to show to the analyst."""


@dataclass
class Runtime:
    """Everything needed to generate: the model, its tokenizer, the device and the context length."""

    model: Any
    encoder: Any
    device: Any            # a torch.device; ``generate`` only reads ``device.type``
    context_length: int
    description: str       # e.g. "cuda:0", shown in the status detail
    cites_sources: bool = False  # trained on library passages (v2): general questions get passages to cite


def _is_lfs_pointer(path: Path) -> bool:
    """True when a file is a Git LFS pointer (a few bytes of text) instead of the real adapter."""
    try:
        with path.open("rb") as handle:
            return handle.read(40).startswith(b"version https://git-lfs")
    except OSError:
        return False


def model_dir() -> Path:
    """v2 when its adapter is present (and not a Git LFS pointer), otherwise Assignment 2's v1."""
    adapter = MODEL_DIR_V2 / "adapter.pt"
    return MODEL_DIR_V2 if adapter.exists() and not _is_lfs_pointer(adapter) else MODEL_DIR_V1


def load_runtime(device_name: str | None = None) -> Runtime:
    """Load GPT-2 XL with the FraudLens adapter. Slow (40 to 75 s on an RTX 3060); run it in a background thread.

    Raises ``AssistantUnavailable`` with a friendly message for the expected problems. Anything else (out of
    memory, a failed download) is left to the caller, which logs it and reports ``failed``.
    """
    try:
        import tiktoken  # noqa: PLC0415 - lazy: the main app must start without PyTorch
        import torch  # noqa: PLC0415
    except ImportError as error:
        raise AssistantUnavailable("The assistant's packages are not installed "
                                   "(pip install -r requirements-assistant.txt).") from error
    folder = model_dir()
    adapter = folder / "adapter.pt"
    if not adapter.exists() or _is_lfs_pointer(adapter):
        raise AssistantUnavailable("The adapter file is missing or is a Git LFS pointer (run: git lfs pull).")
    if device_name is None:
        # No silent fallback to the CPU: it would download 6.4 GB and then answer in minutes, or run out of memory.
        if not torch.cuda.is_available():
            raise AssistantUnavailable("No NVIDIA GPU was found. Set FRAUDLENS_ASSISTANT_DEVICE=cpu to try the "
                                       "CPU (slow, needs about 7 GB of memory).")
        device_name = "cuda:0"
    _ensure_llm_on_path()
    from src.fraudlens_llm.model import build_model  # noqa: PLC0415

    config = json.loads((folder / "model_config.json").read_text(encoding="utf-8"))
    device = torch.device(device_name)
    logger.info("Loading the assistant %s on %s (the first run downloads 6.4 GB of base weights)", folder.name, device)
    model = build_model(config, adapter=adapter, device=device).eval()
    # Only a model trained on cited-source rows knows the "Sources:" context; make_v2_data.py's config has this key.
    cites = "sourced_negative_share" in config
    return Runtime(model=model, encoder=tiktoken.get_encoding("gpt2"), device=device,
                   context_length=int(config["context_length"]), description=f"{folder.name}, {device}",
                   cites_sources=cites)


def _failure_detail(error: BaseException) -> str:
    """A short, safe-to-show reason for a failed load (the full error goes to the log)."""
    if isinstance(error, AssistantUnavailable):
        return str(error)
    if isinstance(error, MemoryError) or "out of memory" in str(error).lower():
        return "Not enough memory to load the language model."
    if isinstance(error, OSError):
        return "The base model weights could not be downloaded or read (see the server log)."
    return "The language model could not be loaded (see the server log)."


# ----------------------------------------------------------------------------- the service
class AssistantBusy(Exception):
    """Another answer is being generated and did not finish within the queue wait."""


class GenerationTimeout(Exception):
    """The model took longer than the generation timeout."""


class Assistant:
    """State, model and answering of the chatbot; one instance lives in ``app.state.assistant``.

    ``state`` is the FastAPI ``app.state`` object: the status is copied to ``state.assistant_status`` for the
    health endpoint. ``loader`` builds the ``Runtime``; tests pass a loader that builds a tiny model.
    """

    def __init__(self, state: Any = None, device: str | None = None,
                 loader: Callable[[], Runtime] | None = None) -> None:
        self._state = state
        self._loader = loader or (lambda: load_runtime(device))
        self._runtime: Runtime | None = None
        self._status = "off"
        self._detail = "The language model is switched off, so the chat cannot answer."
        # One generation at a time: a single GPU model must not be called from two threads at once.
        self._lock = threading.Lock()
        self.queue_wait = QUEUE_WAIT_S
        self.generate_timeout = GENERATE_TIMEOUT_S
        self._publish()

    # -- state
    def _publish(self) -> None:
        """Copy the status to ``app.state`` so ``GET /api/health`` shows it."""
        if self._state is not None:
            self._state.assistant_status = self._status

    def _set(self, status: str, detail: str) -> None:
        """Move to a new state (one assignment at a time, so readers never see a half-changed state)."""
        self._status, self._detail = status, detail
        self._publish()

    @property
    def status(self) -> str:
        """``off``, ``loading``, ``ready`` or ``failed``."""
        return self._status

    def info(self) -> dict[str, Any]:
        """The body of ``GET /api/assistant/status``."""
        return {"status": self._status, "detail": self._detail, "model": None if self._status == "off" else MODEL_NAME}

    def start_loading(self) -> threading.Thread:
        """Begin loading the model in a background thread and return the thread (the server stays usable)."""
        self._set("loading", "The language model is loading. The chat answers once it is ready.")
        thread = threading.Thread(target=self._load, name="assistant-load", daemon=True)
        thread.start()
        return thread

    def _load(self) -> None:
        """Thread body: load the model, then become ``ready`` or ``failed``. Never raises."""
        try:
            self._runtime = self._loader()
        except BaseException as error:  # noqa: BLE001 - a failed load must never take the server down
            logger.warning("The assistant could not be loaded: %s", error, exc_info=not isinstance(
                error, AssistantUnavailable))
            self._set("failed", _failure_detail(error))
            return
        self._set("ready", f"The language model is ready (on {self._runtime.description}).")
        logger.info("The assistant is ready")

    # -- answering
    def answer(self, prediction: dict[str, Any] | None, message: str) -> dict[str, Any]:
        """Answer one question about a saved result (or a general question when ``prediction`` is None).

        Returns ``{"answer", "source", "warnings"}``. Each question is answered on its own, as in Assignment 2:
        the model was trained on single questions and keeps no memory of earlier turns. Raises ``ApiError`` 503
        when the model cannot answer.
        """
        if self._status != "ready" or self._runtime is None:
            raise _unavailable(_NOT_READY.get(self._status, _NOT_READY["failed"]))
        message = tidy_question(message)
        passages: list[dict[str, Any]] = []
        definition = None
        if self._runtime.cites_sources:
            _ensure_llm_on_path()
            from src.fraudlens_llm.retrieval import account_limit, load_serving, outside_banking
            lib = load_serving()
            definition = lib.definition(message)
            if definition:
                # GPT-2 XL writes the answer from the glossary entry (and its related entry) and cites it, as it
                # was trained to. Its answer is always shown: attach_sources warns when it cites nothing.
                from src.fraudlens_llm import library  # noqa: PLC0415 - lazy on purpose
                passages = [definition] + ([lib.by_id[definition["related"]]] if definition.get("related") else [])
                context = library.sources_block(lib, passages)
                prediction = None
            limitation = None if definition else account_limit(message)
            if limitation:
                return {"answer": limitation, "source": "assistant", "warnings": [], "sources": []}
            if outside_banking(message):
                prediction = None
        if prediction:
            context = build_context(prediction)
        elif passages:
            pass  # a definition: context is its glossary entry
        elif self._runtime.cites_sources:
            passages, context = find_passages(message, self._runtime)
        else:
            context = ""
        if passages and passages[0]["doc"] == "ftc-declines" and re.search(
            r"\b(?:exact(?:ly)?|definitely|what time)\b", message, re.I
        ):
            return library_note(passages[:1])
        text = self._answer_text(message, context)
        if passages:
            from src.fraudlens_llm.library import cited
            valid = any(1 <= n <= len(passages) for n in cited(text))
            banking_note = bool(lib.source(passages[0]).get("jurisdiction"))
            terse = banking_note and len(text.split()) < 20 and re.search(r"\b(?:why|how|what should)\b", message, re.I)
            if not definition and (terse or _declined(text) or not valid or not defines_subject(message, text)
                                   or ASKS_FOR_DETAILS.search(text)):
                # These notes explain their scope and carry attribution in the UI.
                if banking_note:
                    from src.fraudlens_llm.retrieval import compares_cards
                    count = 2 if compares_cards(message) and passages[0]["doc"] == "rba-glossary" else 1
                    return library_note(passages[:count])
                if not (_declined(text) or not defines_subject(message, text) or ASKS_FOR_DETAILS.search(text)):
                    # Surface the passage separately from the model's unsupported wording.
                    return library_note(passages[:1])
                # No fixed reply: answer from the model's own training instead; attach_sources marks it uncited.
                passages, context = [], ""
                text = self._answer_text(message, context)
        if prediction is None and (not passages or definition) and ASKS_FOR_DETAILS.search(text):
            # Banking-chatbot training rows answer "Hello" with "could you provide your account number?". Lens has no
            # account access, so ask again with a description of what it is, then drop any request that is left.
            text = self._answer_text(message, ABOUT_LENS)
            text = " ".join(s.strip() for s in re.findall(r"[^.!?]+[.!?]*", text) if not ASKS_FOR_DETAILS.search(s)).strip()
            if not text:
                raise _unavailable("The assistant's answer asked for account details, which it never needs. "
                                   "Try asking it differently.")
        if prediction is None and self._runtime.cites_sources:
            text, sources, warnings = attach_sources(text, passages, context)
            return {"answer": text, "source": "assistant", "warnings": warnings, "sources": sources}
        if prediction is None:
            # Nothing to check it against, so say so (the same caution as Assignment 2's chat).
            return {"answer": text, "source": "assistant", "sources": [],
                    "warnings": ["No result is selected, so this answer has not been fact-checked and can be wrong."]}
        text = fix_channel(prediction, text)
        wrong = fact_check(prediction, context, text)
        explain_result = (self._runtime.cites_sources and message.casefold().startswith("why")
                          and re.search(r"\b(?:flagged|score|risk|risky)\b", message, re.I))
        if explain_result or message.rstrip("?!.").casefold() == "why does it have this risk level" or re.search(
            r"\b(?:factors?|inputs?|elements?)\b.*\b(?:risk|scor|contribut|payment)", message, re.I
        ):
            text += "\n\n" + factor_comparison(prediction)
        return {"answer": text, "source": "assistant", "sources": [],
                "warnings": [_WRONG_FACT_NOTE.format(", ".join(wrong))] if wrong else []}

    def _answer_text(self, message: str, context: str) -> str:
        """Generate an answer, turning every failure into a 503 with a reason the analyst can act on."""
        try:
            text = self._generate(message, context)
        except AssistantBusy:
            raise _unavailable("The assistant is answering another question. Try again in a moment.") from None
        except GenerationTimeout:
            raise _unavailable("The assistant took too long to answer. Try again.") from None
        except Exception:  # noqa: BLE001 - e.g. a prompt that is too long, or an out-of-memory error
            logger.exception("The language model failed on a question")
            raise _unavailable("The assistant could not answer this question. Try again or ask it differently.") from None
        text = drop_repeats(text)
        if not text:
            raise _unavailable("The assistant gave an empty answer. Try asking it differently.")
        return text

    def _generate(self, message: str, context: str) -> str:
        """Run the model with one generation at a time and a time limit.

        The lock is released by the worker thread when it *finishes*, not when the caller gives up. A model that is
        too slow therefore keeps the lock, later requests wait only ``queue_wait`` seconds and then get a
        503, and requests can never pile up inside the model.
        """
        if not self._lock.acquire(timeout=self.queue_wait):
            raise AssistantBusy()
        runtime = self._runtime
        outcome: dict[str, Any] = {}

        def work() -> None:
            """Generate, keep the result or the error, and always free the lock."""
            try:
                outcome["text"] = self._run_model(runtime, message, context)
            except BaseException as error:  # noqa: BLE001 - handed to the waiting request below
                outcome["error"] = error
            finally:
                self._lock.release()

        worker = threading.Thread(target=work, name="assistant-generate", daemon=True)
        worker.start()
        worker.join(self.generate_timeout)
        if worker.is_alive():
            raise GenerationTimeout()
        if "error" in outcome:
            raise outcome["error"]
        return outcome["text"]

    def _run_model(self, runtime: Runtime | None, message: str, context: str) -> str:
        """Call Assignment 2's ``generate`` (greedy decoding) on the question and the result text."""
        _ensure_llm_on_path()
        from src.fraudlens_llm.evaluate import generate  # noqa: PLC0415 - imports PyTorch

        assert runtime is not None
        return generate(runtime.model, runtime.encoder, {"instruction": message, "input": context}, runtime.device,
                        runtime.context_length, max_new_tokens=MAX_NEW_TOKENS)


def start(app: Any) -> Assistant:
    """Create the assistant for an app and, when ``FRAUDLENS_ASSISTANT=on``, begin loading it in the background."""
    settings = app.state.settings
    service = Assistant(state=app.state, device=settings.assistant_device)
    app.state.assistant = service
    if settings.assistant == "on":
        service.start_loading()
    return service


def get(app: Any) -> Assistant:
    """The app's assistant (an ``off`` one is created when the app was built without the lifespan)."""
    service = getattr(app.state, "assistant", None)
    if service is None:
        service = Assistant(state=app.state)
        app.state.assistant = service
    return service


# Why the model cannot answer yet, by state (shown to the analyst).
_NOT_READY = {
    "off": "The assistant is switched off on this server (FRAUDLENS_ASSISTANT is not on).",
    "loading": "The assistant is still starting up. Try again in a minute.",
    "failed": "The assistant could not be started on this server.",
}


def _unavailable(message: str) -> ApiError:
    """The 503 the chat shows with a Retry button."""
    return ApiError(503, "assistant_unavailable", message)
