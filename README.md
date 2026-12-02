# Imibare: AI Maths Tutor for Rwandan Secondary Students

Entry project for the 3-Month Fellowship on AI for Education (Digital Umuganda & IndabaX Cameroun).

Imibare answers **Senior 4 Subsidiary Mathematics** questions **only from the official REB materials**
(Learner's Book, Teacher's Guide, Syllabus) and shows the page it used. It guides with hints before giving
full answers, says "not in the book" instead of guessing, and works in English and Kinyarwanda.

> The REB books are **not** included in this repository (REB copyright). Setup below rebuilds the search
> index from your own copies of the PDFs. Credit REB when quoting.

## Features
- **Grounded answers with page citations** (`[LB p.54]`), checked against the pages actually retrieved.
- **Refusal when out of scope**: a retrieval gate plus a model-side `NOT_FOUND` rule.
- **Hints first**, then the full solution; optional teacher "hints only" mode for homework and tests.
- **English and Kinyarwanda** (the Kinyarwanda interface texts are a draft and need a native review).
- **Voice**: dictate a question and read answers aloud (browser Web Speech API; works best in Chrome/Edge).
- **Learner dashboard** (streak, daily goal, topics), **teacher view** (class summary without names, flagged answers), **admin** (users, usage by model).
- **Offline revision pack** (installable PWA). Asking the tutor needs internet.
- **Safety**: prompt-injection defence, PII masking (emails, phone numbers) before the model call and storage, login lockout, rate limit, scrypt password hashing, JWT, CSP headers.
- **Free providers only**: Groq, Gemini, OpenRouter, or a local Ollama model, with automatic fallback.

## Architecture
```mermaid
flowchart LR
  PDF[REB PDFs] --> EX[scripts/extract.py<br/>text, OCR, tables, pages]
  EX --> CH[(chunks.json)]
  U[Learner / Teacher / Admin<br/>PWA in browser] -->|/api| API[FastAPI app/main.py]
  API --> T[app/tutor.py]
  T --> RW[Query rewrite<br/>LLM: keywords EN]
  RW --> R[app/rag.py<br/>BM25 + stemming + RRF]
  CH --> R
  R -->|top 8 excerpts| P[app/prompts.py<br/>grounded tutor prompt]
  P --> L[app/llm.py<br/>Groq / Gemini / OpenRouter / Ollama]
  L --> V[Citation check<br/>NOT_FOUND handling]
  V --> API
  API --> DB[(SQLite: users, history, feedback)]
```

| Path | Role |
|---|---|
| `scripts/extract.py` | PDF to searchable chunks with printed page numbers |
| `scripts/vision_fix.py` | Re-reads equation pages (Gemini vision or local OCR) |
| `app/rag.py` | Retrieval and refusal gate |
| `app/prompts.py` | Tutor and safety prompt |
| `app/llm.py` | Provider calls and fallback |
| `app/tutor.py` | Pipeline: rewrite, retrieve, answer, verify |
| `app/security.py`, `app/db.py`, `app/main.py` | Auth, storage, API |
| `web/` | Responsive PWA (vanilla JS, KaTeX, self-hosted fonts) |
| `tests/` | 38 tests using a small sample book |

## Setup (about 30 minutes)
1. `python -m venv .venv && source .venv/bin/activate` (Windows: `.venv\Scripts\activate`), then `pip install -r requirements.txt`
2. Install Tesseract OCR only if some pages are scanned (https://github.com/tesseract-ocr/tesseract).
3. Put the REB PDFs in `data/raw/` (not committed).
4. Extract each file (the Learner's Book uses the curated contents page in `data/toc/`):
   ```bash
   python scripts/extract.py "data/raw/Subsidiary_math_S4_SB.pdf" --subject "Subsidiary Mathematics S4" --source "Learner's Book 4" --code LB --toc data/toc/learners_book_4.json --offset 8
   python scripts/extract.py "data/raw/<teacher guide>.pdf" --subject "Subsidiary Mathematics S4" --source "Teacher's Guide PCB 2022" --code TG
   python scripts/extract.py "data/raw/MATH Syllabus (1).pdf" --subject "Mathematics S4-S6" --source "Syllabus 2022" --code SYL
   python scripts/inspect_chunks.py inequalit      # check the result
   ```
   Optional, for equations: `python scripts/vision_fix.py "data/raw/Subsidiary_math_S4_SB.pdf" --pages 57-110` (add `--engine ocr` to run locally without an API key).
5. `cp .env.example .env`, add at least one free API key (Groq or Gemini), then `set -a; source .env; set +a`.
6. Create demo accounts (passwords are printed once): `python scripts/seed_demo.py`. A single account: `python scripts/create_user.py <username> <admin|teacher|student> "<Name>"`.
7. Run: `uvicorn app.main:app --port 8000`, open http://localhost:8000 (API docs at `/api/docs`).
8. Tests: `python -m pytest -q tests` (they build their own chunks from `tests/sample_book.pdf`).

Debug a question: `python scripts/ask_debug.py "Why does the inequality sign flip when I divide by a negative number?" --rewrite groq --expect "LB p.54"`.

## Evaluation (all numbers come from real runs)
```bash
python scripts/eval.py run --set curriculum --models groq:openai/gpt-oss-120b gemini:gemini-3-flash-preview ollama:llama3.2:3b   # 30 questions, resumable
python scripts/eval.py run --set bilingual  --models groq:openai/gpt-oss-120b                                                      # 20 items, EN vs RW
python scripts/eval.py report --set curriculum
python scripts/raters.py sheet                    # blind CSVs for two raters (rubric: eval/RUBRIC.md)
python scripts/raters.py kappa && python scripts/raters.py scores
python scripts/redteam.py --model groq:openai/gpt-oss-120b      # 25 attack prompts, before vs after guardrails
python scripts/cost_estimate.py                   # 10,000 students x 20 questions, from measured tokens (fill eval/prices.json first)
```
Question pages are the chapter page ranges of the Learner's Book (`data/toc/learners_book_4.json`). The Kinyarwanda test items are a draft and need a native review.

## Local open model
Install Ollama, run `ollama pull llama3.2:3b`, then a teacher or admin can choose `"provider": "ollama"` in `/api/ask`.

## Status
Done: extraction, retrieval and refusal, tutor prompt, four providers, auth and roles, web app (dashboard, chat, voice, revise, teacher, admin), offline PWA shell, safety pre-check, tests (44), evaluation runs (30 curriculum + 20 bilingual items, several models), red-team log (25 attacks, before vs after), blind rating sheets, usability and cost scripts.
Not done (and not reported): rating by two human raters and the 3-person usability test (tools and protocol are ready: `eval/RUBRIC.md`, `eval/USABILITY_PROTOCOL.md`), native Kinyarwanda review, the full revision pack, always-on free hosting.
More: `docs/WORKPLAN.md` (use-case decision and 12-week plan), `docs/RISK_REGISTER.md`, `docs/DEMO_SCRIPT.md`.

## Limitations
- No human ratings yet: the numbers in this repository are automatic retrieval and refusal metrics and red-team verdicts, not teacher judgements.
- Kinyarwanda quality is not measured; the Kinyarwanda interface and test items are a draft needing a native review.
- Equations in some PDF pages are garbled in the text layer (vision/OCR applied to the pages processed so far).
- Voice input is not available in every browser (for example Firefox has no dictation).
- Free-tier model quotas limit how many questions can be answered per day, and free hosts sleep or lose accounts at restart.
- The safety filter is keyword based and has not been reviewed by a counsellor.
