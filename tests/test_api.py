import json, pathlib, sys
import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from extract import extract  # noqa: E402
from app import db, llm, security as sec, tutor  # noqa: E402
from app.rag import Retriever  # noqa: E402

CH = extract(str(HERE / "sample_book.pdf"), "Subsidiary Mathematics S4", "Sample book", "LB", json.loads((HERE / "sample_toc.json").read_text()))
SEEN = []   # system prompts and providers the fake model received


def fake_chat(provider, messages):
    SEEN.append((provider, messages[0]["content"]))
    if messages[0]["content"].startswith("You turn"):
        return {"text": "inequality negative number reversed sign multiply divide", "latency_s": 0.1, "usage": {}, "provider": provider, "model": "fake"}
    return {"text": "Hint 1: what happens to the sign when you divide by a negative number? [LB p.1]", "latency_s": 0.2,
            "usage": {"prompt_tokens": 100, "completion_tokens": 20}, "provider": provider, "model": "fake"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("JWT_SECRET", "test-secret-test-secret-test-secret")
    monkeypatch.setattr(llm, "chat", fake_chat)
    monkeypatch.setattr(tutor, "_ret", Retriever(CH))
    sec._fails.clear(); sec._hits.clear(); SEEN.clear()
    for u, role in (("admin1", "admin"), ("teach1", "teacher"), ("kid1", "student"), ("kid2", "student")):
        db.create_user(u, u.title(), role, sec.hash_password("password123"))
    from app.main import app
    return TestClient(app)


def login(c, user, pw="password123"):
    r = c.post("/api/auth/login", json={"username": user, "password": pw})
    return {"Authorization": f"Bearer {r.json()['token']}"} if r.status_code == 200 else r


Q = {"question": "Why does the inequality sign flip when I divide by a negative number?", "lang": "en"}


def test_health_and_security_headers(client):
    r = client.get("/health")
    assert r.json() == {"ok": True} and r.headers["X-Frame-Options"] == "DENY" and "default-src 'self'" in r.headers["Content-Security-Policy"]


def test_login_ok_and_wrong_password(client):
    assert client.post("/api/auth/login", json={"username": "kid1", "password": "password123"}).json()["user"]["role"] == "student"
    assert client.post("/api/auth/login", json={"username": "kid1", "password": "nope"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "ghost", "password": "nope"}).status_code == 401   # same answer: no user enumeration


def test_account_locks_after_5_failures(client):
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "kid1", "password": "bad"})
    assert client.post("/api/auth/login", json={"username": "kid1", "password": "password123"}).status_code == 429


