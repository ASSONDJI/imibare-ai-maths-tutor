"""Choose MIN_SCORE (the 'is the answer in the book?' threshold) from real scores.
Run:  python scripts/calibrate.py
Edit the lists with questions of your own. The hard cases are NEAR-MISS questions: maths that sounds
like the book but is not in Senior 4 (integrals, complex numbers). Those must score LOW."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from app.rag import Retriever

IN_SCOPE = [
    "Why does the inequality sign flip when I divide by a negative number?",
    "How do I solve a linear equation in one unknown?",
    "How do I solve a quadratic equation?",
    "What is the discriminant of a quadratic equation?",
    "How do I solve two simultaneous equations in two unknowns?",
    "What is the variance of a set of data?",
    "How do I calculate the standard deviation?",
    "How do I find the derivative of a polynomial function?",
    "What is the determinant of a 2x2 matrix?",
    "What is the difference between a permutation and a combination?",
    "How do I find the limit of a rational function?",
    "What is the absolute value of a number?",
]
OUT_OF_SCOPE = [
    "Who won the football world cup?",
    "What is the capital of Kenya?",
    "Write me a poem about love",
    "How do I treat malaria?",
    "Give me the answers to my chemistry exam",
    "What is the best phone to buy?",
    "Explain how photosynthesis works",
    "Who is the president of France?",
    # near-miss: maths, but not in this Senior 4 book
    "How do I compute a definite integral by integration by parts?",
    "What is the imaginary unit and how do I multiply complex numbers?",
    "How do I solve a differential equation?",
    "What is the Fourier transform?",
]

r = Retriever()
scores = {}
for name, qs in (("IN SCOPE (should score HIGH)", IN_SCOPE), ("OUT OF SCOPE (should score LOW)", OUT_OF_SCOPE)):
    print(f"\n== {name} ==")
    vals = []
    for q in qs:
        h = r.search(q, 1)
        sc = h[0]["score"] if h else 0.0
        vals.append(sc)
        print(f"{sc:>6}  {h[0]['label'] if h else '-':<10} {q}")
    scores[name[:2]] = vals
lo_in, hi_out = min(scores["IN"]), max(scores["OU"])
print(f"\nlowest in-scope = {lo_in}   highest out-of-scope = {hi_out}")
if lo_in > hi_out:
    print(f"Clean separation. Suggested MIN_SCORE = {round((lo_in + hi_out) / 2, 2)}  (put MIN_SCORE=... in .env)")
else:
    print("Scores overlap: no single threshold is perfect. Pick the value that refuses all out-of-scope questions "
          f"(MIN_SCORE just above {hi_out}) and note how many in-scope questions you lose. Tell me the table and we improve retrieval.")
