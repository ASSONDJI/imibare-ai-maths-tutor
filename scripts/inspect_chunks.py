"""Quality check of data/processed/chunks.json. Usage: python scripts/inspect_chunks.py [word]"""
import json, sys, collections, pathlib
CH = json.loads((pathlib.Path(__file__).resolve().parent.parent / "data/processed/chunks.json").read_text())
print("chunks:", len(CH))
for f, n in collections.Counter(c["source"] for c in CH).items():
    sub = [c for c in CH if c["source"] == f]
    print(f"  {f:35} {n:5} chunks, {len({c['page'] for c in sub}):4} pages, {sum(c['has_table'] for c in sub):4} with tables, {sum(c['extraction']=='ocr' for c in sub)} OCR")
print("topics found:", len({c['topic'] for c in CH}), "| units:", len({c['unit'] for c in CH if c['unit']}))
for t in sorted({c["unit"] for c in CH if c["unit"]})[:14]:
    print("   ", t)
word = sys.argv[1] if len(sys.argv) > 1 else "inequalit"
hits = [c for c in CH if word.lower() in c["text"].lower() and c["source"].startswith("Learner")][:3]
print(f"\n== 3 Learner's Book passages containing '{word}' ==")
for c in hits:
    print(f"\n[p.{c['page']}] topic={c['topic']} table={c['has_table']}\n{c['text'][:500]}")
