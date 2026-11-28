"""Evaluation harness. Everything it reports comes from real calls: nothing is simulated.

  python scripts/eval.py run --set curriculum --models groq:openai/gpt-oss-120b gemini:gemini-3-flash-preview ollama:llama3.2:3b
  python scripts/eval.py run --set bilingual  --models groq:openai/gpt-oss-120b            (20 items, EN/RW pairs)
  python scripts/eval.py report --set curriculum                                            (table + eval/results/summary_<set>.md)

A model is written provider:model_name. The run is resumable (finished items are skipped) and pauses between calls to respect free-tier limits.
Automatic metrics (the human rating of correctness and teaching quality is done with scripts/raters.py):
  refused      the tutor said "not in the book" for an in-scope question (lower is better)
  hit          a retrieved Learner's Book page lies in the chapter that answers the question (chapter page ranges come from data/toc/learners_book_4.json)
  cited_ok     the answer cites at least one Learner's Book page inside that chapter
  unverified   the answer cites a page that was never retrieved (hallucinated citation)
  asks_back    the answer contains a question to the learner (a proxy for the hints-first style)"""
import argparse, json, pathlib, re, statistics, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import llm, tutor  # noqa: E402

DATA, OUT = ROOT / "eval", ROOT / "eval" / "results"
CITE = re.compile(r"\[LB p\.(\d+)\]")


def load(setname):
    return json.loads((DATA / f"{setname}.json").read_text())


def done_keys(path):
    if not path.exists():
        return set()
    keys = set()
    for line in path.read_text().splitlines():
        r = json.loads(line)
        if not r.get("error"):
            keys.add((r["model"], r["id"]))
    return keys


def run(a):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{a.set}.jsonl"
    items = load(a.set)[: a.limit] if a.limit else load(a.set)
    done = done_keys(path)
    for spec in a.models:
        provider, _, model = spec.partition(":")
        fn = (lambda p, m, _model=model or None: llm.chat_patient(p, m, model=_model))
        for it in items:
            if (spec, it["id"]) in done:
                continue
            rec = {"set": a.set, "model": spec, "id": it["id"], "lang": it["lang"], "chapter": it["chapter"], "pages": it["pages"], "question": it["question"], "ts": time.strftime("%Y-%m-%d %H:%M:%S")}
            try:
                res = tutor.answer(it["question"], it["lang"], provider, None, llm_fn=fn, rewrite=not a.no_rewrite)
                labels = [c["label"] for c in res.get("citations", [])]
                lo, hi = it["pages"]
                lb = [c for c in res.get("citations", []) if c["label"].startswith("LB ") and c.get("printed_page")]
                cited = [int(n) for n in CITE.findall(res["answer"])]
                rec |= {"answer": res["answer"], "grounded": res["grounded"], "refused_by": res.get("refused_by"), "latency_s": res.get("latency_s"),
                        "usage": res.get("usage"), "rewrite_usage": res.get("rewrite_usage"), "retrieved": labels,
                        "hit": any(lo <= c["printed_page"] <= hi for c in lb), "cited_ok": any(lo <= n <= hi for n in cited),
                        "unverified": len(res.get("unverified_citations", [])), "asks_back": "?" in res["answer"], "keywords": res.get("search_keywords")}
            except Exception as e:  # noqa: BLE001 - keep going: a quota error must not lose the other results
                rec["error"] = f"{type(e).__name__}: {str(e)[:200]}"
            with path.open("a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"{spec:<40} {it['id']:<7} {'ERROR ' + rec['error'] if rec.get('error') else ('refused' if not rec['grounded'] else 'ok')}  {rec.get('latency_s', '')}")
            if rec.get("error") and ("429" in rec["error"] or "quota" in rec["error"].lower()):
                print("  Quota reached for this model: stop here and rerun later (finished items are kept)."); break
            time.sleep(a.pause)


def pct(x, n):
    return f"{100 * x / n:.0f}%" if n else "-"


def tok(u):
    u = u or {}
    return (u.get("prompt_tokens") or u.get("prompt") or 0) + (u.get("completion_tokens") or 0)


def report(a):
    path = OUT / f"{a.set}.jsonl"
    rows = [json.loads(l) for l in path.read_text().splitlines()]
    latest = {}
    for r in rows:
        latest[(r["model"], r["id"])] = r          # last attempt wins
    by = {}
    for (m, _), r in latest.items():
        by.setdefault(m, []).append(r)
    L = [f"# Results: {a.set}\n", "| Model | n | errors | refused (lower=better) | retrieval hit | cited in chapter | hallucinated cites | asks back | median s | p95 s | avg tokens/question |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, rs in sorted(by.items()):
        ok = [r for r in rs if not r.get("error")]
        n = len(ok)
        lat = sorted(r["latency_s"] for r in ok if r.get("latency_s"))
        p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else 0
        tk = [tok(r.get("usage")) + tok(r.get("rewrite_usage")) for r in ok if r["grounded"]]
        L.append(f"| {m} | {n} | {len(rs) - n} | {pct(sum(not r['grounded'] for r in ok), n)} | {pct(sum(r['hit'] for r in ok), n)} | {pct(sum(r['cited_ok'] for r in ok), n)} | "
                 f"{sum(r['unverified'] for r in ok)} | {pct(sum(r['asks_back'] for r in ok if r['grounded']), max(1, sum(r['grounded'] for r in ok)))} | "
                 f"{statistics.median(lat) if lat else '-'} | {p95 or '-'} | {round(statistics.mean(tk)) if tk else '-'} |")
    if a.set == "bilingual":
        L += ["", "## English vs Kinyarwanda (same question, two languages)", "", "| Model | EN refused | RW refused | EN hit | RW hit | EN cited in chapter | RW cited in chapter |", "|---|---|---|---|---|---|---|"]
        for m, rs in sorted(by.items()):
            e = [r for r in rs if not r.get("error") and r["lang"] == "en"]; w = [r for r in rs if not r.get("error") and r["lang"] == "rw"]
            L.append(f"| {m} | {pct(sum(not r['grounded'] for r in e), len(e))} | {pct(sum(not r['grounded'] for r in w), len(w))} | {pct(sum(r['hit'] for r in e), len(e))} | {pct(sum(r['hit'] for r in w), len(w))} | "
                     f"{pct(sum(r['cited_ok'] for r in e), len(e))} | {pct(sum(r['cited_ok'] for r in w), len(w))} |")
        L.append("\nKinyarwanda questions in this set are a draft written without a native speaker: have one confirm them before quoting these numbers.")
    L += ["", "Automatic metrics only. Correctness and teaching quality come from the two human raters (scripts/raters.py)."]
    text = "\n".join(L)
    (OUT / f"summary_{a.set}.md").write_text(text + "\n")
    print(text)
    bad = [(r["model"], r["id"], r["question"]) for r in latest.values() if not r.get("error") and not r["grounded"]]
    if bad:
        print("\nIn-scope questions that were refused (check retrieval or the question):")
        for m, i, q in bad:
            print(f"  {m:<38} {i:<7} {q}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("run"); r.add_argument("--set", choices=["curriculum", "bilingual"], required=True); r.add_argument("--models", nargs="+", required=True)
    r.add_argument("--pause", type=float, default=4.0, help="seconds between questions; use 20 for Groq free tier (per-minute token limit)"); r.add_argument("--limit", type=int); r.add_argument("--no-rewrite", action="store_true"); r.set_defaults(f=run)
    q = s.add_parser("report"); q.add_argument("--set", choices=["curriculum", "bilingual"], required=True); q.set_defaults(f=report)
    a = p.parse_args(); a.f(a)