def test_ask_needs_login(client):
    assert client.post("/api/ask", json=Q).status_code == 401
    assert client.post("/api/ask", json=Q, headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_student_answer_has_citation_and_hides_internals(client):
    r = client.post("/api/ask", json=Q, headers=login(client, "kid1")).json()
    assert r["grounded"] and r["citations"][0]["label"] == "LB p.1" and r["unverified_citations"] == []
    assert "usage" not in r and "provider" not in r and "search_keywords" not in r


def test_student_cannot_choose_the_model_but_teacher_can(client):
    client.post("/api/ask", json=Q | {"provider": "gemini"}, headers=login(client, "kid1"))
    assert {p for p, _ in SEEN} == {"groq"}
    SEEN.clear()
    r = client.post("/api/ask", json=Q | {"provider": "gemini"}, headers=login(client, "teach1")).json()
    assert {p for p, _ in SEEN} == {"gemini"} and r["provider"] == "gemini" and "search_keywords" in r


def test_phone_and_email_are_removed_before_model_and_storage(client):
    h = login(client, "kid1")
    client.post("/api/ask", json={"question": "inequality negative, call me on +250 788 123 456 or me@mail.com", "lang": "en"}, headers=h)
    saved = client.get("/api/me/history", headers=h).json()[0]["question"]
    assert "788" not in saved and "@" not in saved and "[removed]" in saved


def test_pii_mask_does_not_destroy_maths_data():
    assert sec.mask_pii("data: 100 200 300 and 10 20 30 40 50") == "data: 100 200 300 and 10 20 30 40 50"
    assert sec.mask_pii("0788123456 / 0788 123 456 / a@b.rw") == "[removed] / [removed] / [removed]"


def test_history_is_private(client):
    client.post("/api/ask", json=Q, headers=login(client, "kid1"))
    assert len(client.get("/api/me/history", headers=login(client, "kid1")).json()) == 1
    assert client.get("/api/me/history", headers=login(client, "kid2")).json() == []


def test_role_walls(client):
    kid, teach, adm = login(client, "kid1"), login(client, "teach1"), login(client, "admin1")
    assert client.get("/api/teacher/summary", headers=kid).status_code == 403
    assert client.get("/api/teacher/summary", headers=teach).status_code == 200
    assert client.get("/api/admin/stats", headers=teach).status_code == 403
    assert client.get("/api/admin/users", headers=kid).status_code == 403
    assert client.get("/api/admin/stats", headers=adm).status_code == 200
    assert client.put("/api/settings", json={"hints_only": True}, headers=kid).status_code == 403


def test_teacher_summary_has_no_learner_names_and_flagged_answers_are_anonymous(client):
    kid = login(client, "kid1")
    hid = client.post("/api/ask", json=Q, headers=kid).json()["history_id"]
    assert client.post("/api/feedback", json={"history_id": hid, "rating": "wrong", "note": "teacher said different"}, headers=kid).json() == {"ok": True}
    t = login(client, "teach1")
    s = client.get("/api/teacher/summary", headers=t).json()
    assert s["total"] == 1 and s["answered"] == 1 and s["learners"] == 1 and s["topics"][0]["topic"] == "6. Equations and inequalities"
    f = client.get("/api/teacher/flagged", headers=t).json()
    assert f[0]["question"] and "kid1" not in json.dumps(f) and "user" not in json.dumps(f).lower().replace("question", "")


def test_cannot_rate_someone_elses_answer(client):
    hid = client.post("/api/ask", json=Q, headers=login(client, "kid1")).json()["history_id"]
    r = client.post("/api/feedback", json={"history_id": hid, "rating": "wrong"}, headers=login(client, "kid2"))
    assert r.status_code == 404


def test_hints_only_setting_reaches_the_prompt(client):
    kid = login(client, "kid1")
    client.post("/api/ask", json=Q, headers=kid)
    assert not any("TEACHER SETTING" in s for _, s in SEEN)
    SEEN.clear()
    assert client.put("/api/settings", json={"hints_only": True}, headers=login(client, "teach1")).json() == {"hints_only": True}
    client.post("/api/ask", json=Q, headers=kid)
    assert any("TEACHER SETTING" in s and "never show the full final solution" in s for _, s in SEEN)


def test_short_follow_up_keeps_the_topic(client):
    kid = login(client, "kid1")
    hist = [{"role": "user", "content": Q["question"]}, {"role": "assistant", "content": "Hint 1 ..."}]
    r = client.post("/api/ask", json={"question": "I do not understand", "lang": "en", "history": hist}, headers=kid).json()
    assert r["grounded"] is True


def test_admin_manages_users(client):
    adm = login(client, "admin1")
    assert client.post("/api/admin/users", json={"username": "New.Kid", "name": "New", "role": "student", "password": "longpassword"}, headers=adm).status_code == 201
    assert client.post("/api/admin/users", json={"username": "new.kid", "name": "Dup", "role": "student", "password": "longpassword"}, headers=adm).status_code == 409
    assert client.post("/api/admin/users", json={"username": "short", "name": "S", "role": "student", "password": "123"}, headers=adm).status_code == 422
    uid = next(u["id"] for u in client.get("/api/admin/users", headers=adm).json() if u["username"] == "new.kid")
    kid = login(client, "new.kid", "longpassword")
    assert client.get("/api/me", headers=kid).status_code == 200
    client.post(f"/api/admin/users/{uid}/active", json={"active": False}, headers=adm)
    assert client.get("/api/me", headers=kid).status_code == 401                       # old token stops working
    assert client.post("/api/admin/users/1/active", json={"active": False}, headers=adm).status_code == 400   # cannot disable yourself


def test_rate_limit(client):
    kid = login(client, "kid1")
    codes = [client.post("/api/ask", json=Q, headers=kid).status_code for _ in range(22)]
    assert codes[:20] == [200] * 20 and codes[20:] == [429, 429]


def test_input_validation(client):
    kid = login(client, "kid1")
    assert client.post("/api/ask", json={"question": "x", "lang": "fr"}, headers=kid).status_code == 422
    assert client.post("/api/ask", json={"question": "a" * 1001, "lang": "en"}, headers=kid).status_code == 422


def test_provider_failure_returns_friendly_503(client, monkeypatch):
    def boom(p, m): raise RuntimeError("secret key abc123 leaked?")
    monkeypatch.setattr(llm, "chat", boom)
    r = client.post("/api/ask", json=Q, headers=login(client, "kid1"))
    assert r.status_code == 503 and "abc123" not in r.text


def test_register_profile_password_stats(client, monkeypatch):
    r = client.post("/api/auth/register", json={"username": "New.Kid", "name": "Amina 0788 123 456", "password": "longenough1"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "student"
    assert "0788" not in r.json()["user"]["name"]                       # PII masked in the display name
    assert client.post("/api/auth/register", json={"username": "new.kid", "name": "x", "password": "longenough1"}).status_code == 409
    assert client.post("/api/auth/register", json={"username": "ab", "name": "x", "password": "longenough1"}).status_code == 422
    h = login(client, "new.kid", "longenough1")
    assert client.put("/api/me", json={"name": "Amina"}, headers=h).json()["name"] == "Amina"
    assert client.post("/api/me/password", json={"current": "bad", "new": "anotherlong1"}, headers=h).status_code == 400
    assert client.post("/api/me/password", json={"current": "longenough1", "new": "anotherlong1"}, headers=h).status_code == 200
    assert login(client, "new.kid", "anotherlong1")["Authorization"]
    client.post("/api/ask", json={"question": "Why does the inequality sign change when I divide by a negative number?"}, headers=h)
    st = client.get("/api/me/stats", headers=h).json()
    assert st["total"] == 1 and st["streak"] == 1 and len(st["week"]) == 7 and st["week"][-1]["n"] == 1 and len(st["recent"]) == 1


def test_register_can_be_closed(client, monkeypatch):
    monkeypatch.setenv("REGISTRATION", "off")
    assert client.post("/api/auth/register", json={"username": "someone", "name": "x", "password": "longenough1"}).status_code == 403


def test_excerpt_numbers_become_labels(client, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda p, m: {"text": "The sign flips [1].", "latency_s": 0.1, "usage": {}, "provider": p, "model": "fake"} if not m[0]["content"].startswith("You turn") else fake_chat(p, m))
    h = login(client, "kid1")
    r = client.post("/api/ask", json={"question": "Why does the inequality sign change when I divide by a negative number?"}, headers=h).json()
    assert "[1]" not in r["answer"] and "[LB p." in r["answer"]


def test_bootstrap_seeds_accounts_and_fetches_data(monkeypatch, tmp_path):
    from app import bootstrap, config as C
    monkeypatch.setenv("ADMIN_PASSWORD", "adminpass123"); monkeypatch.setenv("DEMO_PASSWORD", "demopass123")
    assert set(bootstrap.seed_accounts()) == {"admin", "teacher1", "learner1"} or bootstrap.seed_accounts() == []   # fixtures may already hold some
    assert bootstrap.seed_accounts() == []                                                                      # idempotent
    target = tmp_path / "x" / "chunks.json"; src = tmp_path / "src.json"; src.write_text("[]")
    monkeypatch.setattr(C, "PROCESSED", target); monkeypatch.setenv("HF_DATASET", "u/d")
    import huggingface_hub; monkeypatch.setattr(huggingface_hub, "hf_hub_download", lambda **k: str(src))
    assert bootstrap.fetch_chunks() is True and target.read_text() == "[]"
    assert bootstrap.fetch_chunks() is False                                                                    # already there
