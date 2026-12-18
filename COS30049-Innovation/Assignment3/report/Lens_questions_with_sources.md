# Questions to ask Lens that return cited sources

Every question below was run through the app's own library search (`find_passages` in
`backend/app/services/assistant.py`). The "Top source" column is the first passage the search returned,
which Lens sees as [1]. Copy a question exactly: changing the wording changes what the search finds.

The search finding the right passage does not guarantee Lens cites it correctly. In testing, v2 cited the
right passage about 81% of the time. If an answer looks wrong, ask it again or try the next question.

## A. Research papers (arXiv): best for showing "Lens cites papers"

| # | Question | Top source |
|---|---|---|
| 1 | What is explainable AI in fraud detection? | Explainable AI in Big Data Fraud Detection |
| 2 | Why is explainability important for fraud detection models? | Explainable AI in Big Data Fraud Detection |
| 3 | How are autoencoders used for credit card fraud detection? | Credit Card Fraud Detection Using Autoencoder Neural Network |
| 4 | What deep learning methods are used for credit card fraud detection? | Deep Learning Methods for Credit Card Fraud Detection |
| 5 | Which machine learning algorithms are used for credit card fraud detection? | Deep Learning Methods for Credit Card Fraud Detection |
| 6 | How do imbalanced datasets affect credit card fraud detection? | Credit Card Fraud Detection Using Autoencoder Neural Network |
| 7 | What is SMOTE? | Deep Learning Methods for Credit Card Fraud Detection |
| 8 | How can homomorphic encryption protect credit card fraud detection? | Privacy-Preserving Credit Card Fraud Detection using Homomorphic Encryption |
| 9 | What are adversarial attacks on fraud detection models? | Foe for Fraud: Transferable Adversarial Attacks in Credit Card Fraud Detection |
| 10 | What is a transferable adversarial attack in credit card fraud detection? | Foe for Fraud: Transferable Adversarial Attacks in Credit Card Fraud Detection |
| 11 | What do victims experience after debit or credit card fraud? | Detection and Impact of Debit/Credit Card Fraud: Victims' Experiences |
| 12 | How do victims discover card fraud? | Detection and Impact of Debit/Credit Card Fraud: Victims' Experiences |
| 13 | What is QR code phishing? | Hooked: A Real-World Study on QR Code Phishing |
| 14 | What persuasion principles do phishing emails use? | A Survey on the Principles of Persuasion as a Social Engineering Strategy in Phishing |
| 15 | What is anti-money laundering network analytics? | Network Analytics for Anti-Money Laundering: A Systematic Literature Review |
| 16 | How can financial institutions collaborate on anti-money laundering? | Towards Collaborative Anti-Money Laundering Among Financial Institutions |
| 17 | How is AI used for fraud detection in decentralized finance? | AI-powered Fraud Detection in Decentralized Finance |
| 18 | How can ransomware encryption be detected? | Cryptographic ransomware encryption detection: Survey |

Questions 6 and 7 tie in well with our own data work (class imbalance, and "why not SMOTE?").

## B. Security standards and guidance (NIST, OWASP, UK NCSC, FBI)

| # | Question | Top source |
|---|---|---|
| 19 | What is credential stuffing? | OWASP Credential Stuffing Prevention Cheat Sheet |
| 20 | How can websites prevent credential stuffing? | OWASP Credential Stuffing Prevention Cheat Sheet |
| 21 | What is password spraying? | OWASP Credential Stuffing Prevention Cheat Sheet |
| 22 | How should passwords be stored? | OWASP Password Storage Cheat Sheet |
| 23 | What is session hijacking? | OWASP Session Management Cheat Sheet |
| 24 | What is SQL injection? | OWASP SQL Injection Prevention Cheat Sheet |
| 25 | What is cross site scripting? | OWASP Cross Site Scripting Prevention Cheat Sheet |
| 26 | What is multi-factor authentication? | UK NCSC: Multi-factor authentication for online services |
| 27 | What is zero trust architecture? | NIST SP 800-207: Zero Trust Architecture |
| 28 | What is a risk assessment? | NIST SP 800-30r1: Guide for Conducting Risk Assessments |
| 29 | How do I spot a phishing email? | UK NCSC: Phishing attacks: defending your organisation |
| 30 | What should I do if my data is in a data breach? | UK NCSC: Data breaches: guidance for individuals and families |
| 31 | How can I shop online safely? | UK NCSC: Shopping online securely |
| 32 | How much money was lost to investment fraud according to the FBI? | FBI Internet Crime Report 2024 |

Questions 22 and 23 match how our own app stores passwords and sessions (only hashes are saved).

## C. A question that should decline (to show Lens is honest)

| # | Question | Expected |
|---|---|---|
| 33 | What is the capital of France? | No passage matches. Lens should say it cannot answer from its sources, or the app marks the answer as uncited. |

## Suggested order for a demo

1. **Q1** (explainable AI paper): shows a research paper cited as a real title and link.
2. **Q8** (homomorphic encryption): a paper on a niche topic, which proves the answer comes from the library, not general knowledge.
3. **Q19** (credential stuffing): a standards body source (OWASP).
4. **Q33** (capital of France): shows Lens declines instead of making something up.

## Questions to avoid

These returned a passage from the wrong document, so the citation would look off:

- "What is MFA fatigue?"
- "What is spearphishing?"
- "What is an adversary-in-the-middle attack?"
- "What is broken access control?"
- "What did the FBI report about business email compromise losses?"
- "What is financial theft in MITRE ATT&CK?"
- "What is keylogging?"
