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


def rescore(r, gold):
    """Recompute the page metrics from what was stored (retrieved labels, answer text) against the dataset's CURRENT page ranges.
    Chapter range = the book chapter that answers the question. Unit range = the whole unit (a topic is often explained over several chapters, for example probability in chapters 27 and 28)."""
    ch, un = gold["pages"], gold["unit_pages"]
    retr = [int(n) for n in re.findall(r"LB p\.(\d+)", " ".join(r.get("retrieved", [])))]
    cited = [int(n) for n in CITE.findall(r.get("answer", ""))] if r.get("grounded") else []
    inr = lambda xs, rg: any(rg[0] <= x <= rg[1] for x in xs)  # noqa: E731
    return {"hit_ch": inr(retr, ch), "hit_un": inr(retr, un), "cite_ch": inr(cited, ch), "cite_un": inr(cited, un)}


def report(a):
    path = OUT / f"{a.set}.jsonl"
    rows = [json.loads(l) for l in path.read_text().splitlines()]
    gold = {x["id"]: x for x in load(a.set)}
    latest = {}
    for r in rows:
        latest[(r["model"], r["id"])] = r          # last attempt wins
    by = {}
    for (m, _), r in latest.items():
        by.setdefault(m, []).append(r)
    L = [f"# Results: {a.set}\n", "| Model | n | errors | refused (lower=better) | retrieved in chapter | retrieved in unit | cited in chapter | cited in unit | hallucinated cites | asks back | median s | p95 s | avg tokens/question |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, rs in sorted(by.items()):
        ok = [r for r in rs if not r.get("error")]
        n = len(ok)
        sc = [rescore(r, gold[r["id"]]) for r in ok]
        lat = sorted(r["latency_s"] for r in ok if r.get("latency_s"))
        p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else 0
        tk = [tok(r.get("usage")) + tok(r.get("rewrite_usage")) for r in ok if r["grounded"]]
        L.append(f"| {m} | {n} | {len(rs) - n} | {pct(sum(not r['grounded'] for r in ok), n)} | {pct(sum(s['hit_ch'] for s in sc), n)} | {pct(sum(s['hit_un'] for s in sc), n)} | {pct(sum(s['cite_ch'] for s in sc), n)} | {pct(sum(s['cite_un'] for s in sc), n)} | "
                 f"{sum(r['unverified'] for r in ok)} | {pct(sum(r['asks_back'] for r in ok if r['grounded']), max(1, sum(r['grounded'] for r in ok)))} | "
                 f"{statistics.median(lat) if lat else '-'} | {p95 or '-'} | {round(statistics.mean(tk)) if tk else '-'} |")
    L.append("\nChapter = the one chapter that answers the question. Unit = the whole unit containing it. Both are reported because a topic can be explained over neighbouring chapters, and because the Teacher's Guide and Syllabus are also valid REB sources (these metrics only count Learner's Book pages).")
    if a.set == "bilingual":
        L += ["", "## English vs Kinyarwanda (same question, two languages)", "", "| Model | EN refused | RW refused | EN retrieved in unit | RW retrieved in unit | EN cited in unit | RW cited in unit |", "|---|---|---|---|---|---|---|"]
        for m, rs in sorted(by.items()):
            e = [r for r in rs if not r.get("error") and r["lang"] == "en"]; w = [r for r in rs if not r.get("error") and r["lang"] == "rw"]
            L.append(f"| {m} | {pct(sum(not r['grounded'] for r in e), len(e))} | {pct(sum(not r['grounded'] for r in w), len(w))} | {pct(sum(rescore(r, gold[r['id']])['hit_un'] for r in e), len(e))} | {pct(sum(rescore(r, gold[r['id']])['hit_un'] for r in w), len(w))} | "
                     f"{pct(sum(rescore(r, gold[r['id']])['cite_un'] for r in e), len(e))} | {pct(sum(rescore(r, gold[r['id']])['cite_un'] for r in w), len(w))} |")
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


def misses(a):
    """List the questions where the right UNIT was not retrieved or not cited, with what was retrieved instead (retrieval problem, or a valid answer from the Teacher's Guide?)."""
    rows = [json.loads(l) for l in (OUT / f"{a.set}.jsonl").read_text().splitlines()]
    gold = {x["id"]: x for x in load(a.set)}
    last = {(r["model"], r["id"]): r for r in rows}
    for (m, i), r in sorted(last.items()):
        if a.model and m != a.model or r.get("error"):
            continue
        s = rescore(r, gold[i])
        if not (s["hit_un"] and s["cite_un"]):
            why = "REFUSED" if not r["grounded"] else ("LB unit not retrieved" if not s["hit_un"] else "retrieved but LB not cited")
            print(f"{m} {i} [{why}] expected LB pp.{gold[i]['unit_pages'][0]}-{gold[i]['unit_pages'][1]} (unit {gold[i]['unit']})\n   Q: {r['question']}\n   keywords: {r.get('keywords')}\n   retrieved: {', '.join(r.get('retrieved', []))}\n   cited in answer: {sorted(set(re.findall(r'\[((?:LB|TG|SYL) p\.\d+)\]', r.get('answer', ''))))}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("run"); r.add_argument("--set", choices=["curriculum", "bilingual"], required=True); r.add_argument("--models", nargs="+", required=True)
    r.add_argument("--pause", type=float, default=4.0, help="seconds between questions; use 20 for Groq free tier (per-minute token limit)"); r.add_argument("--limit", type=int); r.add_argument("--no-rewrite", action="store_true"); r.set_defaults(f=run)
    q = s.add_parser("report"); q.add_argument("--set", choices=["curriculum", "bilingual"], required=True); q.set_defaults(f=report)
    m = s.add_parser("misses"); m.add_argument("--set", choices=["curriculum", "bilingual"], required=True); m.add_argument("--model"); m.set_defaults(f=misses)
    a = p.parse_args(); a.f(a)
