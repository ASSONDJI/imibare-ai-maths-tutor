"""Check which providers work and list a few model names. Usage: python scripts/test_keys.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import httpx
from app import config as C, llm

print("== Keys found ==")
for n, k in (("gemini", C.GEMINI_API_KEY), ("groq", C.GROQ_API_KEY), ("openrouter", C.OPENROUTER_API_KEY)):
    print(f"{n:11}", "yes" if k else "NO (not set)")

if C.GEMINI_API_KEY:
    try:
        r = httpx.get("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": C.GEMINI_API_KEY}, timeout=30).json()
        names = [m["name"].split("/")[-1] for m in r.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
        print("\nGemini models you can use:", ", ".join(names[:12]))
    except Exception as e:
        print("Gemini list failed:", type(e).__name__)
if C.GROQ_API_KEY:
    try:
        r = httpx.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {C.GROQ_API_KEY}"}, timeout=30).json()
        print("\nGroq models you can use:", ", ".join(m["id"] for m in r.get("data", [])[:12]))
    except Exception as e:
        print("Groq list failed:", type(e).__name__)

def explain(e):
    body = getattr(getattr(e, "response", None), "text", "") or ""
    for k in (C.GEMINI_API_KEY, C.GROQ_API_KEY, C.OPENROUTER_API_KEY):
        if k:
            body = body.replace(k, "***")
    return " ".join(body.split())[:300]


print("\n== Test call ==")
for p, k in (("gemini", C.GEMINI_API_KEY), ("groq", C.GROQ_API_KEY), ("openrouter", C.OPENROUTER_API_KEY)):
    if not k:
        continue
    try:
        r = llm.chat(p, [{"role": "user", "content": "Reply with the single word: ready"}])
        print(f"{p:11} OK  {r['latency_s']}s  model={r['model']}  -> {r['text'].strip()[:40]}")
    except Exception as e:
        print(f"{p:11} FAILED: {type(e).__name__} {getattr(getattr(e,'response',None),'status_code','')}  -> {explain(e)}")
        if p == "gemini":
            print("            trying other Gemini models...")
            for m in ("gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-3-flash-preview", "gemini-2.5-pro"):
                C.MODELS["gemini"] = m
                try:
                    r = llm.chat("gemini", [{"role": "user", "content": "Reply with the single word: ready"}])
                    print(f"            {m}: OK ({r['latency_s']}s)  -> put GEMINI_MODEL={m} in .env"); break
                except Exception as e2:
                    print(f"            {m}: failed {getattr(getattr(e2,'response',None),'status_code','')} {explain(e2)[:120]}")
