# Prepared dataset attribution

Banking Finance QA: Rakesh Madasani, https://huggingface.co/datasets/RakeshMadasani/banking-finance-qa-dataset , revision 65003462826e25f00c13d3ab8fbb666a51b0c51e; publisher declares Apache-2.0.

Retail banking: Bitext, https://huggingface.co/datasets/bitext/Bitext-retail-banking-llm-chatbot-training-dataset , revision 3e3621092fc6baaf7f53ceb6f091c60ae99acb67; publisher declares CDLA-Sharing-1.0. Copies of the agreements are in licenses/.

FraudLens analyst examples in prepared_fraudlens/: written by the project team's generator from synthetic risk results; they are not taken from either dataset above.

Changes: whitespace normalization, exact question deduplication, unresolved placeholder rejection, retail response grouping and capped sampling, deterministic splits. The manifest preserves counts/hashes. Our changes do not imply source authors endorse this project or that answers are verified. Maintain applicable data-sharing conditions when redistributing this prepared corpus.

## Added for v2 (Assignment 3)

Retail banking, more rows (`retail_v2` in prepared_v2/): the same Bitext dataset and revision as above, CDLA-Sharing-1.0; only answer groups Assignment 2 did not use.

Cybersecurity (`cyber` in prepared_v2/): Trendyol, https://huggingface.co/datasets/Trendyol/Trendyol-Cybersecurity-Instruction-Tuning-Dataset , revision 357544e7576607d88eaeac9b0adb07e9fd8bb2bb; publisher declares Apache-2.0 (copy in licenses/Apache-2.0.txt). 4,000 rows sampled; system prompts dropped.

Threat intelligence (`infosec` in prepared_v2/): pAILabs, https://huggingface.co/datasets/pAILabs/infosec-security-qa , revision 4bc7b747e404b0194f142fddfc9559cdfdc53467; publisher declares Apache-2.0 (copy in licenses/Apache-2.0.txt). 3,750 rows sampled.

Finance (`finance` in prepared_v2/): gbharti, https://huggingface.co/datasets/gbharti/finance-alpaca , revision c88d3d5e7e2c7cab9f11a56f27bd5ba3ed68f075. The dataset card declares MIT, but its rows come from Stack Exchange answers (FiQA; CC BY-SA 4.0) and Stanford Alpaca (CC BY-NC 4.0), so we treat it as non-commercial use with attribution to those sources. Only finance questions kept; 5,000 rows sampled.

Source library (library/chunks.json, and the passages quoted in the `sourced` rows of prepared_v2/). Each passage keeps its document's title and link, and the chat shows them whenever a passage is cited.
- NIST publications and the FBI Internet Crime Report: works of the US federal government, not subject to copyright in the United States.
- OWASP Top 10 2025 and OWASP Cheat Sheet Series: © OWASP Foundation, CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Passages are reformatted from Markdown to plain text; this extract is shared under the same licence.
- UK National Cyber Security Centre guidance: Crown copyright, used under the Open Government Licence v3.0 (https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
- MITRE ATT&CK technique descriptions: © The MITRE Corporation. This work is reproduced and distributed with the permission of The MITRE Corporation (ATT&CK terms of use, https://attack.mitre.org/resources/legal-and-branding/terms-of-use/).
- arXiv papers: 13 papers, each kept only because arXiv lists it under CC BY 4.0 or CC0 (checked by build_library.py); the licence of each is recorded in library/chunks.json. Text is extracted from the PDF with reference lists removed.

Our changes do not imply that any publisher endorses this project or checked our answers.
