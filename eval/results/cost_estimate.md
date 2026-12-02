# Cost and latency estimate

Scenario: **10,000 students x 20 questions = 200,000 questions**.

Measured (from eval/results/curriculum.jsonl, real calls): tokens per question and latency. Each question costs TWO model calls: the query rewrite and the answer; both are counted.

Assumptions (not measured, change them with the options): spread over 60 school days, 3 active hours per day, busiest hour = 3x the average hour.

Load: average 1,111 questions per active hour, busiest hour about 3,333 questions (about 0.9 questions per second, each with 2 model calls).

| Model | answered n | measured in+out tokens / question | median s | p95 s | total tokens | cost (USD) | cost per student (USD) |
|---|---|---|---|---|---|---|---|
| gemini:gemini-3-flash-preview | 12 | 3,596 + 200 | 9.8 | 29.8 | 759 M | fill eval/prices.json | - |
| groq:openai/gpt-oss-120b | 29 | 3,576 + 582 | 4.2 | 9.2 | 832 M | fill eval/prices.json | - |
| groq:openai/gpt-oss-20b | 30 | 3,703 + 731 | 3.3 | 4.4 | 887 M | fill eval/prices.json | - |
| groq:qwen/qwen3.8-27b | 30 | 3,770 + 164 | 3.4 | 6.6 | 787 M | fill eval/prices.json | - |
| ollama:llama3.2:3b | 5 | 3,683 + 49 | 172.8 | 196.8 | 746 M | 0 | 0.000 |

## Reading it
- Free tiers do not cover this scale: they cap requests per day and per minute. They are fine for the pilot (tens of learners), not for 10,000.
- Latency is measured per question on this network. A school on a slow connection adds its own delay; the offline revision pack covers the case with no connection.
- A local open model (Ollama) has no per-token price but needs a machine: put its monthly cost in eval/prices.json (hardware_usd_per_month) and compare its quality in the human ratings.
- Cheaper levers to mention in the memo: cache identical questions, shorten the retrieved context (fewer than 8 excerpts), skip the rewrite call when the question is already in textbook vocabulary, and route simple questions to a smaller model.

Prices checked on: NOT FILLED.
