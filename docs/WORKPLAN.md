# Use-case decision and workplan (draft proposal)

## Use-case decision
**Primary use case: homework and revision guidance for Senior 4 students, in English first.** The tutor gives hints, asks a check question and cites the textbook page.
**Second use case (kept, lower priority): teacher preparation in hints-only mode.**

Why this choice:
- It matches the evidence the project can really produce: answers grounded in REB books, with page citations that can be checked.
- It limits harm: the tutor refuses when the books do not contain the answer and does not hand out full solutions under pressure.
- It works on a phone with a small installable web app, which fits how learners actually connect.

Not chosen for now: fully autonomous marking of exams (needs far stronger accuracy evidence) and a Kinyarwanda-first tutor (the Kinyarwanda quality has not been rated by a native speaker).

## Workplan, 12 weeks
| Weeks | Work | Output |
|---|---|---|
| 1-2 | Build the real revision pack from the Learner's Book; finish equation pages (70-108, 262-290) with OCR or vision; fix the known retrieval miss (C14) | Reviewed content pack, re-run retrieval metrics |
| 3-4 | Human evaluation: two independent raters score the 45 blind items; a native Kinyarwanda speaker reviews the RW items | Agreement (kappa) and mean scores, Kinyarwanda review notes |
| 5-6 | Usability test with at least 3 learners, then a small pilot with 1-2 teachers | SUS scores, task completion, issue list |
| 7-8 | Hosting that does not sleep, backups for accounts, low-bandwidth checks | Stable public deployment |
| 9-10 | Second red-team round, update the risk register, review the safety filter with a counsellor or teacher | Red-team log v2, updated risks |
| 11 | Cost and latency at pilot load, choose model and fallback | Cost note with measured values |
| 12 | Handover: documentation, recommendation memo, demo | Final package |

Dependencies: access to 2 raters, 1 native Kinyarwanda speaker, at least 3 learners; a free or low-cost host. Checkpoints: end of week 4 (are scores good enough to continue?) and end of week 6 (does the pilot work?).
