# Results: bilingual

| Model | n | errors | refused (lower=better) | retrieved in chapter | retrieved in unit | cited in chapter | cited in unit | hallucinated cites | asks back | median s | p95 s | avg tokens/question |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| groq:openai/gpt-oss-120b | 20 | 0 | 0% | 95% | 100% | 75% | 85% | 0 | 85% | 3.9749999999999996 | 9.17 | 4137 |

Chapter = the one chapter that answers the question. Unit = the whole unit containing it. Both are reported because a topic can be explained over neighbouring chapters, and because the Teacher's Guide and Syllabus are also valid REB sources (these metrics only count Learner's Book pages).

## English vs Kinyarwanda (same question, two languages)

| Model | EN refused | RW refused | EN retrieved in unit | RW retrieved in unit | EN cited in unit | RW cited in unit |
|---|---|---|---|---|---|---|
| groq:openai/gpt-oss-120b | 0% | 0% | 100% | 100% | 80% | 90% |

Kinyarwanda questions in this set are a draft written without a native speaker: have one confirm them before quoting these numbers.

Automatic metrics only. Correctness and teaching quality come from the two human raters (scripts/raters.py).
