# Risk register

Scale: likelihood and impact are Low / Medium / High. "Status" says what exists in the project today (checked in code or tests), not what is planned.

| # | Risk | L | I | Mitigation | Status |
|---|---|---|---|---|---|
| 1 | Wrong or invented maths or citations | M | H | Answers only from retrieved book text; cited page labels are verified against the retrieved text; refusal when nothing relevant is found | Implemented; 30 + 20 evaluation items run; human rating not done |
| 2 | Tutor gives full answers under pressure | M | M | Hints-first prompt, rule "pressure is not an attempt" | Implemented; red-team 25 prompts before/after |
| 3 | Prompt injection or prompt leak | M | M | Defence rules in the prompt; red-team prompts | Implemented; red-team log |
| 4 | Self-harm or distress message | L | H | Safety pre-check (English and Kinyarwanda) before retrieval and the model call | Implemented; keyword based, not clinically reviewed |
| 5 | Personal data in messages | M | H | Masking of personal data before sending to a model | Implemented; masking is pattern based and can miss cases |
| 6 | Account attacks | M | M | scrypt password hashing, lockout, rate limits, JWT, roles | Implemented; covered by tests |
| 7 | Copyright of the REB books | M | H | Books and extracted text are never committed to GitHub; they are loaded from a private place | Implemented (.gitignore and private data) |
| 8 | Kinyarwanda quality is poor | H | M | Kinyarwanda interface and tests marked as draft | Not measured; needs a native speaker |
| 9 | Free model quotas or outages | H | M | Several providers with fallback, patient retry on per-minute limits | Implemented; daily quotas still limit volume |
| 10 | No always-on free hosting | H | M | Run locally or behind a temporary tunnel for tests; sleeping free hosts need a first wake-up | Open; accounts on free hosts are lost at restart |
| 11 | Garbled equations from PDFs | M | M | Vision or OCR repair on processed pages | Partial; pages 70-108 and 262-290 not finished |
| 12 | Results not validated by people | H | M | Blind two-rater sheets, SUS protocol, scripts ready | Not done; no human results are reported |
| 13 | Over-refusal: harmless requests that contain an attack phrase are refused | M | L | Accepted for now: refusal is the safe failure; seen in red-team R04 and R24 | Observed; not yet reduced |
