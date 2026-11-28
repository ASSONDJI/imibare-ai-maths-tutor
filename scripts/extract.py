"""Extract a REB PDF into searchable chunks with metadata (subject, topic, unit, PDF page, printed page, citation label).

Usage:
  python scripts/extract.py "data/raw/Subsidiary_math_S4_SB.pdf" --subject "Subsidiary Mathematics S4" \
      --source "Learner's Book 4" --code LB --toc data/toc/learners_book_4.json --offset 8
  python scripts/extract.py "data/raw/<teacher guide>.pdf" --subject "..." --source "Teacher's Guide" --code TG
  (without --toc the topic is the unit title found in page headings; --offset defaults to auto-detection)

- Scanned pages (almost no text layer) are read with Tesseract OCR.
- Table-of-contents pages are NOT indexed (they matched every query and gave useless citations).
- Real tables found by pdfplumber are appended as text rows.
- Citation label = "<code> p.<printed page>", the number a student sees on the page (PDF page = printed + offset).
Output is merged into data/processed/chunks.json (re-running a file replaces its chunks).
"""
import argparse, collections, json, re, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "chunks.json"
DOTS = re.compile(r"\.{5,}")
UNIT_RE = re.compile(r"^\s*Unit\s+(\d+)\s*[.:\-]\s*(\S[^.]{2,70})$", re.I)


def page_text(page, ocr_min_chars=40):
    text = page.get_text("text").strip()
    method = "text"
    if len(text) < ocr_min_chars:  # likely a scan
        try:
            tp = page.get_textpage_ocr(language="eng", dpi=200, full=True)
            text = page.get_text("text", textpage=tp).strip()
            method = "ocr"
        except Exception as e:  # Tesseract missing
            method = f"ocr_failed:{type(e).__name__}"
    return text, method


def is_toc_page(text):
    return len(DOTS.findall(text)) >= 4


def printed_number(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for l in lines[:3] + lines[-3:]:
        if re.fullmatch(r"\d{1,4}", l):
            return int(l)
    return None


def detect_offset(texts):
    """PDF page - printed page, if one value is clearly the most common."""
    diffs = [i + 1 - n for i, t in enumerate(texts) if (n := printed_number(t)) is not None and i + 1 - n >= 0]
    if not diffs:
        return None
    off, cnt = collections.Counter(diffs).most_common(1)[0]
    return off if cnt >= max(5, 0.15 * len(texts)) else None


def locate(toc, printed):
    if printed is None or printed < 1:
        return "", "", "Front matter"
    if printed >= toc.get("end", 10**9):
        return "References", "", "References"
    unit, unit_start, chapter = "", 0, ""
    for u in toc["units"]:
        if u["start"] <= printed:
            unit, unit_start = f"Unit {u['n']}. {u['title']}", u["start"]
    for c in toc["chapters"]:
        if unit_start <= c["start"] <= printed:  # chapter must belong to the current unit (unit intro pages have none)
            chapter = f"{c['n']}. {c['title']}"
    return unit, chapter, chapter or unit or "Front matter"


def tables_as_text(plumber_pdf, page_no):
    """Keep only real tables: >=2 rows, >=2 columns, at least half the cells filled (short numeric tables are valid)."""
    try:
        tables = plumber_pdf.pages[page_no].extract_tables()
    except Exception:
        return ""
    rows = []
    for tb in tables:
        clean = [[(c or "").replace("\n", " ").strip() for c in row] for row in tb]
        ncols = max((len(r) for r in clean), default=0)
        cells = [c for r in clean for c in r]
        if len(clean) < 2 or ncols < 2 or not cells:
            continue
        if sum(1 for c in cells if c) / len(cells) < 0.5:
            continue
        rows += [" | ".join(r) for r in clean if any(r)]
    return "\n".join(rows)


def split_chunks(text, max_chars=1200):
    units = []
    for p in re.split(r"\n\s*\n", text):
        p = p.strip()
        if not p:
            continue
        units.extend([p] if len(p) <= max_chars else [l for l in p.splitlines() if l.strip()])
    chunks, cur = [], ""
    for u in units:
        if cur and len(cur) + len(u) + 1 > max_chars:
            chunks.append(cur); cur = u
        else:
            cur = f"{cur}\n{u}".strip()
    if cur:
        chunks.append(cur)
    return [c for c in chunks if len(c) >= 40]


def parse_pages(spec):
    out = set()
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def extract(pdf_path, subject, source, code="DOC", toc=None, offset=None, only_pages=None):
    import pdfplumber
    doc = fitz.open(pdf_path)
    plumber = pdfplumber.open(pdf_path)
    pages = [page_text(p) for p in doc]
    if offset is None:
        offset = detect_offset([t for t, _ in pages])
    print(f"  page offset (PDF - printed): {offset}", flush=True)
    unit, out, skipped_toc = "", [], 0
    for i, (text, method) in enumerate(pages):
        if i % 50 == 0:
            print(f"  page {i+1}/{len(doc)}", flush=True)
        if only_pages and (i + 1) not in only_pages:
            continue
        if is_toc_page(text):
            skipped_toc += 1
            continue
        printed = (i + 1 - offset) if offset is not None and i + 1 - offset >= 1 else None
        if toc:
            unit_t, chapter, topic = locate(toc, printed)
        else:  # fallback: unit title found in a heading line
            for line in text.splitlines():
                m = UNIT_RE.match(line)
                if m and not DOTS.search(line):
                    title = re.sub(r"\s+", " ", m.group(2)).strip()
                    unit = f"Unit {m.group(1)}. {title}"
            unit_t, chapter, topic = unit, "", unit or "Front matter"
        table_txt = tables_as_text(plumber, i)
        body = text + (f"\n\n[TABLE]\n{table_txt}" if table_txt else "")
        for j, c in enumerate(split_chunks(body)):
            out.append({
                "id": f"{Path(pdf_path).stem}-p{i+1}-{j}", "text": c, "subject": subject, "topic": topic, "unit": unit_t,
                "page": i + 1, "printed_page": printed, "label": f"{code} p.{printed or i + 1}", "code": code,
                "source": source, "file": Path(pdf_path).name, "extraction": method, "has_table": bool(table_txt),
            })
    plumber.close()
    print(f"  skipped {skipped_toc} table-of-contents pages", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf"); ap.add_argument("--subject", required=True); ap.add_argument("--source", required=True)
    ap.add_argument("--code", default="DOC", help="short code used in citations, e.g. LB, TG, SYL")
    ap.add_argument("--toc"); ap.add_argument("--offset", type=int)
    ap.add_argument("--pages", help="index only these PDF pages, e.g. 7-40 (use for the Senior 4 part of the syllabus)")
    a = ap.parse_args()
    toc = json.loads(Path(a.toc).read_text()) if a.toc else None
    new = extract(a.pdf, a.subject, a.source, a.code, toc, a.offset, parse_pages(a.pages) if a.pages else None)
    old = json.loads(OUT.read_text()) if OUT.exists() else []
    old = [c for c in old if c["file"] != Path(a.pdf).name]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(old + new, ensure_ascii=False, indent=1))
    print(f"{len(new)} chunks from {a.pdf} ({sum(c['extraction']=='ocr' for c in new)} via OCR, {sum(c['has_table'] for c in new)} with tables, {len({c['topic'] for c in new})} topics)")
