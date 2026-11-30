"""Summarise the usability test. Fill eval/usability_tasks.csv and eval/usability_sus.csv first (see eval/USABILITY_PROTOCOL.md).
SUS score: odd questions score (answer - 1), even questions score (5 - answer); sum x 2.5 gives 0 to 100 (68 is about average)."""
import csv, pathlib, statistics
ROOT = pathlib.Path(__file__).resolve().parent.parent


def sus(row):
    v = [int(row[f"q{i}"]) for i in range(1, 11)]
    return 2.5 * sum((x - 1) if i % 2 == 1 else (5 - x) for i, x in enumerate(v, 1))   # i is the question number: odd questions are positive statements


def main():
    with (ROOT / "eval/usability_sus.csv").open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r.get("q1", "").strip()]
    L = ["# Usability results\n"]
    if rows:
        s = [sus(r) for r in rows]
        L += [f"SUS per tester: {', '.join(f'{r['tester']}={x:.1f}' for r, x in zip(rows, s))}", f"Mean SUS ({len(s)} testers): **{statistics.mean(s):.1f}** (about 68 is average)\n"]
    with (ROOT / "eval/usability_tasks.csv").open(encoding="utf-8-sig") as f:
        tasks = [r for r in csv.DictReader(f) if r.get("success", "").strip() != ""]
    if tasks:
        L += ["| Task | testers | success | median seconds | errors (total) |", "|---|---|---|---|---|"]
        for t in sorted({r["task"] for r in tasks}):
            rs = [r for r in tasks if r["task"] == t]
            sec = [float(r["seconds"]) for r in rs if r["seconds"].strip()]
            L.append(f"| {t} | {len(rs)} | {sum(int(r['success']) for r in rs)}/{len(rs)} | {statistics.median(sec) if sec else '-'} | {sum(int(r['errors'] or 0) for r in rs)} |")
    text = "\n".join(L); (ROOT / "eval/results").mkdir(parents=True, exist_ok=True); (ROOT / "eval/results/usability.md").write_text(text + "\n"); print(text)


if __name__ == "__main__":
    main()
