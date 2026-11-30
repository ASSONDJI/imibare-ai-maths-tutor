"""REB Maths AI Tutor: API + the web app (served from /web). One deployment, no CORS needed."""
import os, re
from pathlib import Path
from typing import Literal
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import bootstrap, config as C, db, llm, security as sec, tutor

WEB = Path(__file__).resolve().parent.parent / "web"
bootstrap.run()
app = FastAPI(title="REB Maths AI Tutor (prototype)", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")

if os.getenv("CORS_ORIGINS"):  # only if the frontend is hosted on another domain
    from fastapi.middleware.cors import CORSMiddleware
    app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS").split(","), allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
                                               "connect-src 'self'; script-src 'self'; frame-ancestors 'none'")
    if request.url.path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


# ------------------------------------------------------------------ auth helpers
def current_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Not signed in")
    try:
        data = sec.read_token(authorization[7:])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired, please sign in again")
    user = db.get_user(int(data["sub"]))
    if not user or not user["active"]:
        raise HTTPException(401, "Account disabled")
    return user


def require(*roles):
    def dep(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, "Not allowed for your role")
        return user
    return dep


def public(u):
    return {"id": u["id"], "username": u["username"], "name": u["display_name"], "role": u["role"]}


# ------------------------------------------------------------------ models
class Login(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    lang: Literal["en", "rw"] = "en"
    provider: Literal["gemini", "groq", "openrouter", "ollama"] | None = None   # teachers/admins only
    history: list[Turn] = Field(default_factory=list, max_length=12)


class Feedback(BaseModel):
    history_id: int
    rating: Literal["helpful", "wrong"]
    note: str = Field("", max_length=500)


class NewUser(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,32}$")
    name: str = Field(min_length=1, max_length=80)
    role: Literal["admin", "teacher", "student"]
    password: str = Field(min_length=8, max_length=200)


class Register(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,32}$")
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=200)


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class PasswordChange(BaseModel):
    current: str = Field(min_length=1, max_length=200)
    new: str = Field(min_length=8, max_length=200)


class Active(BaseModel):
    active: bool


class Settings(BaseModel):
    hints_only: bool


# ------------------------------------------------------------------ routes
@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/auth/login")
def login(body: Login):
    name = body.username.strip().lower()
    if sec.is_locked(name):
        raise HTTPException(429, "Too many attempts. Wait 10 minutes.")
    user = db.get_user_by_name(name)
    ok = sec.verify_password(body.password, user["pw_hash"] if user else sec.DUMMY_HASH)   # same work whether or not the user exists
    if not (user and ok and user["active"]):
        sec.register_fail(name)
        raise HTTPException(401, "Wrong username or password")
    sec.clear_fails(name)
    return {"token": sec.make_token(user), "user": public(user)}


@app.post("/api/auth/register", status_code=201)
def register(body: Register, request: Request):
    """Self sign-up always creates a learner account (never a teacher or admin). Can be switched off with REGISTRATION=off."""
    if os.getenv("REGISTRATION", "on").lower() in ("off", "0", "false", "no"):
        raise HTTPException(403, "Sign-up is closed. Ask your teacher for an account.")
    if not sec.allow("register:" + (request.client.host if request.client else "?"), limit=10, window=3600):
        raise HTTPException(429, "Too many sign-ups from this device. Try later.")
    name = body.username.strip().lower()
    if db.get_user_by_name(name):
        raise HTTPException(409, "That username is taken")
    uid = db.create_user(name, sec.mask_pii(body.name.strip()), "student", sec.hash_password(body.password))
    user = db.get_user(uid)
    return {"token": sec.make_token(user), "user": public(user)}


@app.put("/api/me")
def update_profile(body: Profile, user=Depends(current_user)):
    db.set_display_name(user["id"], sec.mask_pii(body.name.strip()))
    return public(db.get_user(user["id"]))


@app.post("/api/me/password")
def change_password(body: PasswordChange, user=Depends(current_user)):
    if not sec.allow("pw:%s" % user["id"], limit=5, window=600):
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    if not sec.verify_password(body.current, user["pw_hash"]):
        raise HTTPException(400, "Current password is wrong")
    db.set_password_hash(user["id"], sec.hash_password(body.new))
    return {"ok": True}


