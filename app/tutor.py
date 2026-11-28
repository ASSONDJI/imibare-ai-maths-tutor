"""Question -> retrieve -> refuse if not covered -> ask the model -> return answer with page citations."""
import re
from .rag import Retriever
from .prompts import build_messages, NOT_FOUND
from . import llm, safety

_ret = None

REWRITE_SYSTEM = ("You turn a student's question into search keywords for a Senior 4 mathematics textbook written in English. "
                  "The question may be in English or Kinyarwanda. Output ONE line of 6 to 10 SPECIFIC English keywords separated by spaces, "
                  "using the formal vocabulary of the textbook and its synonyms (for example 'flip the sign' means reversed, inequality, multiplied, divided, negative number). Prefer rare technical words over generic ones like rule, property, explanation, sign. "
                  "No explanation and no punctuation.")


def rewrite_query(question, provider, llm_fn):
    """Ask the model for English textbook keywords. Fixes vocabulary mismatch ('flip' vs 'reversed') and Kinyarwanda questions."""
    try:
        r = llm_fn(provider, [{"role": "system", "content": REWRITE_SYSTEM}, {"role": "user", "content": question}])
        return " ".join(r["text"].split())[:300], r.get("latency_s", 0.0)
    except Exception:
        return "", 0.0


def retriever():
    global _ret
    if _ret is None:
        _ret = Retriever()
    return _ret


def answer(question, lang="en", provider="groq", history=None, ret=None, llm_fn=None, rewrite=True, hints_only=False):
    if safety.check(question):   # distress first, maths later: no retrieval, no model call
        return {"answer": safety.message(lang), "grounded": False, "citations": [], "latency_s": 0.0, "provider": None, "refused_by": "safety", "search_keywords": ""}
    ret = ret or retriever()
    llm_fn = llm_fn or llm.chat
    prev = next((m["content"] for m in reversed(history or []) if m["role"] == "user"), "")
    text = f"{prev} {question}" if prev and len(question.split()) < 8 else question   # short follow-up ("I don't understand"): keep the topic
    rw_usage = {}

    def rw_fn(p, m):   # remember the tokens of the query-rewrite call: it is part of the real cost of one question
        r = llm_fn(p, m)
        rw_usage.update(r.get("usage") or {})
        return r
    keywords, rw_latency = rewrite_query(text, provider, rw_fn) if rewrite else ("", 0.0)
    hits, enough = ret.grounded_many([text, keywords] if keywords else [text])
    if not enough:
        return {"answer": NOT_FOUND.get(lang, NOT_FOUND["en"]), "grounded": False, "citations": [], "latency_s": 0.0, "provider": None, "refused_by": "retrieval", "search_keywords": keywords, "rewrite_usage": rw_usage}
    res = llm_fn(provider, build_messages(question, hits, lang, history, hints_only))
    if res["text"].strip().strip(".").upper().startswith("NOT_FOUND"):  # the model judged the excerpts insufficient
        return {"answer": NOT_FOUND.get(lang, NOT_FOUND["en"]), "grounded": False, "citations": [], "latency_s": round(res["latency_s"] + rw_latency, 2),
                "provider": res["provider"], "model": res["model"], "usage": res["usage"], "refused_by": "model", "search_keywords": keywords, "rewrite_usage": rw_usage,
                "citations_considered": [h["label"] for h in hits]}
    # models sometimes cite by excerpt number ("[3]") instead of the label: map it back to the label of that excerpt
    res["text"] = re.sub(r"\[(\d{1,2})\](?!\()", lambda m: f"[{hits[int(m.group(1)) - 1]['label']}]" if 1 <= int(m.group(1)) <= len(hits) else m.group(0), res["text"])
    cited = sorted({f"{c} p.{n}" for c, n in re.findall(r"\[([A-Z]{2,4}) p\.(\d+)\]", res["text"])})
    allowed = {h["label"] for h in hits}
    bad = [lab for lab in cited if lab not in allowed]  # a label we never retrieved = hallucination flag
    return {
        "answer": res["text"], "grounded": True, "latency_s": round(res["latency_s"] + rw_latency, 2), "search_keywords": keywords, "provider": res["provider"], "model": res["model"],
        "usage": res["usage"], "citations": [{"label": h["label"], "page": h["page"], "printed_page": h.get("printed_page"), "topic": h["topic"], "source": h["source"], "score": h["score"]} for h in hits],
        "unverified_citations": bad, "rewrite_usage": rw_usage,
    }
