"""Re-read selected PDF pages with a vision model (Gemini) to recover equations and tables that the text layer loses
(e.g. '( ) 2 y f x x' instead of 'f(x) = x + 2'). Slow and rate-limited on free tiers, so run it ONLY on the pages
your test questions need (for example the inequalities chapter), not the whole book.

Usage:  python scripts/vision_fix.py "data/raw/Subsidiary_math_S4_SB.pdf" --pages 57-110
(pages are PDF pages, 1-based, as shown in your PDF viewer). Results are cached in data/processed/vision_cache/,
so you can stop and re-run. Requires GEMINI_API_KEY in .env.
"""
import argparse, base64, json, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fitz, httpx
from app import config as C
from extract import OUT, split_chunks

CACHE = OUT.parent / "vision_cache"
PROMPT = ("Transcribe this textbook page into clean Markdown. Write ALL mathematics in LaTeX between $...$ (inline) or $$...$$ (display). "
          "Write tables as Markdown tables. Keep headings, numbered steps and exercise numbers. Ignore page decorations and images, "
          "but describe a figure in one short line starting with 'Figure:'. Do not solve or explain anything. Output only the transcription.")


def parse_pages(spec):
    pages = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        pages += range(int(a), int(b or a) + 1)
    return pages


def call_gemini(jpeg_bytes):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{C.MODELS['gemini']}:generateContent"
    body = {"contents": [{"parts": [{"text": PROMPT}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpeg_bytes).decode()}}]}],
            "generationConfig": {"temperature": 0}}
    for attempt in range(8):
        try:
            r = httpx.post(url, headers={"x-goog-api-key": C.GEMINI_API_KEY}, json=body, timeout=120)
        except (httpx.TransportError, httpx.TimeoutException) as e:  # connection dropped: wait and retry
            wait = 15 * (attempt + 1); print(f"    network problem ({type(e).__name__}), retry in {wait}s", flush=True); time.sleep(wait); continue
        if r.status_code == 429:
            if "perday" in r.text.lower().replace(" ", "").replace("_", ""):
                raise RuntimeError("daily free quota used up: run the same command again tomorrow, it resumes where it stopped")
            wait = 25 * (attempt + 1); print(f"    rate limit, waiting {wait}s", flush=True); time.sleep(wait); continue
        if r.status_code >= 500:
            time.sleep(10 * (attempt + 1)); continue
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    raise RuntimeError("Gemini unreachable or rate-limited: run the same command again later, it resumes where it stopped")


def ocr_page(page):
    """Fallback without any API: OCR the rendered page. Reads symbols like = and + that the text layer lost,
    but flattens fractions and exponents (x^2 becomes 'x 2')."""
    tp = page.get_textpage_ocr(language="eng", dpi=200, full=True)
    return page.get_text("text", textpage=tp).strip()


def main(pdf, pages, pause=13.0, engine="gemini"):
    chunks = json.loads(OUT.read_text())
    fname = pathlib.Path(pdf).name
    doc = fitz.open(pdf)
    cache_dir = CACHE if engine == "gemini" else OUT.parent / "vision_cache_ocr"
    cache_dir.mkdir(parents=True, exist_ok=True)
    done = 0
    for n in pages:
        meta = next((c for c in chunks if c["file"] == fname and c["page"] == n), None)
        if meta is None:
            print(f"page {n}: not indexed (table of contents or empty), skipped"); continue
        cache = cache_dir / f"{pathlib.Path(pdf).stem}-p{n}.md"
        if cache.exists():
            md = cache.read_text()
        else:
            if engine == "ocr":
                md = ocr_page(doc[n - 1])
            else:
                try:
                    md = call_gemini(doc[n - 1].get_pixmap(dpi=130).tobytes("jpeg")); time.sleep(pause)
                except RuntimeError as e:
                    print(f"STOP at page {n}: {e}"); break
            cache.write_text(md)
        chunks = [c for c in chunks if not (c["file"] == fname and c["page"] == n)]
        for j, text in enumerate(split_chunks(md, 1400)):
            chunks.append({**meta, "id": f"{pathlib.Path(pdf).stem}-p{n}-v{j}", "text": text, "extraction": "ocr-full" if engine == "ocr" else "vision", "has_table": "|---" in text or "| ---" in text})
        OUT.write_text(json.dumps(chunks, ensure_ascii=False, indent=1))  # save after every page
        done += 1; print(f"page {n} (printed {meta['printed_page']}) done", flush=True)
    print(f"{done} pages re-read with vision")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("pdf"); ap.add_argument("--pages", required=True)
    ap.add_argument("--pause", type=float, default=13.0, help="seconds between calls (this free model allows only ~5 requests/min)")
    ap.add_argument("--engine", choices=["gemini", "ocr"], default="gemini", help="gemini = vision model (best); ocr = local Tesseract (free, no API)")
    ap.add_argument("--model", help="Gemini model to use if the default one has no quota left, e.g. gemini-flash-lite-latest")
    a = ap.parse_args()
    if a.model:
        C.MODELS["gemini"] = a.model
    main(a.pdf, parse_pages(a.pages), a.pause, a.engine)
