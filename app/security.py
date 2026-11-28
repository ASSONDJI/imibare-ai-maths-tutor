"""Passwords, tokens, throttling and personal-data masking."""
import collections, hashlib, hmac, os, re, secrets, time
from pathlib import Path
import jwt

ROOT = Path(__file__).resolve().parent.parent
TOKEN_HOURS = 12


def secret():
    s = os.getenv("JWT_SECRET")
    if s:
        return s
    f = ROOT / "data" / ".jwt_secret"
    if f.exists():
        return f.read_text().strip()
    f.parent.mkdir(parents=True, exist_ok=True)
    s = secrets.token_hex(32)
    f.write_text(s)
    os.chmod(f, 0o600)
    return s


# ---- passwords: scrypt (standard library), random salt per user
def hash_password(pw):
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(pw, stored):
    try:
        _, salt, h = stored.split("$")
        cand = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1, dklen=32)
    except Exception:
        return False
    return hmac.compare_digest(cand.hex(), h)


DUMMY_HASH = hash_password("dummy-password-for-timing")


# ---- tokens
def make_token(user):
    now = int(time.time())
    return jwt.encode({"sub": str(user["id"]), "role": user["role"], "iat": now, "exp": now + TOKEN_HOURS * 3600}, secret(), algorithm="HS256")


def read_token(token):
    return jwt.decode(token, secret(), algorithms=["HS256"])


# ---- brute-force protection: 5 failures in 10 minutes lock the username for the rest of that window
_fails = collections.defaultdict(list)
MAX_FAILS, WINDOW = 5, 600


def is_locked(username, now=None):
    now = now or time.time()
    _fails[username] = [t for t in _fails[username] if now - t < WINDOW]
    return len(_fails[username]) >= MAX_FAILS


def register_fail(username, now=None):
    _fails[username].append(now or time.time())


def clear_fails(username):
    _fails.pop(username, None)


# ---- per-user rate limit (protects the free API quotas as well)
_hits = collections.defaultdict(collections.deque)


def allow(key, limit=20, window=60, now=None):
    now = now or time.time()
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


# ---- personal data: removed before anything leaves for a model provider or is stored
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w.])(?:\+\d[\d\s().-]{7,}\d|0\d{2,3}[\s.-]?\d{3}[\s.-]?\d{3,4})(?![\w.])")


def mask_pii(text):
    return PHONE.sub("[removed]", EMAIL.sub("[removed]", text))
