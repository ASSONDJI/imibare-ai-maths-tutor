"""Cost and latency estimate for a rollout, computed from the tokens and latencies MEASURED in eval/results/curriculum.jsonl.
  python scripts/cost_estimate.py [--students 10000] [--questions 20] [--school-days 60] [--active-hours 3] [--peak-factor 3]
Defaults match the challenge brief: 10,000 students x 20 questions. Everything that is an assumption (not measured) is labelled as such in the output.
Prices come from eval/prices.json, which you fill from the official pricing pages."""
import argparse, json, pathlib, statistics
ROOT = pathlib.Path(__file__).resolve().parent.parent
tok = lambda u: ((u or {}).get("prompt_tokens") or 0, (u or {}).get("completion_tokens") or 0)  # noqa: E731


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--students", type=int, default=10000); p.add_argument("--questions", type=int, default=20)
    p.add_argument("--school-days", type=int, default=60, help="assumption: school days over which the questions are spread")
    p.add_argument("--active-hours", type=float, default=3, help="assumption: hours per school day when learners use the app")
    p.add_argument("--peak-factor", type=float, default=3, help="assumption: busiest hour = this many times the average hour")
    a = p.parse_args()
    rows = [json.loads(l) for l in (ROOT / "eval/results/curriculum.jsonl").read_text().splitlines()]
    last = {}
    for r in rows:
        last[(r["model"], r["id"])] = r
    prices = json.loads((ROOT / "eval/prices.json").read_text())
    total_q = a.students * a.questions
    avg_per_hour = total_q / (a.school_days * a.active_hours); peak_hour = avg_per_hour * a.peak_factor; peak_rps = peak_hour / 3600
    L = [f"# Cost and latency estimate\n", f"Scenario: **{a.students:,} students x {a.questions} questions = {total_q:,} questions**.\n",
         "Measured (from eval/results/curriculum.jsonl, real calls): tokens per question and latency. Each question costs TWO model calls: the query rewrite and the answer; both are counted.\n",
         f"Assumptions (not measured, change them with the options): spread over {a.school_days} school days, {a.active_hours} active hours per day, busiest hour = {a.peak_factor}x the average hour.\n",
         f"Load: average {avg_per_hour:,.0f} questions per active hour, busiest hour about {peak_hour:,.0f} questions (about {peak_rps:.1f} questions per second, each with 2 model calls).\n",
         "| Model | answered n | measured in+out tokens / question | median s | p95 s | total tokens | cost (USD) | cost per student (USD) |", "|---|---|---|---|---|---|---|---|"]
    by = {}
    for (m, _), r in last.items():
        if not r.get("error") and r.get("grounded"):
            by.setdefault(m, []).append(r)
    for m, rs in sorted(by.items()):
        i = statistics.mean(tok(r["usage"])[0] + tok(r.get("rewrite_usage"))[0] for r in rs); o = statistics.mean(tok(r["usage"])[1] + tok(r.get("rewrite_usage"))[1] for r in rs)
        lat = sorted(r["latency_s"] for r in rs); p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))]
        pr = prices["models"].get(m, {}); cost = None
        if pr.get("input_per_m") is not None and pr.get("output_per_m") is not None:
            cost = total_q * (i * pr["input_per_m"] + o * pr["output_per_m"]) / 1e6
        L.append(f"| {m} | {len(rs)} | {i:,.0f} + {o:,.0f} | {statistics.median(lat):.1f} | {p95:.1f} | {total_q * (i + o) / 1e6:,.0f} M | "
                 f"{'fill eval/prices.json' if cost is None else f'{cost:,.0f}'} | {'-' if cost is None else f'{cost / a.students:.3f}'} |")
    L += ["", "## Reading it", "- Free tiers do not cover this scale: they cap requests per day and per minute. They are fine for the pilot (tens of learners), not for 10,000.",
          "- Latency is measured per question on this network. A school on a slow connection adds its own delay; the offline revision pack covers the case with no connection.",
          "- A local open model (Ollama) has no per-token price but needs a machine: put its monthly cost in eval/prices.json (hardware_usd_per_month) and compare its quality in the human ratings.",
          "- Cheaper levers to mention in the memo: cache identical questions, shorten the retrieved context (fewer than 8 excerpts), skip the rewrite call when the question is already in textbook vocabulary, and route simple questions to a smaller model."]
    if prices.get("hardware_usd_per_month") is not None:
        L.append(f"- Local server (assumption you entered): {prices['hardware_usd_per_month']} USD per month.")
    L.append(f"\nPrices checked on: {prices.get('checked_on') or 'NOT FILLED'}.")
    t = "\n".join(L); (ROOT / "eval/results").mkdir(parents=True, exist_ok=True); (ROOT / "eval/results/cost_estimate.md").write_text(t + "\n"); print(t)


if __name__ == "__main__":
    main()
