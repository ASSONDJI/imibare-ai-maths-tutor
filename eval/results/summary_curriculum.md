# Results: curriculum

| Model | n | errors | refused (lower=better) | retrieved in chapter | retrieved in unit | cited in chapter | cited in unit | hallucinated cites | asks back | median s | p95 s | avg tokens/question |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemini:gemini-3-flash-preview | 12 | 1 | 0% | 100% | 100% | 92% | 92% | 0 | 100% | 9.76 | 29.77 | 3796 |
| groq:llama-3.3-70b-versatile | 0 | 4 | - | - | - | - | - | 0 | 0% | - | - | - |
| groq:openai/gpt-oss-120b | 30 | 0 | 3% | 90% | 93% | 83% | 87% | 0 | 83% | 4.23 | 9.24 | 4158 |
| groq:openai/gpt-oss-20b | 30 | 0 | 0% | 97% | 100% | 60% | 63% | 0 | 60% | 3.34 | 4.41 | 4434 |
| groq:qwen/qwen3.8-27b | 30 | 0 | 0% | 90% | 97% | 63% | 70% | 0 | 100% | 3.425 | 6.59 | 3935 |
| ollama:llama3.2:3b | 5 | 25 | 0% | 100% | 100% | 20% | 20% | 0 | 60% | 172.76 | 196.8 | 3732 |

Chapter = the one chapter that answers the question. Unit = the whole unit containing it. Both are reported because a topic can be explained over neighbouring chapters, and because the Teacher's Guide and Syllabus are also valid REB sources (these metrics only count Learner's Book pages).

Automatic metrics only. Correctness and teaching quality come from the two human raters (scripts/raters.py).
