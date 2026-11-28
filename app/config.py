"""Central settings. Secrets come from environment variables, never from the code."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Load KEY=value lines from .env (if present) so you do not have to export variables in every terminal.
_env = ROOT / ".env"
if _env.exists():
    for _line in _env.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
PROCESSED = ROOT / "data" / "processed" / "chunks.json"

# Retrieval gate: only questions with almost no word overlap are refused before calling the model.
# The model makes the real in-scope / out-of-scope decision (it answers NOT_FOUND).
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.1"))
TOP_K = int(os.getenv("TOP_K", "8"))

# Providers (all have free tiers). Set only the keys you have.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

DEFAULT_PROVIDER = os.getenv("DEFAULT_PROVIDER", "groq")

MODELS = {
    "gemini": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    "groq": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    "openrouter": os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
    "ollama": os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
}
