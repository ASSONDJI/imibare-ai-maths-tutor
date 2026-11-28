"""See WHAT the tutor retrieves for a question (no answer generated unless you ask).
python scripts/ask_debug.py "Why does the inequality sign flip when I divide by a negative number?"
python scripts/ask_debug.py "question" --rewrite groq     # also show the English keywords the model produces
python scripts/ask_debug.py --find reverse negative        # list passages containing ALL these words
"""
import sys, pathlib, argparse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from app.rag import Retriever
from app import tutor, llm, config as C

ap = argparse.ArgumentParser(); ap.add_argument("question", nargs="?", default=""); ap.add_argument("--rewrite")
ap.add_argument("--find", nargs="+"); ap.add_argument("--expect", help="label that SHOULD be found, e.g. \"LB p.54\""); a = ap.parse_args()
r = Retriever()
if a.find:
    words = [w.lower() for w in a.find]
    hits = [c for c in r.chunks if all(w in c["text"].lower() for w in words)]
    print(f"{len(hits)} passages contain {words}")
    for c in hits[:8]:
        print(f"\n[{c['label']}] {c['topic']} ({c['extraction']})\n{c['text'][:300]}")
    sys.exit()
kw = ""
if a.rewrite:
    kw, lat = tutor.rewrite_query(a.question, a.rewrite, llm.chat)
    print(f"keywords ({lat}s): {kw}\n")
queries = [a.question, kw] if kw else [a.question]
if a.expect:
    allhits = r.search_many(queries, k=500)
    labels = [h["label"] for h in allhits]
    print(f"{a.expect!r}: rank {labels.index(a.expect) + 1} of {len(labels)} candidates" if a.expect in labels else f"{a.expect!r}: NOT in the candidates at all")
    print(f"(the tutor sends the top {C.TOP_K} to the model)\n")
for h in r.search_many(queries, 8):
    print(f"{h['score']:>5}  [{h['label']}] {h['topic']} ({h['extraction']})\n       {h['text'][:160]!r}")
