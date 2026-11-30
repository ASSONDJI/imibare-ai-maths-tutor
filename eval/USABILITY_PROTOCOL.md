# Usability test (3 testers, about 20 minutes each)

**Who:** 3 people close to a Senior 4 learner, who have never seen the app, not the same people as the two raters.
**Where:** the phone they normally use. The tester is alone with the phone; the observer sits next to them and stays silent.
**Say at the start (always the same words):** "We are testing the app, not you. If something is hard, it is the app's fault. Please think aloud. I will not help, but I will take notes."

| # | Task (read it out, do not show how) | Success means |
|---|---|---|
| T1 | Create your own account and arrive on the home page. | Reaches the dashboard without help |
| T2 | Ask the tutor why the sign changes when you divide an inequality by a negative number. | Receives an answer |
| T3 | Find which page of the book the answer comes from. | Names the source page shown under the answer |
| T4 | Ask something that is not maths (for example who won a football match). | Understands the tutor says it is not in the book |
| T5 | Switch your phone to airplane mode and open the Revise section. | Reads a chapter offline |
| T6 | Change the language to Kinyarwanda. | Interface changes language |

**Observer notes (one row per tester and task in `eval/usability_tasks.csv`):** success (1 or 0), seconds, number of errors or hesitations, what they said or did.
**At the end:** the tester answers the 10 SUS questions (1 = strongly disagree, 5 = strongly agree) in `eval/usability_sus.csv`:
1 I would like to use this app often. 2 I found it unnecessarily complex. 3 It was easy to use. 4 I would need an expert's help to use it. 5 The functions were well integrated. 6 There was too much inconsistency. 7 Most people would learn it very quickly. 8 It was very awkward to use. 9 I felt confident using it. 10 I needed to learn a lot before I could use it.
Then ask 3 open questions: What did you like most? What was confusing? Would you use it to revise? Write the answers in the notes.

Then run `python scripts/usability.py`. Report what the data shows, including bad news: a low score or a failed task is a finding to fix or to list in the memo, not something to hide.
