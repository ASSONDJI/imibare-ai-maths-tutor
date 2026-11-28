"""Human rating with two raters.
  python scripts/raters.py sheet [--per-model 10] [--seed 7]   -> eval/rating/rater_A.csv, rater_B.csv (blind) + key.json (do NOT share key.json)
  python scripts/raters.py kappa                               -> agreement between the two raters (quadratic weighted Cohen's kappa, exact agreement)
  python scripts/raters.py scores                              -> mean human score per model (average of both raters), eval/results/human_scores.md
Rubric: eval/RUBRIC.md"""
import argparse, csv, json, pathlib, random, statistics
ROOT = pathlib.Path(__file__).resolve().parent.parent
RES, RAT = ROOT / "eval" / "results", ROOT / "eval" / "rating"
CRIT = ["correctness", "grounded", "teaching", "clarity"]


def latest():
    out = {}
    for name in ("curriculum", "bilingual"):
        p = RES / f"{name}.jsonl"
        if p.exists():
            for l in p.read_text().splitlines():
                r = json.loads(l)
                if not r.get("error"):
                    out[(r["set"], r["model"], r["id"])] = r
    return list(out.values())


def sheet(a):
    rnd = random.Random(a.seed)
    rows = latest(); by = {}
    for r in rows:
        by.setdefault(r["model"], []).append(r)
    pick = []
    for m, rs in by.items():
        rnd.shuffle(rs); pick += rs[: a.per_model]
    rnd.shuffle(pick)
    RAT.mkdir(parents=True, exist_ok=True)
    key = {}
    base = []
    for i, r in enumerate(pick, 1):
        code = f"S{i:03d}"; key[code] = {"set": r["set"], "model": r["model"], "id": r["id"]}
        base.append({"item": code, "language": r["lang"], "question": r["question"], "book_pages": f"Learner's Book pages {r['pages'][0]} to {r['pages'][1]}", "answer": r["answer"],
                     **{c: "" for c in CRIT}, "comment": ""})
    (RAT / "key.json").write_text(json.dumps(key, indent=1))
    for who in "AB":
        with (RAT / f"rater_{who}.csv").open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(base[0])); w.writeheader(); w.writerows(base)
    print(f"{len(base)} blind items written to eval/rating/rater_A.csv and rater_B.csv. Give each rater ONE file and eval/RUBRIC.md. Keep key.json to yourself.")


def read(who):
    with (RAT / f"rater_{who}.csv").open(encoding="utf-8-sig") as f:
        return {r["item"]: r for r in csv.DictReader(f)}


def qwk(x, y, k=3):
    n = len(x)
    O = [[0] * k for _ in range(k)]
    for i, j in zip(x, y):
        O[i][j] += 1
    rx = [sum(O[i]) / n for i in range(k)]; ry = [sum(O[i][j] for i in range(k)) / n for j in range(k)]
    num = sum(((i - j) ** 2) * O[i][j] / n for i in range(k) for j in range(k))
    den = sum(((i - j) ** 2) * rx[i] * ry[j] for i in range(k) for j in range(k))
    return None if den == 0 else 1 - num / den


def kappa(a):
    A, B = read("A"), read("B"); lines = ["| Criterion | items | exact agreement | quadratic weighted kappa |", "|---|---|---|---|"]
    for c in CRIT:
        pairs = [(int(A[i][c]), int(B[i][c])) for i in A if A[i][c].strip() != "" and B.get(i, {}).get(c, "").strip() != ""]
        if not pairs:
            lines.append(f"| {c} | 0 | - | - |"); continue
        x, y = zip(*pairs); k = qwk(list(x), list(y))
        lines.append(f"| {c} | {len(pairs)} | {100 * sum(p == q for p, q in pairs) / len(pairs):.0f}% | {'n/a (no variation)' if k is None else f'{k:.2f}'} |")
    t = "\n".join(lines) + "\n\nRough reading of kappa: below 0.40 weak, 0.40 to 0.60 moderate, 0.60 to 0.80 substantial, above 0.80 almost perfect."
    (RES / "agreement.md").write_text(t + "\n"); print(t)


def scores(a):
    key = json.loads((RAT / "key.json").read_text()); A, B = read("A"), read("B"); agg = {}
    for code, k in key.items():
        for c in CRIT:
            for R in (A, B):
                v = R.get(code, {}).get(c, "").strip()
                if v != "":
                    agg.setdefault(k["model"], {}).setdefault(c, []).append(int(v))
    L = ["| Model | " + " | ".join(CRIT) + " | mean |", "|---|" + "---|" * (len(CRIT) + 1)]
    for m, d in sorted(agg.items()):
        means = [statistics.mean(d[c]) if c in d else float("nan") for c in CRIT]
        L.append(f"| {m} | " + " | ".join(f"{x:.2f}" for x in means) + f" | {statistics.mean(means):.2f} |")
    t = "\n".join(L) + "\n\nScale 0 to 2, average of both raters."
    (RES / "human_scores.md").write_text(t + "\n"); print(t)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("sheet"); x.add_argument("--per-model", type=int, default=10); x.add_argument("--seed", type=int, default=7); x.set_defaults(f=sheet)
    s.add_parser("kappa").set_defaults(f=kappa); s.add_parser("scores").set_defaults(f=scores)
    a = p.parse_args(); a.f(a)