@app.get("/api/me/stats")
def my_stats(user=Depends(current_user)):
    return db.my_stats(user["id"])


@app.get("/api/me")
def me(user=Depends(current_user)):
    return public(user) | {"hints_only": db.get_setting("hints_only", "0") == "1"}


@app.post("/api/ask")
def ask(body: Ask, user=Depends(current_user)):
    if not sec.allow(f"ask:{user['id']}"):
        raise HTTPException(429, "Too many questions. Wait a minute.")
    staff = user["role"] in ("teacher", "admin")
    provider = body.provider if (body.provider and staff) else C.DEFAULT_PROVIDER
    question = sec.mask_pii(body.question)
    history = [{"role": t.role, "content": sec.mask_pii(t.content)[:1500]} for t in body.history[-8:]]
    llm_fn = llm.chat if (body.provider and staff) else llm.chat_with_fallback   # an explicit model choice must not silently change
    try:
        res = tutor.answer(question, body.lang, provider, history, llm_fn=llm_fn, hints_only=db.get_setting("hints_only", "0") == "1")
    except Exception:
        raise HTTPException(503, "The tutor is temporarily unavailable. Please try again in a moment.")
    usage = res.get("usage") or {}
    hid = db.add_history(user["id"], body.lang, question, res["answer"], res["grounded"], res.get("refused_by"), res.get("provider"),
                         res["citations"][0]["topic"] if res["citations"] else None, res.get("latency_s"),
                         (usage.get("total_tokens") or ((usage.get("prompt_tokens") or 0) + (usage.get("completion_tokens") or 0))) or None)
    out = {"history_id": hid, "answer": res["answer"], "grounded": res["grounded"], "latency_s": res.get("latency_s"), "refused_by": res.get("refused_by"),
           "citations": [{k: c.get(k) for k in ("label", "printed_page", "topic", "source")} for c in res["citations"]],
           "unverified_citations": res.get("unverified_citations", [])}
    if staff:
        out |= {"provider": res.get("provider"), "model": res.get("model"), "search_keywords": res.get("search_keywords"), "usage": usage}
    return out


@app.get("/api/me/history")
def my_history(user=Depends(current_user)):
    return db.user_history(user["id"])


@app.post("/api/feedback")
def feedback(body: Feedback, user=Depends(current_user)):
    if db.history_owner(body.history_id) != user["id"]:   # you can only rate your own answers
        raise HTTPException(404, "Not found")
    db.add_feedback(body.history_id, user["id"], body.rating, sec.mask_pii(body.note))
    return {"ok": True}


@app.get("/api/settings")
def get_settings(user=Depends(current_user)):
    return {"hints_only": db.get_setting("hints_only", "0") == "1"}


@app.put("/api/settings")
def put_settings(body: Settings, user=Depends(require("teacher", "admin"))):
    db.set_setting("hints_only", "1" if body.hints_only else "0")
    return {"hints_only": body.hints_only}


@app.get("/api/teacher/summary")
def teacher_summary(user=Depends(require("teacher", "admin"))):
    return db.class_summary()


@app.get("/api/teacher/flagged")
def teacher_flagged(user=Depends(require("teacher", "admin"))):
    return db.flagged()


@app.get("/api/admin/stats")
def admin_stats(user=Depends(require("admin"))):
    return db.admin_stats()


@app.get("/api/admin/users")
def admin_users(user=Depends(require("admin"))):
    return db.list_users()


@app.post("/api/admin/users", status_code=201)
def admin_create_user(body: NewUser, user=Depends(require("admin"))):
    if db.get_user_by_name(body.username.lower()):
        raise HTTPException(409, "Username already used")
    uid = db.create_user(body.username.lower(), body.name.strip(), body.role, sec.hash_password(body.password))
    return {"id": uid}


@app.post("/api/admin/users/{uid}/active")
def admin_set_active(uid: int, body: Active, user=Depends(require("admin"))):
    if uid == user["id"]:
        raise HTTPException(400, "You cannot disable your own account")
    db.set_active(uid, body.active)
    return {"ok": True}


# ------------------------------------------------------------------ the web app (must stay last)
if WEB.exists():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
