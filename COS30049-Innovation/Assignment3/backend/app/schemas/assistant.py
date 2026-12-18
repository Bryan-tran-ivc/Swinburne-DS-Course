"""Request and response models of the assistant endpoints (chat and status)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class ChatRequest(BaseModel):
    """One question for the assistant, optionally about one saved result."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "prediction_id": 17, "message": "Why was this flagged?"}})

    prediction_id: int | None = Field(
        default=None, ge=1, le=2**63 - 1,
        description="Id of a saved result to talk about. With null the question is a general one; a model "
                    "trained on the source library then answers from library passages and cites them.")
    # Whitespace is trimmed first, so a message of only spaces is rejected as too short.
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)] = Field(
        description="The question, 1 to 500 characters. Each question is answered on its own: the assistant "
                    "keeps no memory of earlier messages.")


class Source(BaseModel):
    """One library document an answer cites as [n]."""

    n: int = Field(description="The number the answer uses for this source, as in [1].")
    title: str
    publisher: str
    year: int | None = None
    url: str
    section: str | None = Field(default=None, description="Heading of the cited passage, when it has one.")
    jurisdiction: str | None = None
    kind: str | None = None
    attribution: str | None = None
    licence: str | None = None
    rights_url: str | None = None


class ChatResponse(BaseModel):
    """The assistant's answer."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "answer": "Credential stuffing is the automated injection of stolen username and password pairs in "
                  "order to fraudulently gain access to user accounts. [1]",
        "source": "assistant", "warnings": [],
        "sources": [{"n": 1, "title": "OWASP Credential Stuffing Prevention Cheat Sheet", "publisher": "OWASP",
                     "year": 2024, "url": "https://cheatsheetseries.owasp.org/cheatsheets/"
                                          "Credential_Stuffing_Prevention_Cheat_Sheet.html",
                     "section": "Introduction"}]}})

    answer: str
    source: Literal["assistant", "library"] = Field(
        description="Assistant reply or a directly displayed source-library note.")
    warnings: list[str] = Field(description="What the fact check found wrong in the answer, or that it could not be "
                                            "checked. Empty when there is nothing to warn about.")
    sources: list[Source] = Field(default_factory=list,
                                  description="The library documents the answer cites, by their [n]. The model only "
                                              "writes the numbers; titles and links come from the library.")


class AssistantStatus(BaseModel):
    """State of the optional language model."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "status": "off", "detail": "The language model is switched off, so the chat cannot answer.",
        "model": None}})

    status: Literal["off", "loading", "ready", "failed"]
    detail: str = Field(description="One sentence in plain English for the analyst.")
    model: str | None = Field(description="Name of the language model; null while the assistant is off.")
