"""Retrieval over the extracted chunks: BM25 with word stemming, plus rank fusion over several queries."""
import json, re, collections
from rank_bm25 import BM25Okapi
import snowballstemmer
from .config import PROCESSED, MIN_SCORE, TOP_K

_stem = snowballstemmer.stemmer("english")
STOP = set("the a an of to in is are and or for on with what how why does do can i you it this that be as at by from who when which".split())


def tok(s):
    """lower-case words, stop words removed, reduced to their stem (reversed / reversal -> revers, divided / divide -> divid)."""
    return _stem.stemWords([w for w in re.findall(r"[a-z0-9À-ɏ]+", s.lower()) if w not in STOP])


class Retriever:
    def __init__(self, chunks=None):
        self.chunks = chunks if chunks is not None else json.loads(PROCESSED.read_text())
        self.bm25 = BM25Okapi([tok(c["text"] + " " + c["topic"]) for c in self.chunks])

    def _scored(self, query):
        q = tok(query)
        if not q:
            return None, 1.0
        scores = self.bm25.get_scores(q)
        ceiling = sum(self.bm25.idf.get(w, 0.0) for w in set(q)) * 2.2 or 1.0  # best score a chunk could reach
        return scores, ceiling

    def search(self, query, k=TOP_K):
        return self.search_many([query], k)

    def search_many(self, queries, k=TOP_K, depth=30):
        """Reciprocal-rank fusion: a passage that ranks well for the student's own words OR for the model's
        textbook keywords is kept. Returned score = best normalised BM25 score over the queries."""
        fused, best = collections.defaultdict(float), {}
        for query in queries:
            scores, ceiling = self._scored(query)
            if scores is None:
                continue
            order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:depth]
            for rank, i in enumerate(order):
                if scores[i] <= 0:
                    break
                fused[i] += 1.0 / (60 + rank)
                best[i] = max(best.get(i, 0.0), scores[i] / ceiling)
        top = sorted(fused, key=fused.get, reverse=True)[:k]
        return [{**self.chunks[i], "score": round(float(best[i]), 3)} for i in top]

    def grounded(self, query):
        return self.grounded_many([query])

    def grounded_many(self, queries):
        """(hits, enough): enough=False means almost no word overlap, so the material cannot cover the question."""
        hits = self.search_many(queries)
        return hits, bool(hits) and max(h["score"] for h in hits) >= MIN_SCORE
