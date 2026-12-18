# Banking chatbot data coverage

The target is English explanations of banking concepts, card types, fraud awareness and common banking problems. Country-specific rules need clarification and current official sources. No number of datasets establishes complete banking expertise.

| Source | Intended role | Limitation |
|---|---|---|
| FraudLens analyst examples (team generator) | Explaining one risk result: why, score, main factor, threshold, next step, behaviour group, "is this fraud?", off-topic refusal | Synthetic facts with the frozen v4 factor names, not real classifier results; a small set of sentence patterns. Replace with real results when exported. |
| RakeshMadasani/banking-finance-qa-dataset | Banking/finance instruction-answer pairs | About 3,002 published examples; much specialist compliance material; generated answers need fact checking. Publisher declares Apache 2.0. |
| Bitext/Bitext-retail-banking-llm-chatbot-training-dataset | Retail account/card/support questions and answers | About 25,500 published rows, 26 intents; defaults use a capped, cleaned subset. Reject unresolved placeholders and implied bank/account access. CDLA Sharing 1.0 terms apply to data sharing. |
| PolyAI/banking77 | Optional independent question/intent coverage audit | Contains questions and 77 intent labels, **no reference chatbot answers**. It is not automatically used as response-training data. CC BY 4.0 requires attribution. |
| Team-reviewed fraud and card FAQ | Future targeted supplement if coverage audit finds gaps | Add source links, review date, country applicability and reviewed answers; use the local Alpaca file input. Do not present unreviewed generated answers as verified facts. |

The default training pipeline uses the first three sources. Inspect the actual retained counts after cleaning; published dataset size is not the number used in training. Finance Alpaca is broad and includes informal finance answers, so it is not automatically mixed into the default corpus merely to increase the row count.

Before a long run, inspect examples for: card definitions; lost/stolen cards; unrecognized payments; phishing/OTP scams; delayed transfers; account access; fees and country clarification; unsupported refund guarantees; and statements claiming the chatbot can view or change a bank account. A missing topic should be filled with reviewed examples rather than additional duplicates of covered questions.

Keep both source domains represented in validation/test. Exact duplicate removal does not establish semantic independence; record any remaining paraphrase/template overlap. Keep an independent set of new scenario questions for final manual scoring of correctness, usefulness, clarification and unsupported claims. Classification F1 from FraudLens's transaction detectors is not a chatbot quality metric.

Sources:
- https://huggingface.co/datasets/RakeshMadasani/banking-finance-qa-dataset
- https://huggingface.co/datasets/bitext/Bitext-retail-banking-llm-chatbot-training-dataset
- https://huggingface.co/datasets/PolyAI/banking77
- https://cdla.dev/sharing-1-0/
