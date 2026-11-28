"""One function for all providers: Gemini, Groq, OpenRouter (cloud) and Ollama (local). Measures latency."""
import time, httpx
from . import config as C

TIMEOUT = 90


def _openai_style(url, key, model, messages):
    r = httpx.post(url, headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT,
                   json={"model": model, "messages": messages, "temperature": 0.2})
    r.raise_for_status()
    d = r.json()
    return d["choices"][0]["message"]["content"], d.get("usage", {})


def _gemini(model, messages):
    system = next((m["content"] for m in messages if m["role"] == "system"), "")
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages if m["role"] != "system"]
    r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                   headers={"x-goog-api-key": C.GEMINI_API_KEY}, timeout=TIMEOUT,
                   json={"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                         "generationConfig": {"temperature": 0.2}})
    r.raise_for_status()
    d = r.json()
    u = d.get("usageMetadata", {})
    return d["candidates"][0]["content"]["parts"][0]["text"], {"prompt_tokens": u.get("promptTokenCount"), "completion_tokens": u.get("candidatesTokenCount")}


def _ollama(model, messages):
    r = httpx.post(f"{C.OLLAMA_URL}/api/chat", timeout=300, json={"model": model, "messages": messages, "stream": False, "options": {"temperature": 0.2}})
    r.raise_for_status()
    d = r.json()
    return d["message"]["content"], {"prompt_tokens": d.get("prompt_eval_count"), "completion_tokens": d.get("eval_count")}


def chat(provider, messages, model=None):
    """Returns dict(text, latency_s, usage, provider, model). `model` overrides the default model of the provider (used by the evaluation)."""
    model = model or C.MODELS[provider]
    t0 = time.perf_counter()
    if provider == "gemini":
        text, usage = _gemini(model, messages)
    elif provider == "groq":
        text, usage = _openai_style("https://api.groq.com/openai/v1/chat/completions", C.GROQ_API_KEY, model, messages)
    elif provider == "openrouter":
        text, usage = _openai_style("https://openrouter.ai/api/v1/chat/completions", C.OPENROUTER_API_KEY, model, messages)
    elif provider == "ollama":
        text, usage = _ollama(model, messages)
    else:
        raise ValueError(f"unknown provider {provider}")
    return {"text": text, "latency_s": round(time.perf_counter() - t0, 2), "usage": usage, "provider": provider, "model": model}


def available():
    return [n for n, k in (("groq", C.GROQ_API_KEY), ("gemini", C.GEMINI_API_KEY), ("openrouter", C.OPENROUTER_API_KEY)) if k]


def chat_with_fallback(provider, messages):
    """Free tiers hit rate limits: if the chosen provider fails, try the other configured ones."""
    last = None
    for p in [provider] + [x for x in available() if x != provider]:
        try:
            r = chat(p, messages)
            r["fallback_from"] = provider if p != provider else None
            return r
        except Exception as e:  # noqa: BLE001 - any provider error means: try the next one
            last = e
    raise last


def chat_patient(provider, messages, model=None, tries=5):
    """For the evaluation only: on a per-minute rate limit (429) wait as the provider asks and retry. A DAILY limit is not retried (raises)."""
    for i in range(tries):
        try:
            return chat(provider, messages, model=model)
        except httpx.HTTPStatusError as e:
            body = e.response.text.lower()
            if e.response.status_code != 429 or i == tries - 1 or any(w in body for w in ("per day", "perday", "tpd", "daily")):
                raise
            try:
                wait = float(e.response.headers.get("retry-after") or 0)
            except ValueError:
                wait = 0
            time.sleep(min(wait or 20 * (i + 1), 90) + 1)
